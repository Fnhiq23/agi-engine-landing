//! v5.17 扩展 attestation 自测：TPM / android-key / apple、OCSP / CRL、FIDO MDS。
//! 全部使用 rcgen 生成的真实 X.509 链与本地临时 HTTP 服务，不访问外网。

use super::*;
use rcgen::{
    BasicConstraints, CertificateParams, CertificateRevocationListParams, CrlDistributionPoint,
    CustomExtension, DistinguishedName, DnType, ExtendedKeyUsagePurpose, IsCa, Issuer, KeyIdMethod,
    KeyPair, KeyUsagePurpose, RevokedCertParams, SerialNumber, SigningKey as _, PKCS_ECDSA_P256_SHA256,
};
use std::collections::HashMap;
use std::io::{Read, Write};
use std::net::TcpListener;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread;

struct Cred {
    key: KeyPair,
    sec1: Vec<u8>,
    cose: Vec<u8>,
}

fn new_cred() -> Result<Cred> {
    let key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("cred keygen: {e}")))?;
    let sec1 = key.public_key_raw().to_vec();
    if sec1.len() != 65 {
        return Err(CoreError::Invalid("凭据公钥不是未压缩 P-256 点".into()));
    }
    let map = Cbor::Map(vec![
        (Cbor::Integer(1.into()), Cbor::Integer(2.into())),
        (Cbor::Integer(3.into()), Cbor::Integer((-7).into())),
        (Cbor::Integer((-1).into()), Cbor::Integer(1.into())),
        (Cbor::Integer((-2).into()), Cbor::Bytes(sec1[1..33].to_vec())),
        (Cbor::Integer((-3).into()), Cbor::Bytes(sec1[33..65].to_vec())),
    ]);
    let mut cose = Vec::new();
    ciborium::ser::into_writer(&map, &mut cose).map_err(|e| CoreError::Invalid(format!("cose: {e}")))?;
    Ok(Cred { key, sec1, cose })
}

fn new_ca(name: &str) -> Result<(KeyPair, CertificateParams, Vec<u8>)> {
    let key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("ca keygen: {e}")))?;
    let mut p = CertificateParams::new(Vec::<String>::new())
        .map_err(|e| CoreError::Invalid(format!("ca params: {e}")))?;
    p.is_ca = IsCa::Ca(BasicConstraints::Unconstrained);
    p.key_usages = vec![
        KeyUsagePurpose::KeyCertSign,
        KeyUsagePurpose::DigitalSignature,
        KeyUsagePurpose::CrlSign,
    ];
    let mut dn = DistinguishedName::new();
    dn.push(DnType::OrganizationName, "AGI Engine Test");
    dn.push(DnType::CommonName, name.to_string());
    p.distinguished_name = dn;
    let cert = p.self_signed(&key).map_err(|e| CoreError::Crypto(format!("ca cert: {e}")))?;
    Ok((key, p, cert.der().to_vec()))
}

struct LeafSpec {
    empty_subject: bool,
    eku: Vec<ExtendedKeyUsagePurpose>,
    custom_extensions: Vec<CustomExtension>,
    cdp: Vec<CrlDistributionPoint>,
    serial: Option<u64>,
}

impl Default for LeafSpec {
    fn default() -> Self {
        LeafSpec {
            empty_subject: false,
            eku: vec![],
            custom_extensions: vec![],
            cdp: vec![],
            serial: None,
        }
    }
}

fn make_leaf(ca_key: &KeyPair, ca_params: &CertificateParams, leaf_key: &KeyPair, spec: LeafSpec) -> Result<Vec<u8>> {
    let mut p = CertificateParams::new(Vec::<String>::new())
        .map_err(|e| CoreError::Invalid(format!("leaf params: {e}")))?;
    p.is_ca = IsCa::ExplicitNoCa;
    p.key_usages = vec![KeyUsagePurpose::DigitalSignature];
    p.extended_key_usages = spec.eku;
    p.custom_extensions = spec.custom_extensions;
    p.crl_distribution_points = spec.cdp;
    p.distinguished_name = DistinguishedName::new();
    if let Some(sn) = spec.serial {
        p.serial_number = Some(SerialNumber::from(sn));
    }
    if !spec.empty_subject {
        let mut dn = DistinguishedName::new();
        dn.push(DnType::OrganizationName, "AGI Engine Test Authenticator");
        dn.push(DnType::CommonName, "AGI Test Attestation");
        p.distinguished_name = dn;
    }
    let issuer = Issuer::from_params(ca_params, ca_key);
    let cert = p.signed_by(leaf_key, &issuer).map_err(|e| CoreError::Crypto(format!("leaf cert: {e}")))?;
    Ok(cert.der().to_vec())
}

fn build_auth_data(rp_id: &str, cred_id: &[u8], cose: &[u8], aaguid: &[u8; 16]) -> Vec<u8> {
    let mut a = Vec::new();
    a.extend_from_slice(&Sha256::digest(rp_id.as_bytes()));
    a.push(0x45); // UP + UV + AT
    a.extend_from_slice(&0u32.to_be_bytes());
    a.extend_from_slice(aaguid);
    a.extend_from_slice(&(cred_id.len() as u16).to_be_bytes());
    a.extend_from_slice(cred_id);
    a.extend_from_slice(cose);
    a
}

fn run_verify(
    fmt: &str,
    stmt: &[(Cbor, Cbor)],
    auth_data: &[u8],
    signed: &[u8],
    client_hash: &[u8],
    cred: &Cred,
    rp_hash: &[u8],
    aaguid: Option<&[u8; 16]>,
    policy: &AttestationPolicy,
) -> Result<AttestationOutcome> {
    let input = AttestationInput {
        fmt,
        att_stmt: stmt,
        auth_data,
        signed,
        client_hash,
        cred_id: b"cred-selftest-ext",
        sec1: &cred.sec1,
        rp_hash,
        aaguid,
    };
    verify_attestation(&input, policy)
}

fn x5c_cbor(x5c: &[Vec<u8>]) -> Cbor {
    Cbor::Array(x5c.iter().map(|d| Cbor::Bytes(d.clone())).collect())
}

fn tpm_san_der() -> Vec<u8> {
    fn attr(oid: &[u64], val: &str) -> Vec<u8> {
        der_seq(&[der_oid(oid), der_tlv(0x0C, val.as_bytes())])
    }
    let name = der_seq(&[
        der_tlv(0x31, &attr(&[2, 23, 133, 2, 1], "id:FFFFF1D0")),
        der_tlv(0x31, &attr(&[2, 23, 133, 2, 2], "AGI-TPM-Test")),
        der_tlv(0x31, &attr(&[2, 23, 133, 2, 3], "id:13D5B0")),
    ]);
    der_seq(&[der_tlv(0xA4, &name)])
}

fn build_tpm_parts(cred: &Cred, signed: &[u8], tamper_extra: bool) -> (Vec<u8>, Vec<u8>) {
    let mut inner = Vec::new();
    inner.extend_from_slice(&0x0023u16.to_be_bytes()); // TPM_ALG_ECC
    inner.extend_from_slice(&0x000Bu16.to_be_bytes()); // nameAlg SHA256
    inner.extend_from_slice(&0u32.to_be_bytes()); // objectAttributes
    inner.extend_from_slice(&0u16.to_be_bytes()); // authPolicy
    inner.extend_from_slice(&0x0010u16.to_be_bytes()); // symmetric NULL
    inner.extend_from_slice(&0x0010u16.to_be_bytes()); // scheme NULL
    inner.extend_from_slice(&0x0003u16.to_be_bytes()); // curve NIST P256
    inner.extend_from_slice(&0x0010u16.to_be_bytes()); // kdf NULL
    inner.extend_from_slice(&32u16.to_be_bytes());
    inner.extend_from_slice(&cred.sec1[1..33]);
    inner.extend_from_slice(&32u16.to_be_bytes());
    inner.extend_from_slice(&cred.sec1[33..65]);
    let mut pub_area = Vec::new();
    pub_area.extend_from_slice(&(inner.len() as u16).to_be_bytes());
    pub_area.extend_from_slice(&inner);

    let mut name = vec![0x00, 0x0B];
    name.extend_from_slice(&Sha256::digest(&inner));
    let mut extra = Sha256::digest(signed).to_vec();
    if tamper_extra {
        extra[0] ^= 0x01;
    }
    let mut body = Vec::new();
    body.extend_from_slice(&0xFF54_4347u32.to_be_bytes());
    body.extend_from_slice(&0x8017u16.to_be_bytes());
    body.extend_from_slice(&0u16.to_be_bytes()); // qualifiedSigner
    body.extend_from_slice(&(extra.len() as u16).to_be_bytes());
    body.extend_from_slice(&extra);
    body.extend_from_slice(&[0u8; 17]); // clockInfo
    body.extend_from_slice(&[0u8; 8]); // firmwareVersion
    body.extend_from_slice(&(name.len() as u16).to_be_bytes());
    body.extend_from_slice(&name);
    body.extend_from_slice(&0u16.to_be_bytes()); // qualifiedName
    let mut cert_info = Vec::new();
    cert_info.extend_from_slice(&(body.len() as u16).to_be_bytes());
    cert_info.extend_from_slice(&body);
    (cert_info, pub_area)
}

fn android_key_desc(client_hash: &[u8]) -> Vec<u8> {
    der_seq(&[
        der_tlv(0x02, &[3]),
        der_tlv(0x0A, &[1]),
        der_tlv(0x02, &[4]),
        der_tlv(0x0A, &[1]),
        der_octet(client_hash),
        der_octet(&[]),
        der_seq(&[]),
        der_seq(&[]),
    ])
}

fn apple_nonce_ext(nonce: &[u8]) -> Vec<u8> {
    // 贴近 Apple 实际结构：SEQUENCE { [1] EXPLICIT OCTET STRING ( OCTET STRING nonce ) }
    der_seq(&[der_tlv(0xA1, &der_octet(&der_octet(nonce)))])
}

fn aia_ext(url: &str) -> Vec<u8> {
    der_seq(&[der_seq(&[
        der_oid(&[1, 3, 6, 1, 5, 5, 7, 48, 1]),
        der_tlv(0x86, url.as_bytes()),
    ])])
}

fn build_crl(ca_key: &KeyPair, ca_params: &CertificateParams, revoked_serials: &[u64]) -> Result<Vec<u8>> {
    let now = ::time::OffsetDateTime::now_utc();
    let revoked_certs = revoked_serials
        .iter()
        .map(|sn| RevokedCertParams {
            serial_number: SerialNumber::from(*sn),
            revocation_time: now - ::time::Duration::hours(1),
            reason_code: Some(rcgen::RevocationReason::KeyCompromise),
            invalidity_date: None,
        })
        .collect();
    let params = CertificateRevocationListParams {
        this_update: now - ::time::Duration::hours(1),
        next_update: now + ::time::Duration::days(1),
        crl_number: SerialNumber::from(42u64),
        issuing_distribution_point: None,
        revoked_certs,
        key_identifier_method: KeyIdMethod::Sha256,
    };
    let issuer = Issuer::from_params(ca_params, ca_key);
    let crl = params.signed_by(&issuer).map_err(|e| CoreError::Crypto(format!("crl: {e}")))?;
    Ok(crl.der().to_vec())
}

fn build_ocsp_response(ca_key: &KeyPair, ca_der: &[u8], leaf_serial: u64, status: &str) -> Result<Vec<u8>> {
    let (_, ca) = x509_parser::parse_x509_certificate(ca_der)
        .map_err(|e| CoreError::Invalid(format!("ca parse: {e}")))?;
    let (name_hash, key_hash) = sha1_issuer_name_and_key(&ca);
    let alg_sha1 = der_seq(&[der_oid(&[1, 3, 14, 3, 2, 26]), der_tlv(0x05, &[])]);
    let cert_id = der_seq(&[
        alg_sha1,
        der_octet(&name_hash),
        der_octet(&key_hash),
        der_integer(&leaf_serial.to_be_bytes()),
    ]);
    let now = chrono::Utc::now();
    let t_this = now.format("%Y%m%d%H%M%SZ").to_string();
    let t_next = (now + chrono::Duration::days(1)).format("%Y%m%d%H%M%SZ").to_string();
    let rev_time = (now - chrono::Duration::hours(1)).format("%Y%m%d%H%M%SZ").to_string();
    let status_tlv = match status {
        "good" => der_tlv(0x80, &[]),
        "revoked" => der_tlv(0xA1, &der_tlv(0x18, rev_time.as_bytes())),
        _ => der_tlv(0x82, &[]),
    };
    let single = der_seq(&[
        cert_id,
        status_tlv,
        der_tlv(0x18, t_this.as_bytes()),
        der_tlv(0xA0, &der_tlv(0x18, t_next.as_bytes())),
    ]);
    let by_name = der_tlv(0xA1, ca.subject().as_raw());
    let tbs = der_seq(&[by_name, der_tlv(0x18, t_this.as_bytes()), der_seq(&[single])]);
    let sig_der = ca_key.sign(&tbs).map_err(|e| CoreError::Crypto(format!("ocsp sign: {e}")))?;
    let alg_sig = der_seq(&[der_oid(&[1, 2, 840, 10045, 4, 3, 2])]);
    let mut bit = vec![0x00];
    bit.extend_from_slice(&sig_der);
    let basic = der_seq(&[tbs, alg_sig, der_tlv(0x03, &bit)]);
    let rb = der_seq(&[der_oid(&[1, 3, 6, 1, 5, 5, 7, 48, 1, 1]), der_octet(&basic)]);
    Ok(der_seq(&[der_tlv(0x0A, &[0]), der_tlv(0xA0, &rb)]))
}

fn bind_server() -> Result<(TcpListener, String)> {
    let l = TcpListener::bind("127.0.0.1:0").map_err(|e| CoreError::Invalid(format!("bind: {e}")))?;
    let port = l.local_addr().map_err(|e| CoreError::Invalid(format!("addr: {e}")))?.port();
    Ok((l, format!("127.0.0.1:{port}")))
}

fn find_subslice(hay: &[u8], needle: &[u8]) -> Option<usize> {
    hay.windows(needle.len()).position(|w| w == needle)
}

fn serve_conn(mut stream: std::net::TcpStream, routes: &HashMap<String, Vec<u8>>) {
    let _ = stream.set_read_timeout(Some(Duration::from_secs(3)));
    let mut buf = Vec::new();
    let mut tmp = [0u8; 2048];
    let header_end = loop {
        match stream.read(&mut tmp) {
            Ok(0) => break None,
            Ok(n) => {
                buf.extend_from_slice(&tmp[..n]);
                if let Some(pos) = find_subslice(&buf, b"\r\n\r\n") {
                    break Some(pos + 4);
                }
            }
            Err(_) => break None,
        }
    };
    let Some(he) = header_end else { return };
    let head = String::from_utf8_lossy(&buf[..he]).to_string();
    let first = head.lines().next().unwrap_or("");
    let path = first
        .split_whitespace()
        .nth(1)
        .unwrap_or("/")
        .split('?')
        .next()
        .unwrap_or("/")
        .to_string();
    let clen: usize = head
        .lines()
        .find(|l| l.to_ascii_lowercase().starts_with("content-length:"))
        .and_then(|l| l.split(':').nth(1))
        .and_then(|v| v.trim().parse().ok())
        .unwrap_or(0);
    while buf.len() < he + clen {
        match stream.read(&mut tmp) {
            Ok(0) => break,
            Ok(n) => buf.extend_from_slice(&tmp[..n]),
            Err(_) => break,
        }
    }
    let (status, body): (&str, &[u8]) = match routes.get(&path) {
        Some(b) => ("200 OK", b.as_slice()),
        None => ("404 Not Found", b"not found"),
    };
    let mut resp = format!(
        "HTTP/1.1 {status}\r\nContent-Length: {}\r\nConnection: close\r\nContent-Type: application/octet-stream\r\n\r\n",
        body.len()
    )
    .into_bytes();
    resp.extend_from_slice(body);
    let _ = stream.write_all(&resp);
    let _ = stream.flush();
}

fn spawn_server(listener: TcpListener, routes: Vec<(String, Vec<u8>)>) -> (Arc<AtomicBool>, thread::JoinHandle<()>) {
    let map: HashMap<String, Vec<u8>> = routes.into_iter().collect();
    let _ = listener.set_nonblocking(true);
    let stop = Arc::new(AtomicBool::new(false));
    let s = stop.clone();
    let handle = thread::spawn(move || {
        while !s.load(Ordering::SeqCst) {
            match listener.accept() {
                Ok((stream, _)) => serve_conn(stream, &map),
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => thread::sleep(Duration::from_millis(5)),
                Err(_) => break,
            }
        }
    });
    (stop, handle)
}

fn build_mds_blob(mds_ca_key: &KeyPair, mds_ca_params: &CertificateParams, payload: &Value) -> Result<String> {
    let leaf_key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("mds leaf key: {e}")))?;
    let leaf = make_leaf(mds_ca_key, mds_ca_params, &leaf_key, LeafSpec::default())?;
    let header = json!({"alg": "ES256", "typ": "JWT", "x5c": [B64.encode(&leaf)]});
    let h64 = B64URL.encode(serde_json::to_vec(&header)?.as_slice());
    let p64 = B64URL.encode(serde_json::to_vec(payload)?.as_slice());
    let signing_input = format!("{h64}.{p64}");
    let der = leaf_key
        .sign(signing_input.as_bytes())
        .map_err(|e| CoreError::Crypto(format!("mds jwt sign: {e}")))?;
    let sig = p256::ecdsa::Signature::from_der(&der)
        .map_err(|e| CoreError::Crypto(format!("mds sig der: {e}")))?;
    let raw = sig.to_bytes();
    Ok(format!("{signing_input}.{}", B64URL.encode(&raw[..])))
}

fn mds_payload(now: chrono::DateTime<chrono::Utc>, aaguid: &str, root_b64: &str, status: &str, next_update: &str) -> Value {
    let _ = now;
    json!({
        "legalHeader": "AGI Engine test MDS blob",
        "no": 7,
        "nextUpdate": next_update,
        "entries": [{
            "aaguid": aaguid,
            "metadataStatement": {
                "description": "AGI Test Authenticator",
                "aaguid": aaguid,
                "attestationRootCertificates": [root_b64]
            },
            "statusReports": [{
                "status": status,
                "effectiveDate": "2026-01-01"
            }]
        }]
    })
}

pub fn run() -> Result<Value> {
    // --- 通用 PKI / 凭据 / authData ---
    let (ca_key, ca_params, ca_der) = new_ca("AGI Test Attestation CA")?;
    let cred = new_cred()?;
    let rp_id = "example.com";
    let aaguid = [0xABu8; 16];
    let auth_data = build_auth_data(rp_id, b"cred-selftest-ext", &cred.cose, &aaguid);
    let client_data = b"{\"type\":\"webauthn.create\",\"challenge\":\"selftest\",\"origin\":\"https://example.com\"}";
    let client_hash = Sha256::digest(client_data).to_vec();
    let mut signed = auth_data.clone();
    signed.extend_from_slice(&client_hash);
    let rp_hash = Sha256::digest(rp_id.as_bytes());
    let roots_policy = AttestationPolicy::offline(vec![ca_der.clone()]);

    // --- TPM ---
    let aik = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("aik: {e}")))?;
    let tpm_leaf = make_leaf(
        &ca_key,
        &ca_params,
        &aik,
        LeafSpec {
            empty_subject: true,
            eku: vec![ExtendedKeyUsagePurpose::Other(vec![2, 23, 133, 8, 3])],
            custom_extensions: vec![CustomExtension::from_oid_content(&[2, 5, 29, 17], tpm_san_der())],
            ..Default::default()
        },
    )?;
    let x5c = vec![tpm_leaf.clone(), ca_der.clone()];
    let (cert_info, pub_area) = build_tpm_parts(&cred, &signed, false);
    let tpm_sig = aik.sign(&cert_info).map_err(|e| CoreError::Crypto(format!("tpm sig: {e}")))?;
    let tpm_stmt = vec![
        (Cbor::Text("ver".into()), Cbor::Text("2.0".into())),
        (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
        (Cbor::Text("sig".into()), Cbor::Bytes(tpm_sig)),
        (Cbor::Text("certInfo".into()), Cbor::Bytes(cert_info)),
        (Cbor::Text("pubArea".into()), Cbor::Bytes(pub_area)),
        (Cbor::Text("x5c".into()), x5c_cbor(&x5c)),
    ];
    let tpm_ok = run_verify("tpm", &tpm_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy)?;
    let (bad_info, bad_pub) = build_tpm_parts(&cred, &signed, true);
    let bad_sig = aik.sign(&bad_info).map_err(|e| CoreError::Crypto(format!("tpm bad sig: {e}")))?;
    let bad_tpm_stmt = vec![
        (Cbor::Text("ver".into()), Cbor::Text("2.0".into())),
        (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
        (Cbor::Text("sig".into()), Cbor::Bytes(bad_sig)),
        (Cbor::Text("certInfo".into()), Cbor::Bytes(bad_info)),
        (Cbor::Text("pubArea".into()), Cbor::Bytes(bad_pub)),
        (Cbor::Text("x5c".into()), x5c_cbor(&x5c)),
    ];
    let tpm_tamper_rejected = run_verify("tpm", &bad_tpm_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy).is_err();

    // --- android-key ---
    let android_leaf = make_leaf(
        &ca_key,
        &ca_params,
        &cred.key,
        LeafSpec {
            custom_extensions: vec![CustomExtension::from_oid_content(
                &[1, 3, 6, 1, 4, 1, 11129, 2, 1, 17],
                android_key_desc(&client_hash),
            )],
            ..Default::default()
        },
    )?;
    let android_x5c = vec![android_leaf.clone(), ca_der.clone()];
    let android_sig = cred.key.sign(&signed).map_err(|e| CoreError::Crypto(format!("android sig: {e}")))?;
    let android_stmt = vec![
        (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
        (Cbor::Text("sig".into()), Cbor::Bytes(android_sig)),
        (Cbor::Text("x5c".into()), x5c_cbor(&android_x5c)),
    ];
    let android_ok = run_verify("android-key", &android_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy)?;
    let wrong_challenge = Sha256::digest(b"wrong-client-data").to_vec();
    let bad_android_leaf = make_leaf(
        &ca_key,
        &ca_params,
        &cred.key,
        LeafSpec {
            custom_extensions: vec![CustomExtension::from_oid_content(
                &[1, 3, 6, 1, 4, 1, 11129, 2, 1, 17],
                android_key_desc(&wrong_challenge),
            )],
            ..Default::default()
        },
    )?;
    let bad_android_stmt = vec![
        (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
        (Cbor::Text("sig".into()), Cbor::Bytes(cred.key.sign(&signed).map_err(|e| CoreError::Crypto(format!("sig: {e}")))?)),
        (Cbor::Text("x5c".into()), x5c_cbor(&[bad_android_leaf, ca_der.clone()])),
    ];
    let android_tamper_rejected = run_verify("android-key", &bad_android_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy).is_err();

    // --- apple ---
    let nonce = Sha256::digest(&signed).to_vec();
    let apple_leaf = make_leaf(
        &ca_key,
        &ca_params,
        &cred.key,
        LeafSpec {
            custom_extensions: vec![CustomExtension::from_oid_content(
                &[1, 2, 840, 113635, 100, 8, 2],
                apple_nonce_ext(&nonce),
            )],
            ..Default::default()
        },
    )?;
    let apple_stmt = vec![(Cbor::Text("x5c".into()), x5c_cbor(&[apple_leaf, ca_der.clone()]))];
    let apple_ok = run_verify("apple", &apple_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy)?;
    let bad_apple_leaf = make_leaf(
        &ca_key,
        &ca_params,
        &cred.key,
        LeafSpec {
            custom_extensions: vec![CustomExtension::from_oid_content(
                &[1, 2, 840, 113635, 100, 8, 2],
                apple_nonce_ext(&Sha256::digest(b"wrong-nonce")),
            )],
            ..Default::default()
        },
    )?;
    let bad_apple_stmt = vec![(Cbor::Text("x5c".into()), x5c_cbor(&[bad_apple_leaf, ca_der.clone()]))];
    let apple_tamper_rejected = run_verify("apple", &bad_apple_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &roots_policy).is_err();

    // --- 吊销：CRL + OCSP（本地 HTTP 服务）---
    let (listener, host) = bind_server()?;
    let base = format!("http://{host}");
    let crl_good = build_crl(&ca_key, &ca_params, &[])?;
    let crl_revoked = build_crl(&ca_key, &ca_params, &[777u64])?;
    let ocsp_good = build_ocsp_response(&ca_key, &ca_der, 888, "good")?;
    let ocsp_revoked = build_ocsp_response(&ca_key, &ca_der, 889, "revoked")?;
    let ocsp_wrong_certid = build_ocsp_response(&ca_key, &ca_der, 999, "good")?;
    let routes = vec![
        ("/crl-good.der".to_string(), crl_good),
        ("/crl-revoked.der".to_string(), crl_revoked),
        ("/ocsp-good".to_string(), ocsp_good),
        ("/ocsp-revoked".to_string(), ocsp_revoked),
        ("/ocsp-wrong".to_string(), ocsp_wrong_certid),
    ];
    let (stop, handle) = spawn_server(listener, routes);
    let rev_policy = AttestationPolicy {
        roots: vec![ca_der.clone()],
        revocation: RevocationMode::Strict,
        timeout: Duration::from_millis(3000),
        allow_private_http: true,
        mds: None,
    };
    let rev_key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("rev key: {e}")))?;

    let packed_leaf = |sn: u64, cdp: Vec<CrlDistributionPoint>, custom: Vec<CustomExtension>| -> Result<Vec<u8>> {
        make_leaf(
            &ca_key,
            &ca_params,
            &rev_key,
            LeafSpec {
                cdp,
                custom_extensions: custom,
                serial: Some(sn),
                ..Default::default()
            },
        )
    };
    let packed_stmt = |leaf: Vec<u8>| -> Result<Vec<(Cbor, Cbor)>> {
        Ok(vec![
            (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
            (Cbor::Text("sig".into()), Cbor::Bytes(rev_key.sign(&signed).map_err(|e| CoreError::Crypto(format!("packed sig: {e}")))?)),
            (Cbor::Text("x5c".into()), x5c_cbor(&[leaf, ca_der.clone()])),
        ])
    };

    // CRL good
    let crl_good_leaf = packed_leaf(
        770,
        vec![CrlDistributionPoint { uris: vec![format!("{base}/crl-good.der")] }],
        vec![],
    )?;
    let crl_good_res = run_verify("packed", &packed_stmt(crl_good_leaf)?, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &rev_policy)?;
    let crl_good_ok = crl_good_res
        .revocation
        .as_ref()
        .map(|r| r.checked && r.status == "good" && r.methods.iter().any(|m| m.starts_with("crl:good")))
        .unwrap_or(false);

    // CRL revoked
    let crl_bad_leaf = packed_leaf(
        777,
        vec![CrlDistributionPoint { uris: vec![format!("{base}/crl-revoked.der")] }],
        vec![],
    )?;
    let crl_revoked_rejected = match run_verify("packed", &packed_stmt(crl_bad_leaf)?, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &rev_policy) {
        Err(e) => e.to_string().contains("revoked"),
        Ok(_) => false,
    };

    // OCSP good（仅 AIA，无 CDP → 必须走 OCSP）
    let ocsp_good_leaf = packed_leaf(
        888,
        vec![],
        vec![CustomExtension::from_oid_content(
            &[1, 3, 6, 1, 5, 5, 7, 1, 1],
            aia_ext(&format!("{base}/ocsp-good")),
        )],
    )?;
    let ocsp_good_res = run_verify("packed", &packed_stmt(ocsp_good_leaf)?, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &rev_policy)?;
    let ocsp_good_ok = ocsp_good_res
        .revocation
        .as_ref()
        .map(|r| r.checked && r.status == "good" && r.methods.iter().any(|m| m.starts_with("ocsp:good")))
        .unwrap_or(false);

    // OCSP revoked
    let ocsp_bad_leaf = packed_leaf(
        889,
        vec![],
        vec![CustomExtension::from_oid_content(
            &[1, 3, 6, 1, 5, 5, 7, 1, 1],
            aia_ext(&format!("{base}/ocsp-revoked")),
        )],
    )?;
    let ocsp_revoked_rejected = match run_verify("packed", &packed_stmt(ocsp_bad_leaf)?, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &rev_policy) {
        Err(e) => e.to_string().contains("revoked"),
        Ok(_) => false,
    };

    // OCSP CertID 不匹配（返回了别的序列号的 good 响应）必须判为校验失败（strict 下拒绝）
    let ocsp_wrong_leaf = packed_leaf(
        890,
        vec![],
        vec![CustomExtension::from_oid_content(
            &[1, 3, 6, 1, 5, 5, 7, 1, 1],
            aia_ext(&format!("{base}/ocsp-wrong")),
        )],
    )?;
    let ocsp_certid_mismatch_rejected = match run_verify("packed", &packed_stmt(ocsp_wrong_leaf)?, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &rev_policy) {
        Err(e) => e.to_string().contains("revocation-check-failed") || e.to_string().contains("CertID"),
        Ok(_) => false,
    };

    stop.store(true, Ordering::SeqCst);
    let _ = handle.join();

    // --- FIDO MDS ---
    let (mds_ca_key, mds_ca_params, mds_ca_der) = new_ca("AGI Test MDS Root")?;
    let (vendor_ca_key, vendor_ca_params, vendor_ca_der) = new_ca("AGI Test Vendor Root")?;
    let vendor_leaf = make_leaf(
        &vendor_ca_key,
        &vendor_ca_params,
        &cred.key,
        LeafSpec {
            custom_extensions: vec![CustomExtension::from_oid_content(
                &[1, 2, 840, 113635, 100, 8, 2],
                apple_nonce_ext(&nonce),
            )],
            ..Default::default()
        },
    )?;
    let vendor_stmt = vec![(Cbor::Text("x5c".into()), x5c_cbor(&[vendor_leaf, vendor_ca_der.clone()]))];
    let now = chrono::Utc::now();
    let next_update = (now + chrono::Duration::days(1)).format("%Y-%m-%d").to_string();
    let ag_str = hex::encode(aaguid);
    let root_b64 = B64.encode(&vendor_ca_der);
    let tmp_blob = std::env::temp_dir().join(format!(
        "agi-mds-selftest-{}.jwt",
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
    ));
    let write_blob = |blob: &str| -> Result<()> {
        std::fs::write(&tmp_blob, blob).map_err(|e| CoreError::Invalid(format!("write mds blob: {e}")))
    };
    let mds_policy_for = |blob_path: std::path::PathBuf| AttestationPolicy {
        roots: vec![],
        revocation: RevocationMode::Off,
        timeout: Duration::from_millis(3000),
        allow_private_http: false,
        mds: Some(MdsConfig {
            blob_path: Some(blob_path),
            url: None,
            roots: vec![mds_ca_der.clone()],
            timeout: Duration::from_millis(3000),
        }),
    };

    // 命中 + 元数据根证书建立信任
    let payload = mds_payload(now, &ag_str, &root_b64, "FIDO_CERTIFIED_L1", &next_update);
    let blob = build_mds_blob(&mds_ca_key, &mds_ca_params, &payload)?;
    write_blob(&blob)?;
    let mds_policy = mds_policy_for(tmp_blob.clone());
    let mds_ok = run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &mds_policy)?;
    let mds_matched = mds_ok.mds.as_ref().map(|m| m.verified && m.matched && m.status.as_deref() == Some("FIDO_CERTIFIED_L1")).unwrap_or(false);
    let mds_trusted = mds_ok.trusted_by_mds && mds_ok.trusted && mds_ok.mds.as_ref().map(|m| m.trustedByMetadata && m.metadataRoots == 1).unwrap_or(false);

    // 状态 REVOKED 拒绝（同时覆盖“状态报告拒绝”）
    let revoked_payload = mds_payload(now, &ag_str, &root_b64, "REVOKED", &next_update);
    write_blob(&build_mds_blob(&mds_ca_key, &mds_ca_params, &revoked_payload)?)?;
    let mds_revoked_rejected = match run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &mds_policy) {
        Err(e) => e.to_string().contains("REVOKED"),
        Ok(_) => false,
    };

    // 过期 nextUpdate 拒绝
    let expired_payload = mds_payload(now, &ag_str, &root_b64, "FIDO_CERTIFIED", "2020-01-01");
    write_blob(&build_mds_blob(&mds_ca_key, &mds_ca_params, &expired_payload)?)?;
    let mds_expired_rejected = match run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &mds_policy) {
        Err(e) => e.to_string().contains("已过期"),
        Ok(_) => false,
    };

    // 篡改 JWT 签名拒绝
    let mut tampered = blob.clone();
    let last = tampered.pop().unwrap();
    let repl = if last == 'A' { 'B' } else { 'A' };
    tampered.push(repl);
    write_blob(&tampered)?;
    let mds_tampered_rejected = that_err(run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &mds_policy));

    // AAGUID 不匹配拒绝
    write_blob(&blob)?;
    let other_ag = [0xCDu8; 16];
    let mds_unmatched_rejected = that_err(run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&other_ag), &mds_policy));

    // MDS 根不匹配拒绝（错误信任根）
    let wrong_mds_policy = AttestationPolicy {
        roots: vec![],
        revocation: RevocationMode::Off,
        timeout: Duration::from_millis(3000),
        allow_private_http: false,
        mds: Some(MdsConfig {
            blob_path: Some(tmp_blob.clone()),
            url: None,
            roots: vec![vendor_ca_der.clone()],
            timeout: Duration::from_millis(3000),
        }),
    };
    let mds_untrusted_rejected = that_err(run_verify("apple", &vendor_stmt, &auth_data, &signed, &client_hash, &cred, &rp_hash, Some(&aaguid), &wrong_mds_policy));

    let _ = std::fs::remove_file(&tmp_blob);

    let all_ok = tpm_ok.verified
        && tpm_ok.trusted
        && tpm_ok.att_type == "basic"
        && tpm_tamper_rejected
        && android_ok.verified
        && android_ok.trusted
        && android_tamper_rejected
        && apple_ok.verified
        && apple_ok.trusted
        && apple_ok.att_type == "anonca"
        && apple_tamper_rejected
        && crl_good_ok
        && crl_revoked_rejected
        && ocsp_good_ok
        && ocsp_revoked_rejected
        && ocsp_certid_mismatch_rejected
        && mds_matched
        && mds_trusted
        && mds_revoked_rejected
        && mds_expired_rejected
        && mds_tampered_rejected
        && mds_unmatched_rejected
        && mds_untrusted_rejected;

    Ok(json!({
        "ok": all_ok,
        "formats": {
            "tpm": {
                "verified": tpm_ok.verified,
                "trusted": tpm_ok.trusted,
                "type": tpm_ok.att_type,
                "tamperedRejected": tpm_tamper_rejected
            },
            "androidKey": {
                "verified": android_ok.verified,
                "trusted": android_ok.trusted,
                "type": android_ok.att_type,
                "challengeMismatchRejected": android_tamper_rejected
            },
            "apple": {
                "verified": apple_ok.verified,
                "trusted": apple_ok.trusted,
                "type": apple_ok.att_type,
                "nonceMismatchRejected": apple_tamper_rejected
            }
        },
        "revocation": {
            "crlGood": crl_good_ok,
            "crlRevokedRejected": crl_revoked_rejected,
            "ocspGood": ocsp_good_ok,
            "ocspRevokedRejected": ocsp_revoked_rejected,
            "ocspCertIdMismatchRejected": ocsp_certid_mismatch_rejected
        },
        "mds": {
            "matched": mds_matched,
            "trustedByMetadata": mds_trusted,
            "revokedRejected": mds_revoked_rejected,
            "expiredRejected": mds_expired_rejected,
            "tamperedRejected": mds_tampered_rejected,
            "unmatchedRejected": mds_unmatched_rejected,
            "untrustedRootRejected": mds_untrusted_rejected
        },
        "supportedFormats": SUPPORTED_FORMATS,
        "note": "本地 rcgen 真实 X.509 链 + 临时 HTTP 服务的自测：覆盖 TPM/android-key/Apple 格式、OCSP/CRL 吊销与 FIDO MDS JWT 校验；非真实硬件/厂商根"
    }))
}

fn that_err<T>(r: Result<T>) -> bool {
    r.is_err()
}

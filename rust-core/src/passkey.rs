//! Passkey（WebAuthn）本机验证：
//! - 注册：解析 attestationObject（CBOR），校验 clientData / authData，验证 `packed`（x5c 证书链或 self）与 `fido-u2f`
//!   attestation 签名、证书链、有效期、非 CA、AAGUID 扩展一致性，并可按配置的信任根判定 `trusted`。
//! - 断言：保存的 ES256 公钥验签（rpIdHash / UP / 签名 / 计数器防回退）。
//! - `passkey selftest` 用软件认证器生成真实 X.509 测试链 + packed attestation 做端到端自测（非硬件安全密钥）。

use crate::crypto::random_bytes;
use crate::db::Core;
use crate::error::{CoreError, Result};
use crate::memory::{now_iso, now_ms, sha256_hex};
use base64::engine::general_purpose::URL_SAFE_NO_PAD as B64URL;
use base64::Engine;
use ciborium::value::Value as Cbor;
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::Cursor;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PasskeyInfo {
    pub cred_id: String,
    pub rp_id: String,
    pub alg: i64,
    pub sign_count: u32,
    pub name: String,
    pub created_at: String,
    #[serde(default)]
    pub attestation_fmt: String,
    #[serde(default)]
    pub attestation_type: String,
    #[serde(default)]
    pub aaguid: String,
    #[serde(default)]
    pub attestation_trusted: bool,
}

#[derive(Debug, Clone, Deserialize)]
pub struct AssertionInput {
    pub id: String,
    pub challenge: String,
    pub client_data: String,
    pub auth_data: String,
    pub sig: String,
    #[serde(default)]
    pub origin: Option<String>,
}

fn b64url_decode(s: &str) -> Result<Vec<u8>> {
    B64URL
        .decode(s.trim().trim_end_matches('='))
        .map_err(|e| CoreError::Invalid(format!("bad base64url: {e}")))
}

fn b64url_encode(b: &[u8]) -> String {
    B64URL.encode(b)
}

/// 从 COSE_Key（CBOR）解析 P-256 公钥为 65 字节 SEC1（0x04||x||y）。
pub fn parse_cose_es256(cose: &[u8]) -> Result<Vec<u8>> {
    let val: Cbor = ciborium::de::from_reader(cose)
        .map_err(|e| CoreError::Invalid(format!("cose parse: {e}")))?;
    let Cbor::Map(entries) = val else {
        return Err(CoreError::Invalid("cose key must be a map".into()));
    };
    let mut kty = None;
    let mut alg = None;
    let mut crv = None;
    let mut x: Option<Vec<u8>> = None;
    let mut y: Option<Vec<u8>> = None;
    for (k, v) in entries {
        let key: i128 = match k {
            Cbor::Integer(i) => i.try_into().map_err(|_| CoreError::Invalid("cose key int".into()))?,
            _ => continue,
        };
        match key {
            1 => kty = v.as_integer().and_then(|i| i128::try_from(i).ok()),
            3 => alg = v.as_integer().and_then(|i| i128::try_from(i).ok()),
            -1 => crv = v.as_integer().and_then(|i| i128::try_from(i).ok()),
            -2 => x = v.as_bytes().cloned(),
            -3 => y = v.as_bytes().cloned(),
            _ => {}
        }
    }
    if kty != Some(2) {
        return Err(CoreError::Invalid("cose kty 必须为 EC2(2)".into()));
    }
    if alg != Some(-7) {
        return Err(CoreError::Invalid("仅支持 ES256(alg=-7)".into()));
    }
    if crv != Some(1) {
        return Err(CoreError::Invalid("仅支持 P-256(crv=1)".into()));
    }
    let (Some(x), Some(y)) = (x, y) else {
        return Err(CoreError::Invalid("cose 缺少 x/y 坐标".into()));
    };
    if x.len() != 32 || y.len() != 32 {
        return Err(CoreError::Invalid("P-256 坐标必须为 32 字节".into()));
    }
    let mut sec1 = Vec::with_capacity(65);
    sec1.push(0x04);
    sec1.extend_from_slice(&x);
    sec1.extend_from_slice(&y);
    p256::ecdsa::VerifyingKey::from_sec1_bytes(&sec1)
        .map_err(|_| CoreError::Invalid("无效的 P-256 公钥点".into()))?;
    Ok(sec1)
}

fn encode_cose_es256(x: &[u8], y: &[u8]) -> Vec<u8> {
    let map = Cbor::Map(vec![
        (Cbor::Integer(1.into()), Cbor::Integer(2.into())),
        (Cbor::Integer(3.into()), Cbor::Integer((-7).into())),
        (Cbor::Integer((-1).into()), Cbor::Integer(1.into())),
        (Cbor::Integer((-2).into()), Cbor::Bytes(x.to_vec())),
        (Cbor::Integer((-3).into()), Cbor::Bytes(y.to_vec())),
    ]);
    let mut out = Vec::new();
    ciborium::ser::into_writer(&map, &mut out).expect("cbor encode");
    out
}

fn cbor_get<'a>(entries: &'a [(Cbor, Cbor)], key: &str) -> Option<&'a Cbor> {
    entries
        .iter()
        .find(|(k, _)| matches!(k, Cbor::Text(s) if s == key))
        .map(|(_, v)| v)
}

fn as_text(v: &Cbor) -> Option<String> {
    match v {
        Cbor::Text(s) => Some(s.clone()),
        _ => None,
    }
}

fn as_i64(v: &Cbor) -> Option<i64> {
    v.as_integer().and_then(|i| i64::try_from(i).ok())
}

fn as_bytes(v: &Cbor) -> Option<Vec<u8>> {
    v.as_bytes().map(|b| b.clone())
}

fn as_bytes_array(v: &Cbor) -> Option<Vec<Vec<u8>>> {
    let Cbor::Array(items) = v else { return None };
    let mut out = Vec::new();
    for it in items {
        out.push(it.as_bytes()?.clone());
    }
    Some(out)
}

fn cbor_to_vec(v: &Cbor) -> Result<Vec<u8>> {
    let mut out = Vec::new();
    ciborium::ser::into_writer(v, &mut out)
        .map_err(|e| CoreError::Invalid(format!("cbor encode: {e}")))?;
    Ok(out)
}

struct AuthDataInfo {
    origin_rp_hash: Vec<u8>,
    flags: u8,
    sign_count: u32,
    aaguid: Option<[u8; 16]>,
    cred_id: Option<Vec<u8>>,
    cose: Option<Vec<u8>>,
}

fn parse_auth_data(bytes: &[u8]) -> Result<AuthDataInfo> {
    if bytes.len() < 37 {
        return Err(CoreError::Invalid("authData 过短".into()));
    }
    let origin_rp_hash = bytes[0..32].to_vec();
    let flags = bytes[32];
    let sign_count = u32::from_be_bytes([bytes[33], bytes[34], bytes[35], bytes[36]]);
    let mut aaguid = None;
    let mut cred_id = None;
    let mut cose = None;
    if flags & 0x40 != 0 {
        // AT：attested credential data
        if bytes.len() < 55 {
            return Err(CoreError::Invalid("authData 缺少 attestedCredentialData".into()));
        }
        let mut ag = [0u8; 16];
        ag.copy_from_slice(&bytes[37..53]);
        aaguid = Some(ag);
        let cred_len = u16::from_be_bytes([bytes[55 - 2], bytes[55 - 1]]) as usize;
        let cs = 55usize;
        if cred_len == 0 || cs + cred_len > bytes.len() {
            return Err(CoreError::Invalid("authData 凭据 ID 长度非法".into()));
        }
        cred_id = Some(bytes[cs..cs + cred_len].to_vec());
        let rest = &bytes[cs + cred_len..];
        if !rest.is_empty() {
            let mut cur = Cursor::new(rest);
            let val: Cbor = ciborium::de::from_reader(&mut cur)
                .map_err(|e| CoreError::Invalid(format!("credentialPublicKey CBOR 非法: {e}")))?;
            cose = Some(cbor_to_vec(&val)?);
        }
    }
    Ok(AuthDataInfo { origin_rp_hash, flags, sign_count, aaguid, cred_id, cose })
}

/// 用 X.509 证书公钥验证签名（ES256 / RS256）。
fn verify_with_cert(cert: &x509_parser::certificate::X509Certificate<'_>, alg: i64, msg: &[u8], sig: &[u8]) -> Result<()> {
    let spki = cert.public_key();
    verify_with_spki(spki, alg, msg, sig)
}

fn verify_with_spki(spki: &x509_parser::x509::SubjectPublicKeyInfo<'_>, alg: i64, msg: &[u8], sig: &[u8]) -> Result<()> {
    use p256::ecdsa::signature::Verifier;
    use p256::pkcs8::DecodePublicKey;
    match alg {
        -7 => {
            let pk = p256::PublicKey::from_public_key_der(spki.raw)
                .map_err(|_| CoreError::Invalid(" attestation 证书公钥不是 P-256".into()))?;
            let vk = p256::ecdsa::VerifyingKey::from(&pk);
            let s = p256::ecdsa::Signature::from_der(sig)
                .or_else(|_| p256::ecdsa::Signature::from_slice(sig))
                .map_err(|_| CoreError::Invalid("ES256 签名编码非法".into()))?;
            vk.verify(msg, &s).map_err(|_| CoreError::Crypto("attestation ES256 签名无效".into()))
        }
        -257 => {
            use rsa::pkcs1v15;
            use rsa::pkcs8::DecodePublicKey;
            let pk = rsa::RsaPublicKey::from_public_key_der(spki.raw)
                .map_err(|_| CoreError::Invalid("attestation 证书公钥不是 RSA".into()))?;
            let vk = pkcs1v15::VerifyingKey::<Sha256>::new(pk);
            let s = pkcs1v15::Signature::try_from(sig)
                .map_err(|_| CoreError::Invalid("RS256 签名长度非法".into()))?;
            vk.verify(msg, &s).map_err(|_| CoreError::Crypto("attestation RS256 签名无效".into()))
        }
        other => Err(CoreError::Invalid(format!("不支持的 attestation 签名算法 alg={other}"))),
    }
}

fn verify_ecdsa_sec1(sec1: &[u8], msg: &[u8], sig: &[u8]) -> Result<()> {
    use p256::ecdsa::signature::Verifier;
    let vk = p256::ecdsa::VerifyingKey::from_sec1_bytes(sec1)
        .map_err(|_| CoreError::Invalid("凭据公钥非法".into()))?;
    let s = p256::ecdsa::Signature::from_der(sig)
        .or_else(|_| p256::ecdsa::Signature::from_slice(sig))
        .map_err(|_| CoreError::Invalid("ES256 签名编码非法".into()))?;
    vk.verify(msg, &s).map_err(|_| CoreError::Crypto("ES256 签名无效".into()))
}

struct ChainInfo {
    chain_len: usize,
    leaf_subject: String,
    leaf_issuer: String,
    trusted: bool,
}

fn check_chain(x5c: &[Vec<u8>], roots: &[Vec<u8>]) -> Result<ChainInfo> {
    if x5c.is_empty() {
        return Err(CoreError::Invalid("x5c 证书链为空".into()));
    }
    let mut certs = Vec::new();
    for der in x5c {
        let (rem, cert) = x509_parser::parse_x509_certificate(der)
            .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
        if !rem.is_empty() {
            return Err(CoreError::Invalid("x5c 证书尾部存在多余数据".into()));
        }
        certs.push(cert);
    }
    let leaf = &certs[0];
    if !leaf.validity().is_valid() {
        return Err(CoreError::Invalid("attestation 证书不在有效期内".into()));
    }
    if let Ok(Some(bc)) = leaf.basic_constraints() {
        if bc.value.ca {
            return Err(CoreError::Invalid("attestation 叶子证书不得为 CA".into()));
        }
    }
    for i in 0..certs.len().saturating_sub(1) {
        certs[i]
            .verify_signature(Some(certs[i + 1].public_key()))
            .map_err(|_| CoreError::Crypto(format!("x5c 证书链第 {} 级签名无效", i)))?;
        if !certs[i + 1].validity().is_valid() {
            return Err(CoreError::Invalid("attestation 链证书不在有效期内".into()));
        }
    }
    let last_der = x5c.last().unwrap();
    let mut trusted = false;
    for r in roots {
        if r == last_der {
            trusted = true;
            break;
        }
        if let Ok((_, rc)) = x509_parser::parse_x509_certificate(r) {
            if certs.last().unwrap().verify_signature(Some(rc.public_key())).is_ok() && rc.validity().is_valid() {
                trusted = true;
                break;
            }
        }
    }
    Ok(ChainInfo {
        chain_len: x5c.len(),
        leaf_subject: leaf.subject().to_string(),
        leaf_issuer: leaf.issuer().to_string(),
        trusted,
    })
}

/// 若叶子证书带 FIDO AAGUID 扩展（1.3.6.1.4.1.45724.1.1.4），必须与 authData 中的 AAGUID 一致。
fn check_aaguid_extension(leaf_der: &[u8], aaguid: &[u8; 16]) -> Result<()> {
    let (_, cert) = x509_parser::parse_x509_certificate(leaf_der)
        .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
    for ext in cert.extensions() {
        if ext.oid.to_id_string() == "1.3.6.1.4.1.45724.1.1.4" {
            let v = ext.value;
            if v.len() == 18 && v[0] == 0x04 && v[1] == 0x10 {
                if &v[2..18] != aaguid {
                    return Err(CoreError::Invalid("attestation 证书 AAGUID 扩展与 authData 不一致".into()));
                }
                return Ok(());
            }
            return Err(CoreError::Invalid("attestation AAGUID 扩展格式非法".into()));
        }
    }
    Ok(())
}

fn origin_host(origin: &str) -> (String, String) {
    let no_scheme = origin.split_once("://").map(|(_, r)| r).unwrap_or(origin);
    let hostport = no_scheme.split('/').next().unwrap_or(no_scheme);
    let host = hostport.split(':').next().unwrap_or(hostport).to_lowercase();
    (no_scheme.to_lowercase(), host)
}

fn check_origin(origin: &str, rp_id: &str, expected_origin: Option<&str>) -> bool {
    if let Some(exp) = expected_origin {
        if !exp.trim().is_empty() {
            let e = exp.trim().trim_end_matches('/').to_lowercase();
            if origin.trim_end_matches('/').to_lowercase() != e {
                return false;
            }
        }
    }
    let (_, host) = origin_host(origin);
    let rp = rp_id.to_lowercase();
    host == rp || host.ends_with(&format!(".{rp}"))
}

fn parse_client_data(client_bytes: &[u8], expected_type: &str, challenge: &str, rp_id: &str, expected_origin: Option<&str>) -> Result<Value> {
    let client: Value = serde_json::from_slice(client_bytes)
        .map_err(|_| CoreError::Invalid("bad-client-data-json".into()))?;
    let ctype = client.get("type").and_then(|v| v.as_str()).unwrap_or("");
    if ctype != expected_type {
        return Err(CoreError::Invalid(format!("client-data-type 必须为 {expected_type}")));
    }
    let got_chal = client.get("challenge").and_then(|v| v.as_str()).unwrap_or("");
    if got_chal.trim_end_matches('=') != challenge.trim_end_matches('=') {
        return Err(CoreError::Invalid("challenge-mismatch".into()));
    }
    let origin = client.get("origin").and_then(|v| v.as_str()).unwrap_or("");
    if !check_origin(origin, rp_id, expected_origin) {
        return Err(CoreError::Invalid("origin-mismatch".into()));
    }
    if client.get("crossOrigin").and_then(|v| v.as_bool()) == Some(true) {
        return Err(CoreError::Invalid("cross-origin 不允许".into()));
    }
    Ok(client)
}

/// 兼容入口：仅保存公钥（未携带 attestationObject）。保留用于旧客户端与软件调试。
pub fn register(conn: &Connection, cred_id: &str, cose: &[u8], rp_id: &str, name: &str) -> Result<Value> {
    let cred = cred_id.trim();
    if cred.is_empty() || cred.len() > 512 {
        return Err(CoreError::Invalid("cred_id 非法".into()));
    }
    if rp_id.trim().is_empty() {
        return Err(CoreError::Invalid("rp_id 必填".into()));
    }
    let sec1 = parse_cose_es256(cose)?;
    store_passkey(conn, cred, &sec1, rp_id.trim(), name.trim(), "legacy", "unverified", "", false)?;
    Ok(json!({
        "ok": true, "credId": cred, "rpId": rp_id.trim(), "alg": -7,
        "name": name.trim(), "createdAt": now_iso(),
        "attestation": {"format":"legacy","verified":false,"type":"none","trusted":false},
        "note": "未携带 attestationObject，仅保存公钥；完整注册请提交 attestationObject + clientDataJSON"
    }))
}

#[allow(clippy::too_many_arguments)]
fn store_passkey(
    conn: &Connection,
    cred: &str,
    sec1: &[u8],
    rp_id: &str,
    name: &str,
    fmt: &str,
    att_type: &str,
    aaguid: &str,
    trusted: bool,
) -> Result<()> {
    let created = now_iso();
    conn.execute(
        "INSERT INTO passkeys(cred_id, public_key_sec1, alg, rp_id, sign_count, name, created_at,
             attestation_fmt, attestation_type, aaguid, attestation_trusted)
         VALUES (?1,?2,-7,?3,0,?4,?5,?6,?7,?8,?9)
         ON CONFLICT(cred_id) DO UPDATE SET public_key_sec1=excluded.public_key_sec1,
           rp_id=excluded.rp_id, sign_count=0, name=excluded.name, created_at=excluded.created_at,
           attestation_fmt=excluded.attestation_fmt, attestation_type=excluded.attestation_type,
           aaguid=excluded.aaguid, attestation_trusted=excluded.attestation_trusted",
        params![cred, sec1, rp_id, name, created, fmt, att_type, aaguid, trusted as i64],
    )?;
    Ok(())
}

/// 完整注册：校验 attestationObject（none / packed / fido-u2f）并保存凭据与 attestation 元信息。
/// `roots` 为可选受信任根证书 DER 列表；命中则 `trusted=true`。
#[allow(clippy::too_many_arguments)]
pub fn register_with_attestation(
    conn: &Connection,
    cred_id: &str,
    attestation_object: &[u8],
    client_data: &[u8],
    challenge: &str,
    rp_id: &str,
    name: &str,
    expected_origin: Option<&str>,
    roots: &[Vec<u8>],
) -> Result<Value> {
    let cred = cred_id.trim();
    if cred.is_empty() || cred.len() > 512 {
        return Err(CoreError::Invalid("cred_id 非法".into()));
    }
    if rp_id.trim().is_empty() {
        return Err(CoreError::Invalid("rp_id 必填".into()));
    }
    // 注册挑战必须有效且一次性
    if !consume_challenge(conn, challenge)? {
        return Err(CoreError::Invalid("challenge-invalid-or-expired".into()));
    }
    parse_client_data(client_data, "webauthn.create", challenge, rp_id, expected_origin)?;
    let client_hash = Sha256::digest(client_data);

    let att_val: Cbor = ciborium::de::from_reader(attestation_object)
        .map_err(|e| CoreError::Invalid(format!("attestationObject CBOR 非法: {e}")))?;
    let Cbor::Map(top) = att_val else {
        return Err(CoreError::Invalid("attestationObject 必须为 map".into()));
    };
    let fmt = cbor_get(&top, "fmt").and_then(as_text).ok_or_else(|| CoreError::Invalid("attestation 缺少 fmt".into()))?;
    let auth_data = cbor_get(&top, "authData")
        .and_then(as_bytes)
        .ok_or_else(|| CoreError::Invalid("attestation 缺少 authData".into()))?;
    let att_stmt_val = cbor_get(&top, "attStmt").ok_or_else(|| CoreError::Invalid("attestation 缺少 attStmt".into()))?;
    let Cbor::Map(att_stmt) = att_stmt_val else {
        return Err(CoreError::Invalid("attStmt 必须为 map".into()));
    };

    let ad = parse_auth_data(&auth_data)?;
    let rp_hash = Sha256::digest(rp_id.trim().as_bytes());
    if ad.origin_rp_hash != &rp_hash[..] {
        return Err(CoreError::Invalid("rpIdHash-mismatch".into()));
    }
    if ad.flags & 0x01 == 0 {
        return Err(CoreError::Invalid("user-not-present".into()));
    }
    if ad.flags & 0x40 == 0 {
        return Err(CoreError::Invalid("attestedCredentialData 缺失".into()));
    }
    if ad.flags & 0x04 == 0 {
        return Err(CoreError::Invalid("注册要求 UV（用户验证）标志".into()));
    }
    let ad_cred = ad.cred_id.clone().ok_or_else(|| CoreError::Invalid("authData 缺少 credId".into()))?;
    if ad_cred != cred.as_bytes() {
        return Err(CoreError::Invalid("cred_id 与 authData 不一致".into()));
    }
    let cose = ad.cose.clone().ok_or_else(|| CoreError::Invalid("authData 缺少凭据公钥".into()))?;
    let sec1 = parse_cose_es256(&cose)?;
    let mut signed = Vec::with_capacity(auth_data.len() + 32);
    signed.extend_from_slice(&auth_data);
    signed.extend_from_slice(&client_hash);

    let att_type: String;
    let mut trusted = false;
    let mut chain: Option<ChainInfo> = None;
    let verified;

    match fmt.as_str() {
        "none" => {
            if !att_stmt.is_empty() {
                return Err(CoreError::Invalid("fmt=none 时 attStmt 必须为空".into()));
            }
            verified = true;
            att_type = "none".to_string();
        }
        "packed" => {
            let sig = cbor_get(&att_stmt, "sig")
                .and_then(as_bytes)
                .ok_or_else(|| CoreError::Invalid("packed 缺少 sig".into()))?;
            let alg = cbor_get(&att_stmt, "alg")
                .and_then(as_i64)
                .ok_or_else(|| CoreError::Invalid("packed 缺少 alg".into()))?;
            if let Some(x5c) = cbor_get(&att_stmt, "x5c").and_then(as_bytes_array) {
                // Basic attestation：用叶子证书公钥验签 + 校验证书链
                let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
                    .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
                verify_with_cert(&leaf, alg, &signed, &sig)?;
                let ci = check_chain(&x5c, roots)?;
                if let Some(ag) = ad.aaguid.as_ref() {
                    check_aaguid_extension(&x5c[0], ag)?;
                }
                trusted = ci.trusted;
                att_type = "basic".to_string();
                chain = Some(ci);
                verified = true;
            } else {
                // Self attestation：用凭据私钥签名，alg 必须与凭据公钥一致
                if alg != -7 {
                    return Err(CoreError::Invalid("self attestation 仅支持 ES256".into()));
                }
                verify_ecdsa_sec1(&sec1, &signed, &sig)
                    .map_err(|e| CoreError::Crypto(format!("self attestation 验签失败: {e}")))?;
                att_type = "self".to_string();
                verified = true;
            }
        }
        "fido-u2f" => {
            let sig = cbor_get(&att_stmt, "sig")
                .and_then(as_bytes)
                .ok_or_else(|| CoreError::Invalid("fido-u2f 缺少 sig".into()))?;
            let x5c = cbor_get(&att_stmt, "x5c")
                .and_then(as_bytes_array)
                .ok_or_else(|| CoreError::Invalid("fido-u2f 缺少 x5c".into()))?;
            let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
                .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
            // U2F 签名数据：0x00 || rpIdHash || clientDataHash || credId || uncompressed pubkey
            let mut u2f = Vec::with_capacity(1 + 32 + 32 + ad_cred.len() + 65);
            u2f.push(0x00);
            u2f.extend_from_slice(&ad.origin_rp_hash);
            u2f.extend_from_slice(&client_hash);
            u2f.extend_from_slice(&ad_cred);
            u2f.extend_from_slice(&sec1);
            verify_with_cert(&leaf, -7, &u2f, &sig)?;
            let ci = check_chain(&x5c, roots)?;
            trusted = ci.trusted;
            att_type = "basic".to_string();
            chain = Some(ci);
            verified = true;
        }
        other => {
            return Err(CoreError::Invalid(format!(
                "unsupported-attestation-format: {other}（已支持 none/packed/fido-u2f）"
            )));
        }
    }
    if !verified {
        return Err(CoreError::Invalid("attestation 未通过验证".into()));
    }

    let aaguid_hex = ad.aaguid.map(hex::encode).unwrap_or_default();
    store_passkey(conn, cred, &sec1, rp_id.trim(), name.trim(), &fmt, &att_type, &aaguid_hex, trusted)?;
    let mut out = json!({
        "ok": true,
        "credId": cred,
        "rpId": rp_id.trim(),
        "alg": -7,
        "name": name.trim(),
        "createdAt": now_iso(),
        "attestation": {
            "format": fmt,
            "type": att_type,
            "verified": verified,
            "trusted": trusted,
            "aaguid": aaguid_hex,
            "userVerified": ad.flags & 0x04 != 0,
            "signCount": ad.sign_count,
        }
    });
    if let Some(ci) = chain {
        out["attestation"]["chainLen"] = json!(ci.chain_len);
        out["attestation"]["leafSubject"] = json!(ci.leaf_subject);
        out["attestation"]["leafIssuer"] = json!(ci.leaf_issuer);
    }
    if !trusted {
        out["attestation"]["trustNote"] = json!("未命中配置的信任根（AGI_CORE_WEBAUTHN_ROOTS）；密码学校验已通过");
    }
    Ok(out)
}

/// 读取 PEM（一个或多个 CERTIFICATE 块）或单个 DER 证书文件为 DER 列表。
pub fn load_trust_roots_pem(pem_text: &str) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    let mut in_block = false;
    let mut b64 = String::new();
    for line in pem_text.lines() {
        let l = line.trim();
        if l.starts_with("-----BEGIN CERTIFICATE-----") {
            in_block = true;
            b64.clear();
        } else if l.starts_with("-----END CERTIFICATE-----") {
            in_block = false;
            if let Ok(der) = base64::engine::general_purpose::STANDARD.decode(b64.as_bytes()) {
                out.push(der);
            }
            b64.clear();
        } else if in_block {
            b64.push_str(l);
        }
    }
    out
}

/// 从环境变量 `AGI_CORE_WEBAUTHN_ROOTS` 指向的 PEM 文件加载信任根。
pub fn trust_roots_from_env() -> Vec<Vec<u8>> {
    if let Ok(path) = std::env::var("AGI_CORE_WEBAUTHN_ROOTS") {
        if let Ok(raw) = std::fs::read_to_string(path.trim()) {
            return load_trust_roots_pem(&raw);
        }
    }
    Vec::new()
}

pub fn list(conn: &Connection) -> Result<Vec<PasskeyInfo>> {
    let mut stmt = conn.prepare(
        "SELECT cred_id, rp_id, alg, sign_count, name, created_at, attestation_fmt,
                attestation_type, aaguid, attestation_trusted FROM passkeys ORDER BY created_at DESC",
    )?;
    let rows = stmt.query_map([], |r| {
        Ok(PasskeyInfo {
            cred_id: r.get(0)?,
            rp_id: r.get(1)?,
            alg: r.get(2)?,
            sign_count: r.get::<_, i64>(3)? as u32,
            name: r.get(4)?,
            created_at: r.get(5)?,
            attestation_fmt: r.get(6)?,
            attestation_type: r.get(7)?,
            aaguid: r.get(8)?,
            attestation_trusted: r.get::<_, i64>(9)? != 0,
        })
    })?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    Ok(out)
}

pub fn new_challenge(conn: &Connection) -> Result<Value> {
    let ch = b64url_encode(&random_bytes(32));
    let now = now_ms();
    let expires = now + 5 * 60 * 1000;
    conn.execute("DELETE FROM passkey_challenges WHERE expires_ms < ?1 OR used = 1", [now])?;
    conn.execute(
        "INSERT INTO passkey_challenges(challenge, expires_ms, used) VALUES (?1, ?2, 0)",
        params![ch, expires],
    )?;
    Ok(json!({
        "ok": true, "challenge": ch, "expiresAt": expires,
        "hint": "浏览器 navigator.credentials.get({publicKey:{challenge: base64url→bytes}})"
    }))
}

pub fn consume_challenge(conn: &Connection, challenge: &str) -> Result<bool> {
    let now = now_ms();
    let expires: Option<i64> = conn
        .query_row(
            "SELECT expires_ms FROM passkey_challenges WHERE challenge = ?1 AND used = 0",
            [challenge],
            |r| r.get(0),
        )
        .optional()?;
    let Some(exp) = expires else { return Ok(false) };
    if exp < now {
        return Ok(false);
    }
    let n = conn.execute(
        "UPDATE passkey_challenges SET used = 1 WHERE challenge = ?1 AND used = 0",
        [challenge],
    )?;
    Ok(n == 1)
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PasskeyVerifyResult {
    pub ok: bool,
    pub cred_id: String,
    pub sign_count: u32,
    pub user_verified: bool,
    pub origin: String,
    pub rp_id: String,
    pub alg: String,
}

/// 验证 WebAuthn assertion。`expected_origin` 为空时退化为校验 origin 域名属于 rp_id。
pub fn verify_assertion(
    conn: &Connection,
    input: &AssertionInput,
    expected_origin: Option<&str>,
) -> Result<PasskeyVerifyResult> {
    let row: Option<(Vec<u8>, String, i64, u32)> = conn
        .query_row(
            "SELECT public_key_sec1, rp_id, alg, sign_count FROM passkeys WHERE cred_id = ?1",
            [&input.id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get::<_, i64>(3)? as u32)),
        )
        .optional()?;
    let Some((pub_sec1, rp_id, alg, stored_count)) = row else {
        return Err(CoreError::NotFound("unknown-passkey".into()));
    };
    if alg != -7 {
        return Err(CoreError::Invalid("unsupported-passkey-alg".into()));
    }
    let client_bytes = b64url_decode(&input.client_data)?;
    let auth_data = b64url_decode(&input.auth_data)?;
    let sig = b64url_decode(&input.sig)?;
    let client = parse_client_data(&client_bytes, "webauthn.get", &input.challenge, &rp_id, expected_origin)?;
    let origin = client.get("origin").and_then(|v| v.as_str()).unwrap_or("").to_string();
    if auth_data.len() < 37 {
        return Err(CoreError::Invalid("auth-data-too-short".into()));
    }
    let rp_hash = sha256_hex(&rp_id);
    if hex::encode(&auth_data[0..32]) != rp_hash {
        return Err(CoreError::Invalid("rp-id-hash-mismatch".into()));
    }
    let flags = auth_data[32];
    if flags & 0x01 == 0 {
        return Err(CoreError::Invalid("user-not-present".into()));
    }
    let user_verified = flags & 0x04 != 0;
    let new_count = u32::from_be_bytes([auth_data[33], auth_data[34], auth_data[35], auth_data[36]]);
    if new_count != 0 && stored_count != 0 && new_count <= stored_count {
        return Err(CoreError::Invalid("sign-count-regressed（疑似克隆凭据）".into()));
    }
    // 签名的数据 = authenticatorData || SHA-256(clientDataJSON)
    let client_hash = Sha256::digest(&client_bytes);
    let mut signed = Vec::with_capacity(auth_data.len() + 32);
    signed.extend_from_slice(&auth_data);
    signed.extend_from_slice(&client_hash);
    verify_ecdsa_sec1(&pub_sec1, &signed, &sig).map_err(|_| CoreError::Crypto("signature-invalid".into()))?;
    if new_count > stored_count {
        conn.execute(
            "UPDATE passkeys SET sign_count = ?1 WHERE cred_id = ?2",
            params![new_count as i64, input.id],
        )?;
    }
    Ok(PasskeyVerifyResult {
        ok: true,
        cred_id: input.id.clone(),
        sign_count: new_count.max(stored_count),
        user_verified,
        origin,
        rp_id,
        alg: "ES256".into(),
    })
}

/// 构造 CBOR attestationObject（测试/selftest 用）。
fn build_attestation_object(fmt: &str, auth_data: &[u8], att_stmt: Vec<(Cbor, Cbor)>) -> Vec<u8> {
    let top = Cbor::Map(vec![
        (Cbor::Text("fmt".into()), Cbor::Text(fmt.into())),
        (Cbor::Text("attStmt".into()), Cbor::Map(att_stmt)),
        (Cbor::Text("authData".into()), Cbor::Bytes(auth_data.to_vec())),
    ]);
    let mut out = Vec::new();
    ciborium::ser::into_writer(&top, &mut out).expect("cbor encode");
    out
}

fn build_auth_data_register(rp_id: &str, cred_id: &[u8], cose: &[u8], sign_count: u32) -> Vec<u8> {
    let mut auth_data = Vec::new();
    auth_data.extend_from_slice(&Sha256::digest(rp_id.as_bytes()));
    auth_data.push(0x45); // UP + UV + AT
    auth_data.extend_from_slice(&sign_count.to_be_bytes());
    auth_data.extend_from_slice(&[0xABu8; 16]); // AAGUID（测试用固定值）
    auth_data.extend_from_slice(&(cred_id.len() as u16).to_be_bytes());
    auth_data.extend_from_slice(cred_id);
    auth_data.extend_from_slice(cose);
    auth_data
}

/// 用可丢弃的临时库跑一遍 Passkey 注册（真实 X.509 链 packed attestation）+ 断言全流程自测。
pub fn selftest() -> Result<Value> {
    use rcgen::{
        BasicConstraints, CertificateParams, DistinguishedName, DnType, IsCa, Issuer, KeyPair, SigningKey as _,
        PKCS_ECDSA_P256_SHA256,
    };
    let dir = std::env::temp_dir().join(format!(
        "agi-passkey-selftest-{}",
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    let _ = std::fs::remove_dir_all(&dir);
    let core = Core::open(&dir.join("core.db"))?;
    let conn = &core.conn;

    // 1) 生成 attestation 测试链（P-256 CA → P-256 leaf）
    let ca_key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("ca keygen: {e}")))?;
    let mut ca_params = CertificateParams::new(Vec::<String>::new())
        .map_err(|e| CoreError::Invalid(format!("ca params: {e}")))?;
    ca_params.is_ca = IsCa::Ca(BasicConstraints::Unconstrained);
    let mut ca_dn = DistinguishedName::new();
    ca_dn.push(DnType::OrganizationName, "AGI Engine Test Root");
    ca_dn.push(DnType::CommonName, "AGI Engine Test Attestation CA");
    ca_params.distinguished_name = ca_dn;
    let ca_cert = ca_params
        .self_signed(&ca_key)
        .map_err(|e| CoreError::Crypto(format!("ca cert: {e}")))?;

    let leaf_key = KeyPair::generate_for(&PKCS_ECDSA_P256_SHA256)
        .map_err(|e| CoreError::Crypto(format!("leaf keygen: {e}")))?;
    let mut leaf_params = CertificateParams::new(Vec::<String>::new())
        .map_err(|e| CoreError::Invalid(format!("leaf params: {e}")))?;
    leaf_params.is_ca = IsCa::ExplicitNoCa;
    let mut leaf_dn = DistinguishedName::new();
    leaf_dn.push(DnType::OrganizationName, "AGI Engine Test Authenticator");
    leaf_dn.push(DnType::OrganizationalUnitName, "Authenticator Attestation");
    leaf_dn.push(DnType::CommonName, "AGI Engine Test Attestation");
    leaf_params.distinguished_name = leaf_dn;
    let issuer = Issuer::from_params(&ca_params, &ca_key);
    let leaf_cert = leaf_params
        .signed_by(&leaf_key, &issuer)
        .map_err(|e| CoreError::Crypto(format!("leaf cert: {e}")))?;
    let x5c = vec![leaf_cert.der().to_vec(), ca_cert.der().to_vec()];

    // 2) 生成凭据密钥
    let signing = p256::ecdsa::SigningKey::from_slice(&random_bytes(32))
        .map_err(|e| CoreError::Invalid(format!("keygen: {e}")))?;
    let vk = signing.verifying_key();
    let point = vk.to_encoded_point(false);
    let x = point.x().ok_or_else(|| CoreError::Invalid("no x".into()))?;
    let y = point.y().ok_or_else(|| CoreError::Invalid("no y".into()))?;
    let cose = encode_cose_es256(&x[..], &y[..]);
    let rp_id = "example.com";
    let origin = "https://example.com";
    let cred_id = "cred-selftest";

    // 3) 构造 packed 注册 attestation
    let auth_data = build_auth_data_register(rp_id, cred_id.as_bytes(), &cose, 0);
    let ch = new_challenge(conn)?;
    let challenge = ch["challenge"].as_str().unwrap().to_string();
    let client_bytes = serde_json::to_vec(&json!({
        "type": "webauthn.create", "challenge": challenge, "origin": origin, "crossOrigin": false
    }))?;
    let mut signed = auth_data.clone();
    signed.extend_from_slice(&Sha256::digest(&client_bytes));
    let att_sig = leaf_key
        .sign(&signed)
        .map_err(|e| CoreError::Crypto(format!("attestation sign: {e}")))?;
    let att_obj = build_attestation_object(
        "packed",
        &auth_data,
        vec![
            (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
            (Cbor::Text("sig".into()), Cbor::Bytes(att_sig.clone())),
            (
                Cbor::Text("x5c".into()),
                Cbor::Array(x5c.iter().map(|d| Cbor::Bytes(d.clone())).collect()),
            ),
        ],
    );
    let reg = register_with_attestation(
        conn,
        cred_id,
        &att_obj,
        &client_bytes,
        &challenge,
        rp_id,
        "测试认证器",
        Some(origin),
        &x5c[1..2], // 信任根 = 测试 CA
    )?;
    let att_verified = reg["attestation"]["verified"] == true;
    let att_trusted = reg["attestation"]["trusted"] == true;

    // 3b) 另一凭据用空信任根注册（新挑战）→ verified 但 trusted=false
    let auth_data2 = build_auth_data_register(rp_id, b"cred-selftest-untrusted", &cose, 0);
    let ch2 = new_challenge(conn)?;
    let challenge2 = ch2["challenge"].as_str().unwrap().to_string();
    let client2 = serde_json::to_vec(&json!({
        "type": "webauthn.create", "challenge": challenge2, "origin": origin, "crossOrigin": false
    }))?;
    let mut signed2 = auth_data2.clone();
    signed2.extend_from_slice(&Sha256::digest(&client2));
    let sig2 = leaf_key.sign(&signed2).map_err(|e| CoreError::Crypto(format!("att sign2: {e}")))?;
    let att_obj2 = build_attestation_object(
        "packed",
        &auth_data2,
        vec![
            (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
            (Cbor::Text("sig".into()), Cbor::Bytes(sig2)),
            (Cbor::Text("x5c".into()), Cbor::Array(x5c.iter().map(|d| Cbor::Bytes(d.clone())).collect())),
        ],
    );
    let reg_unt = register_with_attestation(
        conn, "cred-selftest-untrusted", &att_obj2, &client2, &challenge2, rp_id, "未配置信任根",
        Some(origin), &[],
    )?;
    let untrusted_ok = reg_unt["attestation"]["verified"] == true && reg_unt["attestation"]["trusted"] == false;

    // 3c) 篡改 attestation 签名必须被拒
    let ch3 = new_challenge(conn)?;
    let challenge3 = ch3["challenge"].as_str().unwrap().to_string();
    let client3 = serde_json::to_vec(&json!({
        "type": "webauthn.create", "challenge": challenge3, "origin": origin, "crossOrigin": false
    }))?;
    let mut bad_sig = att_sig.clone();
    let last = bad_sig.len() - 1;
    bad_sig[last] ^= 0x01;
    let bad_obj = build_attestation_object(
        "packed",
        &auth_data,
        vec![
            (Cbor::Text("alg".into()), Cbor::Integer((-7).into())),
            (Cbor::Text("sig".into()), Cbor::Bytes(bad_sig)),
            (Cbor::Text("x5c".into()), Cbor::Array(x5c.iter().map(|d| Cbor::Bytes(d.clone())).collect())),
        ],
    );
    let tamper_rejected = register_with_attestation(
        conn, cred_id, &bad_obj, &client3, &challenge3, rp_id, "篡改", Some(origin), &x5c[1..2],
    )
    .is_err();

    // 4) 断言验证（使用刚注册的凭据）
    let ch4 = new_challenge(conn)?;
    let challenge4 = ch4["challenge"].as_str().unwrap().to_string();
    if !consume_challenge(conn, &challenge4)? {
        return Err(CoreError::Invalid("challenge consume failed".into()));
    }
    let client_assert = json!({"type": "webauthn.get", "challenge": challenge4, "origin": origin, "crossOrigin": false});
    let client_assert_bytes = serde_json::to_vec(&client_assert)?;
    let mut auth_assert = Vec::new();
    auth_assert.extend_from_slice(&Sha256::digest(rp_id.as_bytes()));
    auth_assert.push(0x05); // UP + UV
    auth_assert.extend_from_slice(&1u32.to_be_bytes());
    let mut signed_assert = auth_assert.clone();
    signed_assert.extend_from_slice(&Sha256::digest(&client_assert_bytes));
    use p256::ecdsa::signature::Signer;
    let sig: p256::ecdsa::Signature = signing.sign(&signed_assert);
    let input = AssertionInput {
        id: cred_id.into(),
        challenge: challenge4.clone(),
        client_data: b64url_encode(&client_assert_bytes),
        auth_data: b64url_encode(&auth_assert),
        sig: b64url_encode(&sig.to_der().as_bytes()),
        origin: Some(origin.into()),
    };
    let ok = verify_assertion(conn, &input, Some(origin))?;
    let mut bad = input.clone();
    bad.challenge = b64url_encode(&random_bytes(32));
    let assertion_tamper_rejected = verify_assertion(conn, &bad, Some(origin)).is_err();

    let all_ok = ok.ok
        && assertion_tamper_rejected
        && att_verified
        && att_trusted
        && untrusted_ok
        && tamper_rejected;
    let _ = std::fs::remove_dir_all(&dir);
    Ok(json!({
        "ok": all_ok,
        "alg": ok.alg,
        "rpId": ok.rp_id,
        "signCount": ok.sign_count,
        "userVerified": ok.user_verified,
        "tamperRejected": assertion_tamper_rejected,
        "attestation": {
            "format": reg["attestation"]["format"],
            "type": reg["attestation"]["type"],
            "verified": att_verified,
            "trusted": att_trusted,
            "chainLen": reg["attestation"]["chainLen"],
            "aaguid": reg["attestation"]["aaguid"],
            "untrustedRootVerified": untrusted_ok,
            "tamperedAttestationRejected": tamper_rejected,
        },
        "note": "软件 P-256 认证器 + 真实 X.509 测试链 packed attestation 端到端自测（含链校验/信任根/篡改拒绝/断言计数）；非硬件安全密钥"
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn selftest_full_flow_with_attestation() {
        let r = selftest().unwrap();
        assert_eq!(r["ok"], true, "{}", r);
        assert_eq!(r["attestation"]["format"], "packed");
        assert_eq!(r["attestation"]["verified"], true);
        assert_eq!(r["attestation"]["trusted"], true);
        assert_eq!(r["attestation"]["untrustedRootVerified"], true);
        assert_eq!(r["attestation"]["tamperedAttestationRejected"], true);
        assert_eq!(r["tamperRejected"], true);
    }

    #[test]
    fn none_attestation_accepted_and_unknown_format_rejected() {
        tmp(|conn| {
            let signing = p256::ecdsa::SigningKey::from_slice(&random_bytes(32)).unwrap();
            let point = signing.verifying_key().to_encoded_point(false);
            let cose = encode_cose_es256(point.x().unwrap(), point.y().unwrap());
            let rp_id = "example.org";
            let origin = "https://example.org";
            let auth_data = build_auth_data_register(rp_id, b"cred-none", &cose, 0);
            let ch = new_challenge(conn).unwrap();
            let challenge = ch["challenge"].as_str().unwrap().to_string();
            let client = serde_json::to_vec(&json!({"type":"webauthn.create","challenge":challenge,"origin":origin})).unwrap();
            let att = build_attestation_object("none", &auth_data, vec![]);
            let r = register_with_attestation(conn, "cred-none", &att, &client, &challenge, rp_id, "", Some(origin), &[]).unwrap();
            assert_eq!(r["attestation"]["verified"], true);
            assert_eq!(r["attestation"]["trusted"], false);

            // 未知格式明确拒绝
            let ch = new_challenge(conn).unwrap();
            let challenge = ch["challenge"].as_str().unwrap().to_string();
            let client = serde_json::to_vec(&json!({"type":"webauthn.create","challenge":challenge,"origin":origin})).unwrap();
            let att = build_attestation_object("tpm", &auth_data, vec![]);
            let e = register_with_attestation(conn, "cred-none", &att, &client, &challenge, rp_id, "", Some(origin), &[]);
            assert!(e.is_err());
        });
    }

    fn tmp(f: impl FnOnce(&Connection)) {
        let dir = std::env::temp_dir().join(format!(
            "agi-passkey-test-{}",
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        let core = Core::open(&dir.join("core.db")).unwrap();
        f(&core.conn);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn origin_and_rp_checks() {
        assert!(check_origin("https://example.com", "example.com", None));
        assert!(check_origin("https://app.example.com", "example.com", None));
        assert!(!check_origin("https://evil.com", "example.com", None));
        assert!(check_origin("https://example.com", "example.com", Some("https://example.com")));
        assert!(!check_origin("https://example.com", "example.com", Some("http://example.com")));
    }
}

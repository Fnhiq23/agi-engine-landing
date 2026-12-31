//! WebAuthn attestation 校验（v5.17）：
//! - 格式：`none` / `packed`（basic/self）/ `fido-u2f` / `tpm`（TPM 2.0 certInfo+pubArea）/ `android-key`（KeyDescription）/ `apple`（匿名 nonce 扩展）
//! - 吊销：解析证书 AIA/CDP，优先 OCSP（RFC 6960），回退 CRL（RFC 5280），校验证书签名与有效期
//! - FIDO MDS：校验签名 JWT（x5c 链到配置的 MDS 根）、nextUpdate、AAGUID/密钥标识匹配、状态报告与元数据信任根
//!
//! 所有网络校验可通过策略关闭或设为 soft/strict；任一路径发现 revoked 都直接拒绝。

use crate::error::{CoreError, Result};
use base64::engine::general_purpose::{STANDARD as B64, URL_SAFE_NO_PAD as B64URL};
use base64::Engine;
use ciborium::value::Value as Cbor;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha1::Sha1;
use sha2::{Digest, Sha256, Sha384, Sha512};
use std::path::PathBuf;
use std::time::Duration;
use x509_parser::certificate::X509Certificate;
use x509_parser::extensions::{GeneralName, ParsedExtension};
use x509_parser::prelude::*;

const MAX_HTTP_BODY: u64 = 2 * 1024 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChainInfo {
    pub chain_len: usize,
    pub leaf_subject: String,
    pub leaf_issuer: String,
    pub trusted: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RevocationMode {
    Off,
    Soft,
    Strict,
}

impl RevocationMode {
    pub fn as_str(&self) -> &'static str {
        match self {
            RevocationMode::Off => "off",
            RevocationMode::Soft => "soft",
            RevocationMode::Strict => "strict",
        }
    }
    fn from_str(s: &str) -> Self {
        match s.trim().to_ascii_lowercase().as_str() {
            "off" | "0" | "false" | "disabled" => RevocationMode::Off,
            "strict" | "require" | "required" => RevocationMode::Strict,
            _ => RevocationMode::Soft,
        }
    }
}

#[derive(Debug, Clone)]
pub struct MdsConfig {
    pub blob_path: Option<PathBuf>,
    pub url: Option<String>,
    pub roots: Vec<Vec<u8>>,
    pub timeout: Duration,
}

#[derive(Debug, Clone)]
pub struct AttestationPolicy {
    pub roots: Vec<Vec<u8>>,
    pub revocation: RevocationMode,
    pub timeout: Duration,
    pub allow_private_http: bool,
    pub mds: Option<MdsConfig>,
}

impl AttestationPolicy {
    /// 仅用于测试/离线校验：不做吊销联网，不启用 MDS。
    pub fn offline(roots: Vec<Vec<u8>>) -> Self {
        AttestationPolicy {
            roots,
            revocation: RevocationMode::Off,
            timeout: Duration::from_millis(4000),
            allow_private_http: false,
            mds: None,
        }
    }

    /// 从环境变量构建：
    /// - `AGI_CORE_WEBAUTHN_ROOTS`：attestation 信任根 PEM
    /// - `AGI_CORE_REVOCATION`：`off|soft|strict`（默认 soft）
    /// - `AGI_CORE_HTTP_TIMEOUT_MS`：吊销/MDS 拉取超时（默认 4000）
    /// - `AGI_CORE_HTTP_ALLOW_PRIVATE`：允许访问 localhost/私网（默认 0，防 SSRF；测试/内网可设 1）
    /// - `AGI_CORE_MDS_BLOB`：FIDO MDS BLOB（JWT）文件；或 `AGI_CORE_MDS_URL` 拉取
    /// - `AGI_CORE_MDS_ROOT`：MDS BLOB 签名证书信任根 PEM
    pub fn from_env() -> Self {
        let roots = crate::passkey::trust_roots_from_env();
        let revocation = RevocationMode::from_str(&std::env::var("AGI_CORE_REVOCATION").unwrap_or_default());
        let timeout_ms: u64 = std::env::var("AGI_CORE_HTTP_TIMEOUT_MS")
            .ok()
            .and_then(|s| s.parse().ok())
            .unwrap_or(4000);
        let allow_private_http = matches!(
            std::env::var("AGI_CORE_HTTP_ALLOW_PRIVATE").unwrap_or_default().trim(),
            "1" | "true" | "yes"
        );
        let mds_blob = std::env::var("AGI_CORE_MDS_BLOB").ok().filter(|s| !s.trim().is_empty()).map(PathBuf::from);
        let mds_url = std::env::var("AGI_CORE_MDS_URL").ok().filter(|s| !s.trim().is_empty());
        let mds_roots_raw = std::env::var("AGI_CORE_MDS_ROOT").ok().unwrap_or_default();
        let mds_roots = if !mds_roots_raw.trim().is_empty() {
            std::fs::read_to_string(mds_roots_raw.trim())
                .map(|p| load_pem_certs(&p))
                .unwrap_or_default()
        } else {
            Vec::new()
        };
        let mds = if mds_blob.is_some() || mds_url.is_some() {
            Some(MdsConfig {
                blob_path: mds_blob,
                url: mds_url,
                roots: mds_roots,
                timeout: Duration::from_millis(timeout_ms),
            })
        } else {
            None
        };
        AttestationPolicy {
            roots,
            revocation,
            timeout: Duration::from_millis(timeout_ms),
            allow_private_http,
            mds,
        }
    }

    pub fn summary(&self) -> Value {
        json!({
            "revocationMode": self.revocation.as_str(),
            "roots": self.roots.len(),
            "mdsConfigured": self.mds.is_some(),
            "mdsRoots": self.mds.as_ref().map(|m| m.roots.len()).unwrap_or(0),
            "allowPrivateHttp": self.allow_private_http,
        })
    }
}

#[allow(non_snake_case)]
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RevocationReport {
    pub mode: String,
    pub checked: bool,
    pub status: String,
    #[serde(skip_serializing_if = "Vec::is_empty", default)]
    pub methods: Vec<String>,
    #[serde(skip_serializing_if = "Vec::is_empty", default)]
    pub errors: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub note: Option<String>,
}

#[allow(non_snake_case)]
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MdsReport {
    pub verified: bool,
    pub matched: bool,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub entryId: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub description: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub status: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub statusDate: Option<String>,
    pub metadataRoots: usize,
    pub trustedByMetadata: bool,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub blobNo: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none", default)]
    pub nextUpdate: Option<String>,
    #[serde(skip_serializing_if = "Vec::is_empty", default)]
    pub statusReports: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct AttestationInput<'a> {
    pub fmt: &'a str,
    pub att_stmt: &'a [(Cbor, Cbor)],
    pub auth_data: &'a [u8],
    pub signed: &'a [u8],
    pub client_hash: &'a [u8],
    pub cred_id: &'a [u8],
    pub sec1: &'a [u8],
    pub rp_hash: &'a [u8],
    pub aaguid: Option<&'a [u8; 16]>,
}

#[derive(Debug, Clone)]
pub struct AttestationOutcome {
    pub format: String,
    pub att_type: String,
    pub verified: bool,
    pub trusted: bool,
    pub trusted_by_roots: bool,
    pub trusted_by_mds: bool,
    pub chain: Option<ChainInfo>,
    pub revocation: Option<RevocationReport>,
    pub mds: Option<MdsReport>,
    pub notes: Vec<String>,
}

pub const SUPPORTED_FORMATS: &[&str] = &["none", "packed", "fido-u2f", "tpm", "android-key", "apple"];

// ---------------------------------------------------------------------------
// 证书与签名基础校验
// ---------------------------------------------------------------------------

pub fn check_chain(x5c: &[Vec<u8>], roots: &[Vec<u8>]) -> Result<ChainInfo> {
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
pub fn check_aaguid_extension(leaf_der: &[u8], aaguid: &[u8; 16]) -> Result<()> {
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

/// 用 X.509 证书公钥验证签名（ES256 / RS256）。
pub fn verify_with_cert(cert: &X509Certificate<'_>, alg: i64, msg: &[u8], sig: &[u8]) -> Result<()> {
    verify_with_spki(cert.public_key(), alg, msg, sig)
}

pub fn verify_with_spki(spki: &SubjectPublicKeyInfo<'_>, alg: i64, msg: &[u8], sig: &[u8]) -> Result<()> {
    use p256::ecdsa::signature::Verifier;
    use p256::pkcs8::DecodePublicKey;
    match alg {
        -7 => {
            let pk = p256::PublicKey::from_public_key_der(spki.raw)
                .map_err(|_| CoreError::Invalid("attestation 证书公钥不是 P-256".into()))?;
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

pub fn verify_ecdsa_sec1(sec1: &[u8], msg: &[u8], sig: &[u8]) -> Result<()> {
    use p256::ecdsa::signature::Verifier;
    let vk = p256::ecdsa::VerifyingKey::from_sec1_bytes(sec1)
        .map_err(|_| CoreError::Invalid("凭据公钥非法".into()))?;
    let s = p256::ecdsa::Signature::from_der(sig)
        .or_else(|_| p256::ecdsa::Signature::from_slice(sig))
        .map_err(|_| CoreError::Invalid("ES256 签名编码非法".into()))?;
    vk.verify(msg, &s).map_err(|_| CoreError::Crypto("ES256 签名无效".into()))
}

pub fn load_pem_certs(pem_text: &str) -> Vec<Vec<u8>> {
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
            if let Ok(der) = B64.decode(b64.as_bytes()) {
                out.push(der);
            }
            b64.clear();
        } else if in_block {
            b64.push_str(l);
        }
    }
    out
}

fn cbor_get<'a>(entries: &'a [(Cbor, Cbor)], key: &str) -> Option<&'a Cbor> {
    entries.iter().find(|(k, _)| matches!(k, Cbor::Text(s) if s == key)).map(|(_, v)| v)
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

fn leaf_matches_credential(leaf: &X509Certificate<'_>, sec1: &[u8]) -> Result<()> {
    if leaf.public_key().subject_public_key.data.as_ref() != sec1 {
        return Err(CoreError::Invalid("attestation 证书公钥与凭据公钥不一致".into()));
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// 各 attestation 格式校验
// ---------------------------------------------------------------------------

fn check_tpm_cert(leaf: &X509Certificate<'_>) -> Result<()> {
    if leaf.version() != X509Version::V3 {
        return Err(CoreError::Invalid("TPM attestation 证书必须为 X.509 v3".into()));
    }
    if leaf.subject().iter().next().is_some() {
        return Err(CoreError::Invalid("TPM attestation 证书 subject 必须为空".into()));
    }
    let mut has_aik_eku = false;
    if let Ok(Some(eku)) = leaf.extended_key_usage() {
        for oid in eku.value.other.iter() {
            if oid.to_id_string() == "2.23.133.8.3" {
                has_aik_eku = true;
            }
        }
    }
    if !has_aik_eku {
        return Err(CoreError::Invalid("TPM attestation 证书缺少 EKU tcg-kp-AIKCertificate (2.23.133.8.3)".into()));
    }
    let san = leaf.subject_alternative_name().ok().flatten();
    let Some(san) = san else {
        return Err(CoreError::Invalid("TPM attestation 证书缺少 SAN（TPM 厂商/型号/版本）".into()));
    };
    let mut found = [false; 3];
    for gn in san.value.general_names.iter() {
        if let GeneralName::DirectoryName(name) = gn {
            for attr in name.iter_attributes() {
                match attr.attr_type().to_id_string().as_str() {
                    "2.23.133.2.1" => found[0] = true,
                    "2.23.133.2.2" => found[1] = true,
                    "2.23.133.2.3" => found[2] = true,
                    _ => {}
                }
            }
        }
    }
    if found != [true, true, true] {
        return Err(CoreError::Invalid(
            "TPM attestation 证书 SAN 缺少 TPM manufacturer/model/version (2.23.133.2.1/2/3)".into(),
        ));
    }
    Ok(())
}

fn hash_with_alg(name_alg: u16, data: &[u8]) -> Option<Vec<u8>> {
    match name_alg {
        0x0004 => {
            let mut h = Sha1::new();
            h.update(data);
            Some(h.finalize().to_vec())
        }
        0x000B => Some(Sha256::digest(data).to_vec()),
        0x000C => Some(Sha384::digest(data).to_vec()),
        0x000D => Some(Sha512::digest(data).to_vec()),
        _ => None,
    }
}

fn cose_sig_hash(alg: i64, data: &[u8]) -> Result<Vec<u8>> {
    match alg {
        -7 | -257 => Ok(Sha256::digest(data).to_vec()),
        -35 | -258 => Ok(Sha384::digest(data).to_vec()),
        -36 | -259 => Ok(Sha512::digest(data).to_vec()),
        other => Err(CoreError::Invalid(format!("TPM/attestation 不支持的签名算法 alg={other}"))),
    }
}

struct TpmPubAreaInfo {
    name_alg: u16,
    x: Vec<u8>,
    y: Vec<u8>,
    hash_over_inner: Vec<u8>,
    hash_over_full: Vec<u8>,
}

fn read_u16(b: &[u8], off: &mut usize) -> Result<u16> {
    if *off + 2 > b.len() {
        return Err(CoreError::Invalid("TPM 结构截断 (u16)".into()));
    }
    let v = u16::from_be_bytes([b[*off], b[*off + 1]]);
    *off += 2;
    Ok(v)
}
fn read_u32(b: &[u8], off: &mut usize) -> Result<u32> {
    if *off + 4 > b.len() {
        return Err(CoreError::Invalid("TPM 结构截断 (u32)".into()));
    }
    let v = u32::from_be_bytes([b[*off], b[*off + 1], b[*off + 2], b[*off + 3]]);
    *off += 4;
    Ok(v)
}
fn read_bytes<'a>(b: &'a [u8], off: &mut usize, n: usize) -> Result<&'a [u8]> {
    if *off + n > b.len() {
        return Err(CoreError::Invalid("TPM 结构截断 (bytes)".into()));
    }
    let s = &b[*off..*off + n];
    *off += n;
    Ok(s)
}

fn parse_tpm_pub_area(pub_area: &[u8]) -> Result<TpmPubAreaInfo> {
    // pubArea 为 TPM2B_PUBLIC（2 字节 size 前缀）；兼容少数只给 TPMT_PUBLIC 的实现。
    let (inner, full) = if pub_area.len() >= 2 {
        let sz = u16::from_be_bytes([pub_area[0], pub_area[1]]) as usize;
        if sz > 0 && 2 + sz <= pub_area.len() {
            (&pub_area[2..2 + sz], pub_area)
        } else {
            (pub_area, pub_area)
        }
    } else {
        return Err(CoreError::Invalid("TPM pubArea 过短".into()));
    };
    let mut off = 0usize;
    let ty = read_u16(inner, &mut off)?;
    let name_alg = read_u16(inner, &mut off)?;
    let _attrs = read_u32(inner, &mut off)?;
    let policy_len = read_u16(inner, &mut off)? as usize;
    read_bytes(inner, &mut off, policy_len)?;
    if ty != 0x0023 {
        return Err(CoreError::Invalid(format!(
            "TPM pubArea 仅支持 ECC 凭据公钥（type=0x{ty:04x}，本实现凭据为 ES256）"
        )));
    }
    // TPMS_ECC_PARMS: symmetric TPMT_SYM_DEF_OBJECT
    let sym_alg = read_u16(inner, &mut off)?;
    if sym_alg != 0x0010 {
        read_u16(inner, &mut off)?; // keyBits
        read_u16(inner, &mut off)?; // mode
    }
    // scheme TPMT_ECC_SCHEME
    let scheme = read_u16(inner, &mut off)?;
    if scheme != 0x0010 {
        read_u16(inner, &mut off)?; // hashAlg
    }
    let curve = read_u16(inner, &mut off)?;
    if curve != 0x0003 {
        return Err(CoreError::Invalid(format!("TPM ECC 曲线必须为 NIST P-256 (0x0003)，实际 0x{curve:04x}")));
    }
    // kdf TPMT_KDF_SCHEME
    let kdf = read_u16(inner, &mut off)?;
    if kdf != 0x0010 {
        read_u16(inner, &mut off)?;
    }
    let xl = read_u16(inner, &mut off)? as usize;
    let x = read_bytes(inner, &mut off, xl)?.to_vec();
    let yl = read_u16(inner, &mut off)? as usize;
    let y = read_bytes(inner, &mut off, yl)?.to_vec();
    let hash_over_inner = hash_with_alg(name_alg, inner)
        .ok_or_else(|| CoreError::Invalid(format!("TPM nameAlg 不支持: 0x{name_alg:04x}")))?;
    let hash_over_full = hash_with_alg(name_alg, full)
        .ok_or_else(|| CoreError::Invalid(format!("TPM nameAlg 不支持: 0x{name_alg:04x}")))?;
    Ok(TpmPubAreaInfo { name_alg, x, y, hash_over_inner, hash_over_full })
}

fn check_tpm_attestation(cert_info: &[u8], pub_area: &[u8], signed: &[u8], sec1: &[u8], alg: i64) -> Result<()> {
    if cert_info.len() < 4 {
        return Err(CoreError::Invalid("TPM certInfo 过短".into()));
    }
    let sz = u16::from_be_bytes([cert_info[0], cert_info[1]]) as usize;
    let body = if sz > 0 && 2 + sz <= cert_info.len() { &cert_info[2..2 + sz] } else { cert_info };
    let mut off = 0usize;
    let magic = read_u32(body, &mut off)?;
    if magic != 0xFF54_4347 {
        return Err(CoreError::Invalid("TPM certInfo magic 非 TPM_GENERATED_VALUE".into()));
    }
    let ty = read_u16(body, &mut off)?;
    if ty != 0x8017 {
        return Err(CoreError::Invalid("TPM certInfo type 非 TPM_ST_ATTEST_CERTIFY".into()));
    }
    let qs_len = read_u16(body, &mut off)? as usize;
    read_bytes(body, &mut off, qs_len)?;
    let extra_len = read_u16(body, &mut off)? as usize;
    let extra = read_bytes(body, &mut off, extra_len)?.to_vec();
    read_bytes(body, &mut off, 17)?; // clockInfo
    read_bytes(body, &mut off, 8)?; // firmwareVersion
    let name_len = read_u16(body, &mut off)? as usize;
    let attested_name = read_bytes(body, &mut off, name_len)?.to_vec();
    let qn_len = read_u16(body, &mut off)? as usize;
    read_bytes(body, &mut off, qn_len)?;

    let expected_extra = cose_sig_hash(alg, signed)?;
    if extra != expected_extra {
        return Err(CoreError::Invalid("TPM certInfo extraData 与 authData||clientDataHash 不一致".into()));
    }
    let pa = parse_tpm_pub_area(pub_area)?;
    let expected_name_a = {
        let mut v = pa.name_alg.to_be_bytes().to_vec();
        v.extend_from_slice(&pa.hash_over_inner);
        v
    };
    let expected_name_b = {
        let mut v = pa.name_alg.to_be_bytes().to_vec();
        v.extend_from_slice(&pa.hash_over_full);
        v
    };
    if attested_name != expected_name_a && attested_name != expected_name_b {
        return Err(CoreError::Invalid("TPM certified name 与 pubArea 哈希不一致".into()));
    }
    if sec1.len() != 65 || sec1[0] != 0x04 {
        return Err(CoreError::Invalid("TPM 凭据公钥不是未压缩 P-256 点".into()));
    }
    if pa.x != sec1[1..33] || pa.y != sec1[33..65] {
        return Err(CoreError::Invalid("TPM pubArea 公钥与凭据公钥不一致".into()));
    }
    Ok(())
}

fn check_android_key_extension(leaf: &X509Certificate<'_>, client_hash: &[u8]) -> Result<()> {
    let mut found = None;
    for ext in leaf.extensions() {
        if ext.oid.to_id_string() == "1.3.6.1.4.1.11129.2.1.17" {
            found = Some(ext.value);
            break;
        }
    }
    let Some(val) = found else {
        return Err(CoreError::Invalid("android-key attestation 证书缺少 KeyDescription 扩展".into()));
    };
    let root = parse_one(val).map_err(|_| CoreError::Invalid("android-key KeyDescription DER 非法".into()))?;
    if root.tag != 0x30 {
        return Err(CoreError::Invalid("android-key KeyDescription 必须为 SEQUENCE".into()));
    }
    let fields = seq_children(&root)?;
    let challenge = fields
        .get(4)
        .ok_or_else(|| CoreError::Invalid("android-key KeyDescription 缺少 attestationChallenge".into()))?;
    if challenge.tag != 0x04 || challenge.content != client_hash {
        return Err(CoreError::Invalid("android-key attestationChallenge 与 clientDataHash 不一致".into()));
    }
    Ok(())
}

fn check_apple_nonce(leaf: &X509Certificate<'_>, nonce: &[u8]) -> Result<()> {
    let mut found = None;
    for ext in leaf.extensions() {
        if ext.oid.to_id_string() == "1.2.840.113635.100.8.2" {
            found = Some(ext.value);
            break;
        }
    }
    let Some(val) = found else {
        return Err(CoreError::Invalid("apple attestation 证书缺少 nonce 扩展 (1.2.840.113635.100.8.2)".into()));
    };
    fn scan_tlvs(d: &[u8], nonce: &[u8], depth: usize) -> Result<bool> {
        let mut rest = d;
        while !rest.is_empty() {
            let (tlv, r) = read_tlv(rest)?;
            rest = r;
            if tlv.tag == 0x04 && tlv.content == nonce {
                return Ok(true);
            }
            if depth < 8 && matches!(tlv.tag, 0x30 | 0xA0 | 0xA1 | 0x04) {
                if scan_tlvs(tlv.content, nonce, depth + 1).unwrap_or(false) {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    }
    let outer = parse_one(val).map_err(|_| CoreError::Invalid("apple nonce 扩展 DER 非法".into()))?;
    if outer.tag != 0x30 || !scan_tlvs(outer.content, nonce, 1)? {
        return Err(CoreError::Invalid("apple attestation nonce 与 SHA-256(authData||clientDataHash) 不一致".into()));
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// 主入口
// ---------------------------------------------------------------------------

pub fn verify_attestation(input: &AttestationInput<'_>, policy: &AttestationPolicy) -> Result<AttestationOutcome> {
    let fmt = input.fmt;
    let mut chain: Option<ChainInfo> = None;
    let revocation: Option<RevocationReport>;
    let mut notes: Vec<String> = Vec::new();
    let att_type: String;

    match fmt {
        "none" => {
            if !input.att_stmt.is_empty() {
                return Err(CoreError::Invalid("fmt=none 时 attStmt 必须为空".into()));
            }
            att_type = "none".to_string();
            revocation = Some(RevocationReport {
                mode: policy.revocation.as_str().to_string(),
                checked: false,
                status: "not-applicable".into(),
                methods: vec![],
                errors: vec![],
                note: Some("fmt=none 无 attestation 证书链".into()),
            });
        }
        "packed" => {
            let sig = cbor_get(input.att_stmt, "sig").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("packed 缺少 sig".into()))?;
            let alg = cbor_get(input.att_stmt, "alg").and_then(as_i64).ok_or_else(|| CoreError::Invalid("packed 缺少 alg".into()))?;
            if let Some(x5c) = cbor_get(input.att_stmt, "x5c").and_then(as_bytes_array) {
                if x5c.is_empty() {
                    return Err(CoreError::Invalid("packed x5c 为空".into()));
                }
                let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
                    .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
                verify_with_cert(&leaf, alg, input.signed, &sig)?;
                let ci = check_chain(&x5c, &policy.roots)?;
                if let Some(ag) = input.aaguid {
                    check_aaguid_extension(&x5c[0], ag)?;
                }
                chain = Some(ci);
                att_type = "basic".to_string();
                revocation = Some(check_revocation(&x5c, &policy.roots, policy)?);
            } else {
                if alg != -7 {
                    return Err(CoreError::Invalid("self attestation 仅支持 ES256".into()));
                }
                verify_ecdsa_sec1(input.sec1, input.signed, &sig)
                    .map_err(|e| CoreError::Crypto(format!("self attestation 验签失败: {e}")))?;
                att_type = "self".to_string();
                revocation = Some(RevocationReport {
                    mode: policy.revocation.as_str().to_string(),
                    checked: false,
                    status: "not-applicable".into(),
                    methods: vec![],
                    errors: vec![],
                    note: Some("self attestation 无证书链".into()),
                });
            }
        }
        "fido-u2f" => {
            let att_stmt = input.att_stmt;
            let sig = cbor_get(att_stmt, "sig").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("fido-u2f 缺少 sig".into()))?;
            let x5c = cbor_get(att_stmt, "x5c").and_then(as_bytes_array).ok_or_else(|| CoreError::Invalid("fido-u2f 缺少 x5c".into()))?;
            let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
                .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
            let mut u2f = Vec::with_capacity(1 + 32 + 32 + input.cred_id.len() + 65);
            u2f.push(0x00);
            u2f.extend_from_slice(input.rp_hash);
            u2f.extend_from_slice(input.client_hash);
            u2f.extend_from_slice(input.cred_id);
            u2f.extend_from_slice(input.sec1);
            verify_with_cert(&leaf, -7, &u2f, &sig)?;
            let ci = check_chain(&x5c, &policy.roots)?;
            chain = Some(ci);
            att_type = "basic".to_string();
            revocation = Some(check_revocation(&x5c, &policy.roots, policy)?);
        }
        "tpm" => {
            let (ci, rev) = verify_tpm_policy(input, policy)?;
            chain = Some(ci);
            att_type = "basic".to_string();
            revocation = Some(rev);
        }
        "android-key" => {
            let (ci, rev) = verify_android_key_policy(input, policy)?;
            chain = Some(ci);
            att_type = "basic".to_string();
            revocation = Some(rev);
        }
        "apple" => {
            let (ci, rev) = verify_apple_policy(input, policy)?;
            chain = Some(ci);
            att_type = "anonca".to_string();
            revocation = Some(rev);
        }
        other => {
            return Err(CoreError::Invalid(format!(
                "unsupported-attestation-format: {other}（已支持 {}）",
                SUPPORTED_FORMATS.join("/")
            )));
        }
    }

    let trusted_by_roots = chain.as_ref().map(|c| c.trusted).unwrap_or(false);
    let mut trusted_by_mds = false;
    let mut mds_report: Option<MdsReport> = None;
    if let Some(mds_cfg) = &policy.mds {
        let leaf_der = leaf_der_for_mds(input);
        let (mut rep, meta_roots) = check_mds(mds_cfg, input.aaguid, leaf_der.as_deref(), policy)?;
        if let Some(x5c) = x5c_for_mds(input) {
            if !meta_roots.is_empty() {
                let meta_trusted = check_chain(&x5c, &meta_roots).map(|c| c.trusted).unwrap_or(false);
                trusted_by_mds = meta_trusted && rep.matched && rep.verified;
                rep.trustedByMetadata = trusted_by_mds;
            }
        }
        mds_report = Some(rep);
    } else {
        notes.push("未配置 FIDO MDS（AGI_CORE_MDS_BLOB/AGI_CORE_MDS_URL + AGI_CORE_MDS_ROOT），跳过元数据校验".into());
    }

    let trusted = trusted_by_roots || trusted_by_mds;
    if !trusted && policy.mds.is_some() {
        notes.push("未命中配置的 attestation 信任根或 FIDO MDS 元数据中的根证书".into());
    } else if !trusted {
        notes.push("未命中配置的信任根（AGI_CORE_WEBAUTHN_ROOTS）；密码学校验已通过".into());
    }

    Ok(AttestationOutcome {
        format: fmt.to_string(),
        att_type,
        verified: true,
        trusted,
        trusted_by_roots,
        trusted_by_mds,
        chain,
        revocation,
        mds: mds_report,
        notes,
    })
}

fn leaf_der_for_mds(input: &AttestationInput<'_>) -> Option<Vec<u8>> {
    let x5c = cbor_get(input.att_stmt, "x5c").and_then(as_bytes_array)?;
    x5c.first().cloned()
}

fn x5c_for_mds(input: &AttestationInput<'_>) -> Option<Vec<Vec<u8>>> {
    cbor_get(input.att_stmt, "x5c").and_then(as_bytes_array)
}

// The helper functions below duplicate verify_tpm/verify_android_key/verify_apple with policy-aware revocation.

fn verify_tpm_policy(input: &AttestationInput<'_>, policy: &AttestationPolicy) -> Result<(ChainInfo, RevocationReport)> {
    let att_stmt = input.att_stmt;
    let ver = cbor_get(att_stmt, "ver").and_then(as_text).ok_or_else(|| CoreError::Invalid("tpm 缺少 ver".into()))?;
    if ver != "2.0" {
        return Err(CoreError::Invalid("tpm attestation ver 必须为 2.0".into()));
    }
    let alg = cbor_get(att_stmt, "alg").and_then(as_i64).ok_or_else(|| CoreError::Invalid("tpm 缺少 alg".into()))?;
    let sig = cbor_get(att_stmt, "sig").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("tpm 缺少 sig".into()))?;
    let cert_info = cbor_get(att_stmt, "certInfo").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("tpm 缺少 certInfo".into()))?;
    let pub_area = cbor_get(att_stmt, "pubArea").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("tpm 缺少 pubArea".into()))?;
    let x5c = cbor_get(att_stmt, "x5c").and_then(as_bytes_array).ok_or_else(|| CoreError::Invalid("tpm 缺少 x5c".into()))?;
    let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
        .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
    verify_with_cert(&leaf, alg, &cert_info, &sig)?;
    let ci = check_chain(&x5c, &policy.roots)?;
    check_tpm_cert(&leaf)?;
    check_tpm_attestation(&cert_info, &pub_area, input.signed, input.sec1, alg)?;
    let rev = check_revocation(&x5c, &policy.roots, policy)?;
    Ok((ci, rev))
}

fn verify_android_key_policy(input: &AttestationInput<'_>, policy: &AttestationPolicy) -> Result<(ChainInfo, RevocationReport)> {
    let att_stmt = input.att_stmt;
    let alg = cbor_get(att_stmt, "alg").and_then(as_i64).ok_or_else(|| CoreError::Invalid("android-key 缺少 alg".into()))?;
    let sig = cbor_get(att_stmt, "sig").and_then(as_bytes).ok_or_else(|| CoreError::Invalid("android-key 缺少 sig".into()))?;
    let x5c = cbor_get(att_stmt, "x5c").and_then(as_bytes_array).ok_or_else(|| CoreError::Invalid("android-key 缺少 x5c".into()))?;
    let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
        .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
    verify_with_cert(&leaf, alg, input.signed, &sig)?;
    let ci = check_chain(&x5c, &policy.roots)?;
    leaf_matches_credential(&leaf, input.sec1)?;
    check_android_key_extension(&leaf, input.client_hash)?;
    let rev = check_revocation(&x5c, &policy.roots, policy)?;
    Ok((ci, rev))
}

fn verify_apple_policy(input: &AttestationInput<'_>, policy: &AttestationPolicy) -> Result<(ChainInfo, RevocationReport)> {
    let att_stmt = input.att_stmt;
    let x5c = cbor_get(att_stmt, "x5c").and_then(as_bytes_array).ok_or_else(|| CoreError::Invalid("apple 缺少 x5c".into()))?;
    let (_, leaf) = x509_parser::parse_x509_certificate(&x5c[0])
        .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
    let ci = check_chain(&x5c, &policy.roots)?;
    leaf_matches_credential(&leaf, input.sec1)?;
    let nonce = Sha256::digest(input.signed);
    check_apple_nonce(&leaf, &nonce)?;
    let rev = check_revocation(&x5c, &policy.roots, policy)?;
    Ok((ci, rev))
}

// ---------------------------------------------------------------------------
// 吊销校验：OCSP + CRL
// ---------------------------------------------------------------------------

fn check_revocation(x5c: &[Vec<u8>], roots: &[Vec<u8>], policy: &AttestationPolicy) -> Result<RevocationReport> {
    let mut report = RevocationReport {
        mode: policy.revocation.as_str().to_string(),
        checked: false,
        status: "unchecked".into(),
        methods: vec![],
        errors: vec![],
        note: None,
    };
    if policy.revocation == RevocationMode::Off {
        report.status = "skipped".into();
        report.note = Some("AGI_CORE_REVOCATION=off".into());
        return Ok(report);
    }
    let mut certs = Vec::new();
    for der in x5c {
        let (_, c) = x509_parser::parse_x509_certificate(der)
            .map_err(|e| CoreError::Invalid(format!("x5c 证书解析失败: {e}")))?;
        certs.push((der.clone(), c));
    }
    let mut root_certs = Vec::new();
    for der in roots {
        if let Ok((_, c)) = x509_parser::parse_x509_certificate(der) {
            root_certs.push((der.clone(), c));
        }
    }
    let mut any_good = false;
    for i in 0..certs.len() {
        let (der, cert) = &certs[i];
        // 跳过信任锚（root 自身 / 自签根）
        if roots.iter().any(|r| r == der) {
            continue;
        }
        if i + 1 < certs.len() && certs[i + 1].1.issuer().as_raw() == cert.subject().as_raw() && i + 1 == certs.len() - 1 {
            // 下一张是根证书（若自签）则当前仍需检查，不跳过；仅当自己是自签才跳过
        }
        let issuer_pair: Option<&(Vec<u8>, X509Certificate<'_>)> = if i + 1 < certs.len() {
            Some(&certs[i + 1])
        } else {
            root_certs
                .iter()
                .find(|(_, rc)| rc.subject().as_raw() == cert.issuer().as_raw())
        };
        let Some((issuer_der, issuer)) = issuer_pair else {
            report.errors.push(format!("chain[{i}] 找不到签发者证书，跳过吊销校验"));
            continue;
        };
        if cert.issuer().as_raw() == cert.subject().as_raw() && cert.verify_signature(Some(cert.public_key())).is_ok() {
            continue;
        }
        let ocsp_urls = ocsp_urls(cert);
        let crl_urls = crl_urls(cert);
        let mut done = false;
        let mut last_err = String::new();
        // 1) OCSP 优先
        if !ocsp_urls.is_empty() {
            for url in &ocsp_urls {
                match ocsp_check(der, issuer_der, issuer, url, policy) {
                    Ok(OcspStatus::Good) => {
                        report.methods.push(format!("ocsp:good:chain[{i}]"));
                        report.checked = true;
                        any_good = true;
                        done = true;
                        break;
                    }
                    Ok(OcspStatus::Revoked(detail)) => {
                        return Err(CoreError::Crypto(format!("attestation-cert-revoked: chain[{i}] OCSP {detail}")));
                    }
                    Ok(OcspStatus::Unknown) => {
                        last_err = "ocsp-unknown".into();
                    }
                    Err(e) => last_err = format!("ocsp:{e}"),
                }
            }
        }
        // 2) 回退 CRL
        if !done && !crl_urls.is_empty() {
            for url in &crl_urls {
                match crl_check(der, cert, issuer, url, policy) {
                    Ok(CrlStatus::Good) => {
                        report.methods.push(format!("crl:good:chain[{i}]"));
                        report.checked = true;
                        any_good = true;
                        done = true;
                        break;
                    }
                    Ok(CrlStatus::Revoked(detail)) => {
                        return Err(CoreError::Crypto(format!("attestation-cert-revoked: chain[{i}] CRL {detail}")));
                    }
                    Err(e) => last_err = format!("crl:{e}"),
                }
            }
        }
        if !done {
            if ocsp_urls.is_empty() && crl_urls.is_empty() {
                report.errors.push(format!("chain[{i}] 证书无 OCSP/CRL 分发点"));
            } else {
                report.errors.push(format!("chain[{i}] 吊销状态未能确认: {last_err}"));
            }
        }
    }
    if report.checked && report.errors.is_empty() {
        report.status = "good".into();
    } else if any_good {
        report.status = "partial".into();
    } else {
        report.status = "unchecked".into();
    }
    if policy.revocation == RevocationMode::Strict && !report.errors.is_empty() {
        return Err(CoreError::Invalid(format!(
            "revocation-check-failed(strict): {}",
            report.errors.join("; ")
        )));
    }
    if report.errors.is_empty() && report.methods.is_empty() {
        report.note = Some("无适用吊销检查目标（仅信任锚或空链）".into());
    }
    Ok(report)
}

fn ocsp_urls(cert: &X509Certificate<'_>) -> Vec<String> {
    let mut out = Vec::new();
    for ext in cert.extensions() {
        if let ParsedExtension::AuthorityInfoAccess(aia) = &ext.parsed_extension() {
            for desc in aia.iter() {
                if desc.access_method.to_id_string() == "1.3.6.1.5.5.7.48.1" {
                    if let GeneralName::URI(u) = desc.access_location {
                        if u.starts_with("http://") || u.starts_with("https://") {
                            out.push(u.to_string());
                        }
                    }
                }
            }
        }
    }
    out
}

fn crl_urls(cert: &X509Certificate<'_>) -> Vec<String> {
    let mut out = Vec::new();
    for ext in cert.extensions() {
        if let ParsedExtension::CRLDistributionPoints(cdp) = &ext.parsed_extension() {
            for p in cdp.points.iter() {
                if let Some(x509_parser::extensions::DistributionPointName::FullName(names)) = &p.distribution_point {
                    for gn in names {
                        if let GeneralName::URI(u) = gn {
                            if u.starts_with("http://") || u.starts_with("https://") {
                                out.push(u.to_string());
                            }
                        }
                    }
                }
            }
        }
    }
    out
}

enum OcspStatus {
    Good,
    Revoked(String),
    Unknown,
}

enum CrlStatus {
    Good,
    Revoked(String),
}

// ---------------------------------------------------------------------------
// DER helpers (for OCSP parsing / Apple nonce / Android KeyDescription)
// ---------------------------------------------------------------------------

#[derive(Clone, Copy, Debug)]
struct Tlv<'a> {
    tag: u8,
    content: &'a [u8],
    raw: &'a [u8],
}

fn read_tlv(input: &[u8]) -> Result<(Tlv<'_>, &[u8])> {
    if input.len() < 2 {
        return Err(CoreError::Invalid("DER 过短".into()));
    }
    let tag = input[0];
    let b = input[1];
    let (len, hdr) = if b & 0x80 == 0 {
        (b as usize, 2usize)
    } else {
        let n = (b & 0x7f) as usize;
        if n == 0 || n > 4 || input.len() < 2 + n {
            return Err(CoreError::Invalid("DER 长度非法".into()));
        }
        let mut l = 0usize;
        for i in 0..n {
            l = (l << 8) | input[2 + i] as usize;
        }
        (l, 2 + n)
    };
    if input.len() < hdr + len {
        return Err(CoreError::Invalid("DER 内容截断".into()));
    }
    let tlv = Tlv { tag, content: &input[hdr..hdr + len], raw: &input[..hdr + len] };
    Ok((tlv, &input[hdr + len..]))
}

fn parse_one(input: &[u8]) -> Result<Tlv<'_>> {
    let (tlv, rest) = read_tlv(input)?;
    if !rest.is_empty() {
        return Err(CoreError::Invalid("DER 尾部存在多余数据".into()));
    }
    Ok(tlv)
}

fn seq_children<'a>(tlv: &Tlv<'a>) -> Result<Vec<Tlv<'a>>> {
    if tlv.tag != 0x30 {
        return Err(CoreError::Invalid("DER 期望 SEQUENCE".into()));
    }
    let mut rest = tlv.content;
    let mut out = Vec::new();
    while !rest.is_empty() {
        let (t, r) = read_tlv(rest)?;
        out.push(t);
        rest = r;
    }
    Ok(out)
}

fn der_len(n: usize) -> Vec<u8> {
    if n < 0x80 {
        vec![n as u8]
    } else if n <= 0xff {
        vec![0x81, n as u8]
    } else if n <= 0xffff {
        vec![0x82, (n >> 8) as u8, n as u8]
    } else if n <= 0xff_ffff {
        vec![0x83, (n >> 16) as u8, (n >> 8) as u8, n as u8]
    } else {
        vec![0x84, (n >> 24) as u8, (n >> 16) as u8, (n >> 8) as u8, n as u8]
    }
}

fn der_tlv(tag: u8, content: &[u8]) -> Vec<u8> {
    let mut out = vec![tag];
    out.extend_from_slice(&der_len(content.len()));
    out.extend_from_slice(content);
    out
}
fn der_seq(parts: &[Vec<u8>]) -> Vec<u8> {
    let mut body = Vec::new();
    for p in parts {
        body.extend_from_slice(p);
    }
    der_tlv(0x30, &body)
}
fn oid_body(arcs: &[u64]) -> Vec<u8> {
    let mut body = vec![(arcs[0] * 40 + arcs[1]) as u8];
    for &a in &arcs[2..] {
        let mut tmp = vec![(a & 0x7f) as u8];
        let mut v = a >> 7;
        while v > 0 {
            tmp.push(0x80 | (v & 0x7f) as u8);
            v >>= 7;
        }
        tmp.reverse();
        body.extend_from_slice(&tmp);
    }
    body
}
fn der_oid(arcs: &[u64]) -> Vec<u8> {
    der_tlv(0x06, &oid_body(arcs))
}
fn der_octet(b: &[u8]) -> Vec<u8> {
    der_tlv(0x04, b)
}
fn der_integer(b: &[u8]) -> Vec<u8> {
    let mut v = b;
    while v.len() > 1 && v[0] == 0 {
        v = &v[1..];
    }
    if v.is_empty() {
        v = &[0];
    }
    let mut body = v.to_vec();
    if body[0] & 0x80 != 0 {
        body.insert(0, 0);
    }
    der_tlv(0x02, &body)
}

fn sha1_issuer_name_and_key(issuer: &X509Certificate<'_>) -> (Vec<u8>, Vec<u8>) {
    let mut h1 = Sha1::new();
    h1.update(issuer.subject().as_raw());
    let name_hash = h1.finalize().to_vec();
    let mut h2 = Sha1::new();
    h2.update(issuer.public_key().subject_public_key.data.as_ref());
    let key_hash = h2.finalize().to_vec();
    (name_hash, key_hash)
}

fn build_ocsp_request(cert: &X509Certificate<'_>, issuer: &X509Certificate<'_>) -> Vec<u8> {
    let (name_hash, key_hash) = sha1_issuer_name_and_key(issuer);
    let alg = der_seq(&[der_oid(&[1, 3, 14, 3, 2, 26]), der_tlv(0x05, &[])]);
    let cert_id = der_seq(&[
        alg,
        der_octet(&name_hash),
        der_octet(&key_hash),
        der_integer(cert.raw_serial()),
    ]);
    let req = der_seq(&[cert_id]);
    let req_list = der_seq(&[req]);
    let tbs = der_seq(&[req_list]);
    der_seq(&[tbs])
}

fn parse_asn1_time_ts(tlv: &Tlv<'_>) -> Result<i64> {
    if tlv.tag != 0x17 && tlv.tag != 0x18 {
        return Err(CoreError::Invalid("时间字段 tag 非 UTCTime/GeneralizedTime".into()));
    }
    let s = std::str::from_utf8(tlv.content).map_err(|_| CoreError::Invalid("时间字段非 ASCII".into()))?;
    if !s.ends_with('Z') {
        return Err(CoreError::Invalid("仅支持 Z 时区 ASN.1 时间".into()));
    }
    let digits = &s[..s.len() - 1];
    let (year, rest) = if tlv.tag == 0x17 {
        if digits.len() < 12 {
            return Err(CoreError::Invalid("UTCTime 长度非法".into()));
        }
        let yy: i32 = digits[0..2].parse().map_err(|_| CoreError::Invalid("UTCTime 年".into()))?;
        (if yy >= 50 { 1900 + yy } else { 2000 + yy }, &digits[2..])
    } else {
        if digits.len() < 14 {
            return Err(CoreError::Invalid("GeneralizedTime 长度非法".into()));
        }
        let yyyy: i32 = digits[0..4].parse().map_err(|_| CoreError::Invalid("GeneralizedTime 年".into()))?;
        (yyyy, &digits[4..])
    };
    if rest.len() < 10 {
        return Err(CoreError::Invalid("ASN.1 时间缺少时分秒".into()));
    }
    let mo: u32 = rest[0..2].parse().map_err(|_| CoreError::Invalid("月".into()))?;
    let d: u32 = rest[2..4].parse().map_err(|_| CoreError::Invalid("日".into()))?;
    let h: u32 = rest[4..6].parse().map_err(|_| CoreError::Invalid("时".into()))?;
    let mi: u32 = rest[6..8].parse().map_err(|_| CoreError::Invalid("分".into()))?;
    let se: u32 = rest[8..10].parse().map_err(|_| CoreError::Invalid("秒".into()))?;
    let dt = chrono::NaiveDate::from_ymd_opt(year, mo, d)
        .and_then(|d| d.and_hms_opt(h, mi, se))
        .ok_or_else(|| CoreError::Invalid("ASN.1 时间数值非法".into()))?;
    Ok(dt.and_utc().timestamp())
}

fn parse_ocsp_basic(basic: &[u8], cert: &X509Certificate<'_>, issuer: &X509Certificate<'_>) -> Result<OcspStatus> {
    let root = parse_one(basic)?;
    let fields = seq_children(&root)?;
    if fields.len() < 3 {
        return Err(CoreError::Invalid("BasicOCSPResponse 字段不足".into()));
    }
    let tbs = &fields[0];
    let alg_seq = &fields[1];
    let sig_bit = &fields[2];
    if sig_bit.tag != 0x03 || sig_bit.content.is_empty() {
        return Err(CoreError::Invalid("OCSP 签名 BIT STRING 非法".into()));
    }
    let sig = &sig_bit.content[1..];
    let alg_children = seq_children(alg_seq)?;
    let alg_oid = alg_children.first().map(|t| t.content).unwrap_or(&[]);
    let alg = if alg_oid == oid_body(&[1, 2, 840, 10045, 4, 3, 2]) {
        -7
    } else if alg_oid == oid_body(&[1, 2, 840, 113549, 1, 1, 11]) {
        -257
    } else {
        return Err(CoreError::Invalid("OCSP 签名算法仅支持 ecdsa-with-SHA256 / sha256WithRSAEncryption".into()));
    };
    // 可选 certs [0]
    let mut responder_der: Option<Vec<u8>> = None;
    if let Some(certs_field) = fields.get(3) {
        if certs_field.tag == 0xA0 {
            let (certs_seq, _) = read_tlv(certs_field.content)?;
            if certs_seq.tag == 0x30 {
                let rest = certs_seq.content;
                if !rest.is_empty() {
                    let (first, _) = read_tlv(rest)?;
                    responder_der = Some(first.raw.to_vec());
                }
            }
        }
    }
    let (responder_x509, responder_raw) = if let Some(rd) = &responder_der {
        let (_, rc) = x509_parser::parse_x509_certificate(rd)
            .map_err(|e| CoreError::Invalid(format!("OCSP responder 证书解析失败: {e}")))?;
        (rc, rd.as_slice())
    } else {
        (issuer.clone(), issuer.as_raw())
    };
    let is_same_as_issuer = responder_x509.subject().as_raw() == issuer.subject().as_raw()
        || responder_raw == issuer.as_raw();
    if !is_same_as_issuer {
        if !responder_x509.validity().is_valid() {
            return Err(CoreError::Invalid("OCSP responder 证书不在有效期内".into()));
        }
        responder_x509
            .verify_signature(Some(issuer.public_key()))
            .map_err(|_| CoreError::Crypto("OCSP responder 证书非签发者签发".into()))?;
        let mut has_ocsp_eku = false;
        if let Ok(Some(eku)) = responder_x509.extended_key_usage() {
            if eku.value.ocsp_signing {
                has_ocsp_eku = true;
            }
            for oid in eku.value.other.iter() {
                if oid.to_id_string() == "1.3.6.1.5.5.7.3.9" {
                    has_ocsp_eku = true;
                }
            }
        }
        if !has_ocsp_eku {
            return Err(CoreError::Invalid("OCSP responder 证书缺少 id-kp-OCSPSigning EKU".into()));
        }
    }
    verify_with_spki(responder_x509.public_key(), alg, tbs.raw, sig)?;

    // 解析 ResponseData
    let rd = seq_children(tbs)?;
    let mut idx = 0usize;
    if rd.get(idx).map(|t| t.tag) == Some(0xA0) {
        idx += 1; // version
    }
    if rd.get(idx).map(|t| t.tag == 0xA1 || t.tag == 0xA2).unwrap_or(false) {
        idx += 1; // responderID
    }
    let produced = rd.get(idx).ok_or_else(|| CoreError::Invalid("OCSP ResponseData 缺少 producedAt".into()))?;
    parse_asn1_time_ts(produced)?;
    idx += 1;
    let responses = rd.get(idx).ok_or_else(|| CoreError::Invalid("OCSP ResponseData 缺少 responses".into()))?;
    let now = chrono::Utc::now().timestamp();
    let (want_name, want_key) = sha1_issuer_name_and_key(issuer);
    let want_serial = normalize_serial(cert.raw_serial());
    let want_sha1_alg = oid_body(&[1, 3, 14, 3, 2, 26]);
    let mut last_status = OcspStatus::Unknown;
    let mut matched_any = false;
    for sr in seq_children(responses)? {
        let f = seq_children(&sr)?;
        if f.len() < 3 || f[0].tag != 0x30 {
            continue;
        }
        // 校验 SingleResponse.CertID 与请求目标一致（issuerNameHash/issuerKeyHash/serialNumber）
        let cid = seq_children(&f[0])?;
        if cid.len() < 4 {
            return Err(CoreError::Invalid("OCSP CertID 字段不足".into()));
        }
        let cid_alg = seq_children(&cid[0])?;
        if cid_alg.first().map(|t| t.content) != Some(want_sha1_alg.as_slice()) {
            return Err(CoreError::Invalid("OCSP CertID 哈希算法非 SHA-1".into()));
        }
        if cid[1].tag != 0x04 || cid[1].content != want_name.as_slice() {
            return Err(CoreError::Invalid("OCSP CertID issuerNameHash 与目标证书不匹配".into()));
        }
        if cid[2].tag != 0x04 || cid[2].content != want_key.as_slice() {
            return Err(CoreError::Invalid("OCSP CertID issuerKeyHash 与目标证书不匹配".into()));
        }
        if cid[3].tag != 0x02 || normalize_serial(cid[3].content) != want_serial {
            return Err(CoreError::Invalid("OCSP CertID serialNumber 与目标证书不匹配".into()));
        }
        let status = match f[1].tag {
            0x80 => OcspStatus::Good,
            0xA1 => OcspStatus::Revoked("revoked".into()),
            0x82 => OcspStatus::Unknown,
            _ => return Err(CoreError::Invalid("OCSP certStatus 非法".into())),
        };
        let this_update = parse_asn1_time_ts(&f[2])?;
        if this_update > now + 300 {
            return Err(CoreError::Invalid("OCSP thisUpdate 在未来".into()));
        }
        let mut has_next = false;
        // nextUpdate [0] EXPLICIT GeneralizedTime
        for extra in &f[3..] {
            if extra.tag == 0xA0 {
                let (nu, _) = read_tlv(extra.content)?;
                let ts = parse_asn1_time_ts(&nu)?;
                if ts < now {
                    return Err(CoreError::Invalid("OCSP nextUpdate 已过期".into()));
                }
                has_next = true;
            }
        }
        if !has_next && now - this_update > 86400 {
            return Err(CoreError::Invalid("OCSP 无 nextUpdate 且 thisUpdate 超过 24 小时".into()));
        }
        last_status = status;
        matched_any = true;
        break;
    }
    if !matched_any {
        return Err(CoreError::Invalid("OCSP 响应中没有匹配的 SingleResponse".into()));
    }
    Ok(last_status)
}

fn parse_ocsp_response(resp: &[u8], cert: &X509Certificate<'_>, issuer: &X509Certificate<'_>) -> Result<OcspStatus> {
    let root = parse_one(resp)?;
    let top = seq_children(&root)?;
    if top.len() < 2 {
        return Err(CoreError::Invalid("OCSPResponse 字段不足".into()));
    }
    if top[0].tag != 0x0A || top[0].content != [0] {
        return Err(CoreError::Invalid(format!("OCSP responseStatus 非 successful: {:?}", top[0].content)));
    }
    let rb_wrap = &top[1];
    if rb_wrap.tag != 0xA0 {
        return Err(CoreError::Invalid("OCSP 缺少 responseBytes".into()));
    }
    let (rb_seq, _) = read_tlv(rb_wrap.content)?;
    let rb = seq_children(&rb_seq)?;
    if rb.len() < 2 {
        return Err(CoreError::Invalid("ResponseBytes 字段不足".into()));
    }
    let expected_oid = der_oid(&[1, 3, 6, 1, 5, 5, 7, 48, 1, 1]);
    if rb[0].raw != expected_oid.as_slice() {
        return Err(CoreError::Invalid("OCSP responseType 非 id-pkix-ocsp-basic".into()));
    }
    if rb[1].tag != 0x04 {
        return Err(CoreError::Invalid("OCSP response OCTET STRING 非法".into()));
    }
    parse_ocsp_basic(rb[1].content, cert, issuer)
}

fn ocsp_check(cert_der: &[u8], issuer_der: &[u8], issuer: &X509Certificate<'_>, url: &str, policy: &AttestationPolicy) -> Result<OcspStatus> {
    let (_, cert) = x509_parser::parse_x509_certificate(cert_der)
        .map_err(|e| CoreError::Invalid(format!("证书解析失败: {e}")))?;
    let _ = issuer_der;
    let req = build_ocsp_request(&cert, issuer);
    let (code, body) = http_fetch(
        url,
        Some((&req, "application/ocsp-request")),
        policy.timeout,
        policy.allow_private_http,
    )?;
    if code != 200 {
        return Err(CoreError::Invalid(format!("OCSP HTTP {code}")));
    }
    parse_ocsp_response(&body, &cert, issuer)
}

fn normalize_serial(raw: &[u8]) -> Vec<u8> {
    let mut v = raw;
    while v.len() > 1 && v[0] == 0 {
        v = &v[1..];
    }
    v.to_vec()
}

fn crl_check(cert_der: &[u8], cert: &X509Certificate<'_>, issuer: &X509Certificate<'_>, url: &str, policy: &AttestationPolicy) -> Result<CrlStatus> {
    let _ = cert_der;
    let (code, body) = http_fetch(url, None, policy.timeout, policy.allow_private_http)?;
    if code != 200 {
        return Err(CoreError::Invalid(format!("CRL HTTP {code}")));
    }
    let (_, crl) = x509_parser::parse_x509_crl(&body)
        .map_err(|e| CoreError::Invalid(format!("CRL 解析失败: {e}")))?;
    if crl.issuer().as_raw() != issuer.subject().as_raw() {
        return Err(CoreError::Invalid("CRL issuer 与证书签发者不一致".into()));
    }
    crl.verify_signature(issuer.public_key())
        .map_err(|_| CoreError::Crypto("CRL 签名无效".into()))?;
    let now = chrono::Utc::now().timestamp();
    let this_update = crl.last_update().timestamp();
    if this_update > now + 300 {
        return Err(CoreError::Invalid("CRL thisUpdate 在未来".into()));
    }
    if let Some(nu) = crl.next_update() {
        if nu.timestamp() < now {
            return Err(CoreError::Invalid("CRL 已过期".into()));
        }
    } else if now - this_update > 7 * 86400 {
        return Err(CoreError::Invalid("CRL 无 nextUpdate 且超过 7 天未更新".into()));
    }
    let serial = normalize_serial(cert.raw_serial());
    for rc in crl.iter_revoked_certificates() {
        if rc.serial().to_bytes_be() == serial {
            return Ok(CrlStatus::Revoked(format!("serial={}", hex::encode(&serial))));
        }
    }
    Ok(CrlStatus::Good)
}

// ---------------------------------------------------------------------------
// HTTP 抓取
// ---------------------------------------------------------------------------

fn is_private_ip(ip: std::net::IpAddr) -> bool {
    match ip {
        std::net::IpAddr::V4(v4) => {
            v4.is_loopback() || v4.is_private() || v4.is_link_local() || v4.is_unspecified() || v4.is_broadcast()
        }
        std::net::IpAddr::V6(v6) => {
            v6.is_loopback()
                || v6.is_unspecified()
                || v6.is_unique_local()
                || v6.is_unicast_link_local()
                || v6.to_ipv4_mapped().map(|v4| v4.is_loopback() || v4.is_private() || v4.is_link_local()).unwrap_or(false)
        }
    }
}

fn validate_http_url(url: &str, allow_private: bool) -> Result<()> {
    let lower = url.trim().to_ascii_lowercase();
    let (rest, default_port) = if let Some(r) = lower.strip_prefix("https://") {
        (r, 443u16)
    } else if let Some(r) = lower.strip_prefix("http://") {
        (r, 80u16)
    } else {
        return Err(CoreError::Invalid(format!("不支持的 URL scheme: {url}")));
    };
    if rest.is_empty() || rest.contains('@') {
        return Err(CoreError::Invalid("URL 非法".into()));
    }
    let hostport = rest.split('/').next().unwrap_or(rest);
    let (host, port) = if hostport.starts_with('[') {
        let h = hostport.trim_start_matches('[').split(']').next().unwrap_or("");
        let p = hostport.rsplit("]:").next().and_then(|s| s.parse().ok()).unwrap_or(default_port);
        (h, p)
    } else if let Some((h, p)) = hostport.rsplit_once(':') {
        (h, p.parse().unwrap_or(default_port))
    } else {
        (hostport, default_port)
    };
    if allow_private {
        return Ok(());
    }
    if host == "localhost" || host.ends_with(".localhost") {
        return Err(CoreError::Invalid("拒绝访问 localhost（可用 AGI_CORE_HTTP_ALLOW_PRIVATE=1 放开）".into()));
    }
    if let Ok(ip) = host.parse::<std::net::IpAddr>() {
        if is_private_ip(ip) {
            return Err(CoreError::Invalid("拒绝访问私网/回环地址（可用 AGI_CORE_HTTP_ALLOW_PRIVATE=1 放开）".into()));
        }
        return Ok(());
    }
    // 域名解析后检查所有地址，降低指向内网的 SSRF 风险（不防 DNS rebinding）
    use std::net::ToSocketAddrs;
    if let Ok(addrs) = (host, port).to_socket_addrs() {
        for a in addrs {
            if is_private_ip(a.ip()) {
                return Err(CoreError::Invalid("域名解析到私网/回环地址，已拒绝（可用 AGI_CORE_HTTP_ALLOW_PRIVATE=1 放开）".into()));
            }
        }
    }
    Ok(())
}

fn http_fetch(url: &str, post: Option<(&[u8], &str)>, timeout: Duration, allow_private: bool) -> Result<(u16, Vec<u8>)> {
    validate_http_url(url, allow_private)?;
    let config = ureq::Agent::config_builder().timeout_global(Some(timeout)).build();
    let agent: ureq::Agent = config.into();
    let result = match post {
        Some((body, ct)) => agent.post(url).header("Content-Type", ct).send(body),
        None => agent.get(url).call(),
    };
    match result {
        Ok(mut resp) => {
            let code = resp.status().as_u16();
            let bytes = resp
                .body_mut()
                .with_config()
                .limit(MAX_HTTP_BODY)
                .read_to_vec()
                .map_err(|e| CoreError::Invalid(format!("读取响应失败: {e}")))?;
            Ok((code, bytes))
        }
        Err(ureq::Error::StatusCode(code)) => Ok((code, Vec::new())),
        Err(e) => Err(CoreError::Invalid(format!("HTTP 请求失败: {e}"))),
    }
}

// ---------------------------------------------------------------------------
// FIDO MDS 元数据校验
// ---------------------------------------------------------------------------

fn parse_date_ts(s: &str) -> Option<i64> {
    if let Ok(dt) = chrono::DateTime::parse_from_rfc3339(s) {
        return Some(dt.timestamp());
    }
    if let Ok(d) = chrono::NaiveDate::parse_from_str(s, "%Y-%m-%d") {
        return Some(d.and_hms_opt(23, 59, 59)?.and_utc().timestamp());
    }
    None
}

fn norm_aaguid(s: &str) -> String {
    s.chars().filter(|c| c.is_ascii_hexdigit()).collect::<String>().to_ascii_lowercase()
}

fn load_mds_blob(cfg: &MdsConfig) -> Result<String> {
    if let Some(p) = &cfg.blob_path {
        let raw = std::fs::read_to_string(p)
            .map_err(|e| CoreError::Invalid(format!("读取 FIDO MDS BLOB 失败 {}: {e}", p.display())))?;
        return Ok(raw.trim().to_string());
    }
    if let Some(url) = &cfg.url {
        let (code, body) = http_fetch(url, None, cfg.timeout, false)?;
        if code != 200 {
            return Err(CoreError::Invalid(format!("拉取 FIDO MDS BLOB HTTP {code}")));
        }
        return String::from_utf8(body).map_err(|_| CoreError::Invalid("FIDO MDS BLOB 非 UTF-8".into()));
    }
    Err(CoreError::Invalid("未配置 FIDO MDS 来源".into()))
}

fn metadata_key_id_candidates(leaf_der: &[u8]) -> Vec<String> {
    let Ok((_, cert)) = x509_parser::parse_x509_certificate(leaf_der) else { return Vec::new() };
    let mut out = Vec::new();
    let mut h = Sha1::new();
    h.update(cert.public_key().raw);
    let d = h.finalize();
    out.push(hex::encode(d));
    out.push(B64URL.encode(d));
    let mut h2 = Sha1::new();
    h2.update(cert.public_key().subject_public_key.data.as_ref());
    let d2 = h2.finalize();
    out.push(hex::encode(d2));
    // 证书 SKI 扩展
    for ext in cert.extensions() {
        if let ParsedExtension::SubjectKeyIdentifier(k) = &ext.parsed_extension() {
            out.push(hex::encode(k.0));
        }
    }
    out.sort();
    out.dedup();
    out
}

fn check_mds(cfg: &MdsConfig, aaguid: Option<&[u8; 16]>, leaf_der: Option<&[u8]>, policy: &AttestationPolicy) -> Result<(MdsReport, Vec<Vec<u8>>)> {
    let _ = policy;
    if cfg.roots.is_empty() {
        return Err(CoreError::Invalid("FIDO MDS 已配置但缺少 AGI_CORE_MDS_ROOT（MDS 信任根 PEM）".into()));
    }
    let blob = load_mds_blob(cfg)?;
    let parts: Vec<&str> = blob.split('.').collect();
    if parts.len() != 3 {
        return Err(CoreError::Invalid("FIDO MDS BLOB 不是合法 JWT（需 3 段）".into()));
    }
    let header_bytes = B64URL.decode(parts[0]).map_err(|_| CoreError::Invalid("MDS JWT header base64url 非法".into()))?;
    let payload_bytes = B64URL.decode(parts[1]).map_err(|_| CoreError::Invalid("MDS JWT payload base64url 非法".into()))?;
    let sig = B64URL.decode(parts[2]).map_err(|_| CoreError::Invalid("MDS JWT signature base64url 非法".into()))?;
    let header: Value = serde_json::from_slice(&header_bytes).map_err(|e| CoreError::Invalid(format!("MDS JWT header JSON 非法: {e}")))?;
    let payload: Value = serde_json::from_slice(&payload_bytes).map_err(|e| CoreError::Invalid(format!("MDS JWT payload JSON 非法: {e}")))?;
    let alg = match header.get("alg").and_then(|v| v.as_str()) {
        Some("ES256") => -7,
        Some("RS256") => -257,
        other => return Err(CoreError::Invalid(format!("MDS JWT 不支持的 alg: {other:?}"))),
    };
    let x5c: Vec<Vec<u8>> = header
        .get("x5c")
        .and_then(|v| v.as_array())
        .ok_or_else(|| CoreError::Invalid("MDS JWT header 缺少 x5c".into()))?
        .iter()
        .filter_map(|v| v.as_str())
        .map(|s| B64.decode(s).map_err(|_| CoreError::Invalid("MDS x5c base64 非法".into())))
        .collect::<Result<Vec<_>>>()?;
    if x5c.is_empty() {
        return Err(CoreError::Invalid("MDS JWT x5c 为空".into()));
    }
    let mds_chain = check_chain(&x5c, &cfg.roots)?;
    if !mds_chain.trusted {
        return Err(CoreError::Crypto("MDS JWT 签名证书链未命中 AGI_CORE_MDS_ROOT".into()));
    }
    let signing_input = format!("{}.{}", parts[0], parts[1]);
    let (_, mds_leaf) = x509_parser::parse_x509_certificate(&x5c[0])
        .map_err(|e| CoreError::Invalid(format!("MDS 叶子证书解析失败: {e}")))?;
    verify_with_spki(mds_leaf.public_key(), alg, signing_input.as_bytes(), &sig)
        .map_err(|_| CoreError::Crypto("MDS BLOB JWT 签名无效".into()))?;

    let next_update = payload.get("nextUpdate").and_then(|v| v.as_str()).map(|s| s.to_string());
    if let Some(nu) = &next_update {
        match parse_date_ts(nu) {
            Some(ts) if ts >= chrono::Utc::now().timestamp() => {}
            Some(_) => return Err(CoreError::Invalid(format!("FIDO MDS BLOB 已过期（nextUpdate={nu}）"))),
            None => return Err(CoreError::Invalid(format!("FIDO MDS nextUpdate 无法解析: {nu}"))),
        }
    } else {
        return Err(CoreError::Invalid("FIDO MDS BLOB 缺少 nextUpdate".into()));
    }
    let entries = payload
        .get("entries")
        .and_then(|v| v.as_array())
        .ok_or_else(|| CoreError::Invalid("FIDO MDS BLOB 缺少 entries".into()))?;
    let want_ag = aaguid.map(|a| hex::encode(a));
    let key_candidates = leaf_der.map(metadata_key_id_candidates).unwrap_or_default();
    let zero_ag = want_ag.as_deref().map(|s| s.chars().all(|c| c == '0')).unwrap_or(true);

    let mut matched: Option<&Value> = None;
    for e in entries {
        let entry_ag = e
            .get("aaguid")
            .or_else(|| e.pointer("/metadataStatement/aaguid"))
            .and_then(|v| v.as_str())
            .map(norm_aaguid);
        if let (false, Some(want), Some(ea)) = (zero_ag, want_ag.as_ref(), entry_ag.as_ref()) {
            if &norm_aaguid(want) == ea {
                matched = Some(e);
                break;
            }
        }
        // 密钥标识匹配（AAGUID 全零/缺失时）
        let ids = e
            .get("attestationCertificateKeyIdentifiers")
            .or_else(|| e.pointer("/metadataStatement/attestationCertificateKeyIdentifiers"))
            .and_then(|v| v.as_array());
        if let Some(ids) = ids {
            for id in ids.iter().filter_map(|v| v.as_str()) {
                let low = id.to_ascii_lowercase();
                if key_candidates.iter().any(|c| c == &low) {
                    matched = Some(e);
                    break;
                }
            }
        }
        if matched.is_some() {
            break;
        }
    }
    let Some(entry) = matched else {
        return Err(CoreError::Invalid("FIDO MDS 未找到与该认证器匹配的条目（AAGUID/证书密钥标识）".into()));
    };

    // 状态报告：取 effectiveDate 最新的一条
    let mut reports: Vec<(String, String)> = Vec::new();
    let mut latest: Option<(String, String)> = None;
    if let Some(arr) = entry.get("statusReports").and_then(|v| v.as_array()) {
        for r in arr {
            let st = r.get("status").and_then(|v| v.as_str()).unwrap_or("").to_string();
            let dt = r.get("effectiveDate").and_then(|v| v.as_str()).unwrap_or("").to_string();
            if !st.is_empty() {
                reports.push((st.clone(), dt.clone()));
                let newer = match &latest {
                    None => true,
                    Some((_, ld)) => dt > *ld,
                };
                if newer {
                    latest = Some((st, dt));
                }
            }
        }
    }
    let bad = ["REVOKED", "ATTESTATION_KEY_COMPROMISE", "USER_VERIFICATION_BYPASS", "USER_KEY_REMOTE_COMPROMISE", "USER_KEY_PHYSICAL_COMPROMISE"];
    let mut status = None;
    let mut status_date = None;
    if let Some((st, dt)) = latest {
        if bad.contains(&st.as_str()) {
            return Err(CoreError::Crypto(format!("FIDO MDS 状态拒绝: {st}（effective {dt}）")));
        }
        status = Some(st);
        status_date = Some(dt);
    }

    let mut meta_roots = Vec::new();
    if let Some(arr) = entry
        .pointer("/metadataStatement/attestationRootCertificates")
        .and_then(|v| v.as_array())
    {
        for r in arr {
            if let Some(s) = r.as_str() {
                if let Ok(der) = B64.decode(s.trim()) {
                    meta_roots.push(der);
                }
            }
        }
    }
    let description = entry
        .pointer("/metadataStatement/description")
        .and_then(|v| v.as_str())
        .map(|s| s.to_string());
    let entry_id = entry
        .get("aaguid")
        .or_else(|| entry.pointer("/metadataStatement/aaguid"))
        .and_then(|v| v.as_str())
        .map(|s| s.to_string())
        .or_else(|| entry.get("aai").and_then(|v| v.as_str()).map(|s| s.to_string()));
    let blob_no = payload.get("no").and_then(|v| v.as_u64());

    let rep = MdsReport {
        verified: true,
        matched: true,
        entryId: entry_id,
        description,
        status,
        statusDate: status_date,
        metadataRoots: meta_roots.len(),
        trustedByMetadata: false,
        blobNo: blob_no,
        nextUpdate: next_update,
        statusReports: reports.into_iter().map(|(s, d)| format!("{s}@{d}")).collect(),
    };
    Ok((rep, meta_roots))
}

// ---------------------------------------------------------------------------
// 自测与单元测试
// ---------------------------------------------------------------------------

mod selftest;

/// 独立端到端自测：TPM / android-key / apple 格式、CRL / OCSP 吊销、FIDO MDS 元数据校验。
pub fn selftest() -> Result<Value> {
    selftest::run()
}

#[cfg(test)]
mod tests;

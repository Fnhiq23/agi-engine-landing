//! 硬件根信任：Linux TPM 2.0（ESYS）为主机安全密钥，审计检查点附加硬件 ECDSA P-256 签名。
//! - 不持有可导出的私钥：密钥由 TPM 主种子派生（固定模板 → 公钥跨重启稳定），每次签名在芯片内完成。
//! - 设备不存在/TCTI 不可达时如实返回 unavailable，不影响软件 Ed25519 检查点。
//! - 可用 `AGI_CORE_TPM_TCTI`（或 `TPM2TOOLS_TCTI`）指定 TCTI，例如 `device:/dev/tpmrm0`、
//!   `swtpm:host=127.0.0.1,port=2321`；未设置时自动探测 `/dev/tpmrm0` → `/dev/tpm0`。

use crate::error::{CoreError, Result};
use serde_json::{json, Value};
use sha2::{Digest as _, Sha256};
use std::sync::Mutex;

pub const ALG_NAME: &str = "ES256";

pub fn tcti_spec() -> Option<String> {
    if let Ok(v) = std::env::var("AGI_CORE_TPM_TCTI") {
        if !v.trim().is_empty() {
            return Some(v.trim().to_string());
        }
    }
    if let Ok(v) = std::env::var("TPM2TOOLS_TCTI") {
        if !v.trim().is_empty() {
            return Some(v.trim().to_string());
        }
    }
    if std::path::Path::new("/dev/tpmrm0").exists() {
        return Some("device:/dev/tpmrm0".into());
    }
    if std::path::Path::new("/dev/tpm0").exists() {
        return Some("device:/dev/tpm0".into());
    }
    None
}

/// 探测硬件根密钥可用性（不产生副作用；会真实连接一次 TPM 并派生公钥）。
pub fn status() -> Value {
    #[cfg(all(target_os = "linux", feature = "tpm"))]
    {
        let Some(tcti) = tcti_spec() else {
            return json!({
                "available": false, "backend": "tpm2", "algorithm": ALG_NAME,
                "reason": "no TPM device or AGI_CORE_TPM_TCTI not configured"
            });
        };
        match tpm::pubkey_cached(&tcti) {
            Ok(pub_sec1) => json!({
                "available": true, "backend": "tpm2", "algorithm": ALG_NAME,
                "publicKey": hex::encode(pub_sec1), "tcti": tcti,
                "hardwareProtected": true
            }),
            Err(e) => json!({
                "available": false, "backend": "tpm2", "algorithm": ALG_NAME,
                "tcti": tcti, "reason": e
            }),
        }
    }
    #[cfg(not(all(target_os = "linux", feature = "tpm")))]
    {
        json!({
            "available": false, "backend": "none", "algorithm": ALG_NAME,
            "reason": "hardware keystore backend not enabled on this platform/build"
        })
    }
}

/// 用硬件密钥对任意消息签名（TPM 内 SHA-256 + ECDSA P-256，返回 DER 签名）。
pub fn sign_message(msg: &[u8]) -> Result<Value> {
    #[cfg(all(target_os = "linux", feature = "tpm"))]
    {
        let tcti = tcti_spec().ok_or_else(|| CoreError::Crypto("hardware-unavailable: no TPM device".into()))?;
        let (pub_sec1, sig_der) = tpm::sign(&tcti, msg)?;
        return Ok(json!({
            "ok": true,
            "backend": "tpm2",
            "algorithm": ALG_NAME,
            "publicKey": hex::encode(pub_sec1),
            "signature": hex::encode(sig_der),
            "messageSha256": hex::encode(Sha256::digest(msg)),
            "hardwareProtected": true
        }));
    }
    #[cfg(not(all(target_os = "linux", feature = "tpm")))]
    {
        let _ = msg;
        Err(CoreError::Crypto("hardware-unavailable: backend not enabled".into()))
    }
}

/// 校验硬件 ECDSA P-256 DER 签名（与 TPM 公钥 SEC1 hex 对应）。
pub fn verify_signature(pub_sec1_hex: &str, sig_der_hex: &str, message: &[u8]) -> bool {
    use p256::ecdsa::signature::Verifier;
    let Ok(pub_bytes) = hex::decode(pub_sec1_hex) else { return false };
    let Ok(sig_bytes) = hex::decode(sig_der_hex) else { return false };
    let Ok(vk) = p256::ecdsa::VerifyingKey::from_sec1_bytes(&pub_bytes) else { return false };
    let Ok(sig) = p256::ecdsa::Signature::from_der(&sig_bytes) else { return false };
    vk.verify(message, &sig).is_ok()
}

#[cfg(all(target_os = "linux", feature = "tpm"))]
mod tpm {
    use super::*;
    use std::str::FromStr;
    use tss_esapi::{
        interface_types::{
            algorithm::{EccSchemeAlgorithm, HashingAlgorithm},
            ecc::EccCurve,
            resource_handles::Hierarchy,
        },
        structures::{Digest, EccScheme, Public, Signature, SignatureScheme},
        utils::create_unrestricted_signing_ecc_public,
        Context, TctiNameConf,
    };

    static PUB_CACHE: Mutex<Option<(String, Vec<u8>)>> = Mutex::new(None);

    fn connect(tcti: &str) -> std::result::Result<Context, String> {
        if let Some(dev) = tcti.strip_prefix("device:") {
            if !std::path::Path::new(dev).exists() {
                return Err(format!("TPM 设备不存在: {dev}"));
            }
        }
        let conf = TctiNameConf::from_str(tcti).map_err(|e| format!("TCTI 配置非法: {e}"))?;
        Context::new(conf).map_err(|e| format!("TPM 连接失败: {e}"))
    }

    /// 创建/加载确定性 ECC P-256 签名主密钥（模板固定 → 公钥由 TPM 主种子稳定派生）。
    fn primary(ctx: &mut Context) -> std::result::Result<(tss_esapi::handles::KeyHandle, Vec<u8>), String> {
        let scheme = EccScheme::create(EccSchemeAlgorithm::EcDsa, Some(HashingAlgorithm::Sha256), None)
            .map_err(|e| format!("ecc scheme: {e}"))?;
        let pub_template = create_unrestricted_signing_ecc_public(scheme, EccCurve::NistP256)
            .map_err(|e| format!("pub template: {e}"))?;
        let res = ctx
            .execute_with_nullauth_session(|c| {
                c.create_primary(Hierarchy::Owner, pub_template.clone(), None, None, None, None)
            })
            .map_err(|e| format!("create_primary: {e}"))?;
        let pub_sec1 = match &res.out_public {
            Public::Ecc { unique, .. } => {
                let x = unique.x().as_slice();
                let y = unique.y().as_slice();
                if x.len() != 32 || y.len() != 32 {
                    return Err(format!("TPM 公钥坐标长度异常: x={} y={}", x.len(), y.len()));
                }
                let mut sec1 = Vec::with_capacity(65);
                sec1.push(0x04);
                sec1.extend_from_slice(x);
                sec1.extend_from_slice(y);
                sec1
            }
            _ => return Err("TPM 返回的公钥不是 ECC".into()),
        };
        Ok((res.key_handle, pub_sec1))
    }

    pub fn pubkey_cached(tcti: &str) -> std::result::Result<Vec<u8>, String> {
        {
            let guard = PUB_CACHE.lock().unwrap_or_else(|p| p.into_inner());
            if let Some((t, pk)) = guard.as_ref() {
                if t == tcti {
                    return Ok(pk.clone());
                }
            }
        }
        let mut ctx = connect(tcti)?;
        let (_handle, pk) = primary(&mut ctx)?;
        let mut guard = PUB_CACHE.lock().unwrap_or_else(|p| p.into_inner());
        *guard = Some((tcti.to_string(), pk.clone()));
        Ok(pk)
    }

    /// 非受限签名密钥不需要 hashcheck 票据：构造空票据（tag=HASHCHECK, hierarchy=NULL, digest 空）。
    fn null_ticket() -> tss_esapi::structures::HashcheckTicket {
        use tss_esapi::{
            constants::{tss::TPM2_RH_NULL, StructureTag},
            structures::HashcheckTicket,
            tss2_esys::{TPM2B_DIGEST, TPMT_TK_HASHCHECK},
        };
        let raw = TPMT_TK_HASHCHECK {
            tag: StructureTag::Hashcheck.into(),
            hierarchy: TPM2_RH_NULL,
            digest: TPM2B_DIGEST { size: 0, buffer: [0u8; 64] },
        };
        HashcheckTicket::try_from(raw).expect("null hashcheck ticket")
    }

    pub fn sign(tcti: &str, msg: &[u8]) -> crate::error::Result<(Vec<u8>, Vec<u8>)> {
        let mut ctx = connect(tcti).map_err(CoreError::Crypto)?;
        let (handle, pub_sec1) = primary(&mut ctx).map_err(CoreError::Crypto)?;
        let digest_bytes = Sha256::digest(msg);
        let digest = Digest::try_from(&digest_bytes[..])
            .map_err(|e| CoreError::Crypto(format!("digest: {e}")))?;
        let signature = ctx
            .execute_with_nullauth_session(|c| {
                c.sign(handle, digest, SignatureScheme::Null, null_ticket())
            })
            .map_err(|e| CoreError::Crypto(format!("tpm sign: {e}")))?;
        let Signature::EcDsa(ecc) = signature else {
            return Err(CoreError::Crypto("TPM 返回了非 ECDSA 签名".into()));
        };
        let r = ecc.signature_r().as_slice();
        let s = ecc.signature_s().as_slice();
        if r.len() != 32 || s.len() != 32 {
            return Err(CoreError::Crypto("TPM ECDSA 签名长度异常".into()));
        }
        let mut rb = [0u8; 32];
        let mut sb = [0u8; 32];
        rb.copy_from_slice(r);
        sb.copy_from_slice(s);
        let sig = p256::ecdsa::Signature::from_scalars(
            p256::FieldBytes::from(rb),
            p256::FieldBytes::from(sb),
        )
        .map_err(|e| CoreError::Crypto(format!("encode sig: {e}")))?;
        {
            let mut guard = PUB_CACHE.lock().unwrap_or_else(|p| p.into_inner());
            *guard = Some((tcti.to_string(), pub_sec1.clone()));
        }
        Ok((pub_sec1, sig.to_der().as_bytes().to_vec()))
    }
}

/// 自测：硬件可用则真实签名/验签并检测篡改；不可用则如实返回 available=false。
pub fn selftest() -> Result<Value> {
    let st = status();
    if st["available"] != true {
        return Ok(json!({"ok": true, "available": false, "status": st, "note": "本机无可用硬件根，未执行签名"}));
    }
    let msg = b"agi-core-hardware-selftest-v1";
    let out = sign_message(msg)?;
    let pub_hex = out["publicKey"].as_str().unwrap_or("");
    let sig_hex = out["signature"].as_str().unwrap_or("");
    let good = verify_signature(pub_hex, sig_hex, msg);
    let bad = !verify_signature(pub_hex, sig_hex, b"tampered-message");
    // 再次签名验证密钥稳定性（同公钥）
    let out2 = sign_message(msg)?;
    let stable = out2["publicKey"].as_str() == Some(pub_hex) && out2["signature"] != out["signature"];
    Ok(json!({
        "ok": good && bad && stable,
        "available": true,
        "backend": out["backend"],
        "algorithm": out["algorithm"],
        "publicKey": pub_hex,
        "verified": good,
        "tamperRejected": bad,
        "keyStableAcrossSign": stable
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn status_shape() {
        let s = status();
        assert!(s.get("available").is_some());
        assert_eq!(s["algorithm"], "ES256");
        // 验证软件校验器闭合
        let sk = p256::ecdsa::SigningKey::from_slice(&crate::crypto::random_bytes(32)).unwrap();
        use p256::ecdsa::signature::Signer;
        let msg = b"hello-hardware";
        let sig: p256::ecdsa::Signature = sk.sign(msg);
        let enc = sk.verifying_key().to_encoded_point(false);
        let pk_hex = hex::encode(enc.as_bytes());
        let sig_hex = hex::encode(sig.to_der().as_bytes());
        assert!(verify_signature(&pk_hex, &sig_hex, msg));
        assert!(!verify_signature(&pk_hex, &sig_hex, b"other"));
    }
}

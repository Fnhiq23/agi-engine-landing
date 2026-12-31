//! 加密原语：PBKDF2-SHA256（与浏览器 SecureVault 兼容）+ Argon2id（端侧原生）+ AES-256-GCM。
//! 信封字段与前端 `memory-pack/2-enc` 对齐：salt/iv/data 均为标准 base64，密文含 16 字节 GCM tag。

use crate::error::{CoreError, Result};
use aes_gcm::aead::{Aead, KeyInit};
use aes_gcm::{Aes256Gcm, Nonce};
use argon2::{Algorithm, Argon2, Params, Version};
use base64::engine::general_purpose::STANDARD as B64;
use base64::Engine;
use pbkdf2::pbkdf2_hmac;
use rand::RngCore;
use serde_json::{json, Value};
use sha2::Sha256;

pub const PBKDF2_ITER: u32 = 210_000;
pub const ARGON2_M_KIB: u32 = 65_536;
pub const ARGON2_T: u32 = 3;
pub const ARGON2_P: u32 = 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kdf {
    Pbkdf2,
    Argon2id,
}

impl Kdf {
    pub fn parse(s: &str) -> Result<Kdf> {
        match s.to_ascii_lowercase().as_str() {
            "pbkdf2" | "pbkdf2-sha256" | "pbkdf2_sha256" => Ok(Kdf::Pbkdf2),
            "argon2" | "argon2id" | "argon2id-v0x13" => Ok(Kdf::Argon2id),
            other => Err(CoreError::Invalid(format!("unsupported kdf: {other}"))),
        }
    }
    pub fn name(self) -> &'static str {
        match self {
            Kdf::Pbkdf2 => "PBKDF2-SHA256",
            Kdf::Argon2id => "Argon2id",
        }
    }
}

#[derive(Debug, Clone)]
pub struct EncryptOpts {
    pub kdf: Kdf,
    pub iter: u32,
    pub m_kib: u32,
    pub t: u32,
    pub p: u32,
}

impl Default for EncryptOpts {
    fn default() -> Self {
        Self { kdf: Kdf::Pbkdf2, iter: PBKDF2_ITER, m_kib: ARGON2_M_KIB, t: ARGON2_T, p: ARGON2_P }
    }
}

pub fn b64_encode(bytes: &[u8]) -> String {
    B64.encode(bytes)
}

pub fn b64_decode(s: &str) -> Result<Vec<u8>> {
    B64.decode(s.trim()).map_err(|e| CoreError::Crypto(format!("bad base64: {e}")))
}

pub fn random_bytes(n: usize) -> Vec<u8> {
    let mut buf = vec![0u8; n];
    rand::thread_rng().fill_bytes(&mut buf);
    buf
}

pub fn derive_key_pbkdf2(pass: &str, salt: &[u8], iter: u32) -> [u8; 32] {
    let mut key = [0u8; 32];
    pbkdf2_hmac::<Sha256>(pass.as_bytes(), salt, iter.max(1), &mut key);
    key
}

pub fn derive_key_argon2id(pass: &str, salt: &[u8], m_kib: u32, t: u32, p: u32) -> Result<[u8; 32]> {
    let params = Params::new(m_kib.max(8), t.max(1), p.max(1), Some(32))
        .map_err(|e| CoreError::Crypto(format!("argon2 params: {e}")))?;
    let argon = Argon2::new(Algorithm::Argon2id, Version::V0x13, params);
    let mut key = [0u8; 32];
    argon
        .hash_password_into(pass.as_bytes(), salt, &mut key)
        .map_err(|e| CoreError::Crypto(format!("argon2 derive: {e}")))?;
    Ok(key)
}

pub fn aes_gcm_encrypt(key: &[u8; 32], iv: &[u8], plaintext: &[u8]) -> Result<Vec<u8>> {
    if iv.len() != 12 {
        return Err(CoreError::Crypto("aes-gcm iv must be 12 bytes".into()));
    }
    let cipher = Aes256Gcm::new_from_slice(key).map_err(|_| CoreError::Crypto("bad aes key".into()))?;
    let iv_arr: [u8; 12] = iv.try_into().map_err(|_| CoreError::Crypto("bad iv".into()))?;
    let nonce = Nonce::from(iv_arr);
    cipher.encrypt(&nonce, plaintext).map_err(|_| CoreError::Crypto("encrypt failed".into()))
}

pub fn aes_gcm_decrypt(key: &[u8; 32], iv: &[u8], ciphertext: &[u8]) -> Result<Vec<u8>> {
    if iv.len() != 12 {
        return Err(CoreError::Crypto("aes-gcm iv must be 12 bytes".into()));
    }
    let cipher = Aes256Gcm::new_from_slice(key).map_err(|_| CoreError::Crypto("bad aes key".into()))?;
    let iv_arr: [u8; 12] = iv.try_into().map_err(|_| CoreError::Crypto("bad iv".into()))?;
    let nonce = Nonce::from(iv_arr);
    cipher.decrypt(&nonce, ciphertext).map_err(|_| CoreError::Crypto("decrypt-failed（口令不正确或密文损坏）".into()))
}

/// 产出与前端 SecureVault 兼容的密文字段：{v, alg, kdf, iter, salt, iv, data}。
/// Argon2id 额外带 m/t/p，便于未来参数升级与跨端校验。
pub fn encrypt_bytes(plain: &[u8], pass: &str, opts: &EncryptOpts) -> Result<Value> {
    if pass.trim().is_empty() {
        return Err(CoreError::Invalid("passphrase-required".into()));
    }
    let salt = random_bytes(16);
    let iv = random_bytes(12);
    let key = match opts.kdf {
        Kdf::Pbkdf2 => derive_key_pbkdf2(pass, &salt, opts.iter),
        Kdf::Argon2id => derive_key_argon2id(pass, &salt, opts.m_kib, opts.t, opts.p)?,
    };
    let ct = aes_gcm_encrypt(&key, &iv, plain)?;
    let mut env = json!({
        "v": 1,
        "alg": "AES-256-GCM",
        "kdf": opts.kdf.name(),
        "iter": opts.iter,
        "salt": b64_encode(&salt),
        "iv": b64_encode(&iv),
        "data": b64_encode(&ct),
    });
    if opts.kdf == Kdf::Argon2id {
        env["m"] = json!(opts.m_kib);
        env["t"] = json!(opts.t);
        env["p"] = json!(opts.p);
    }
    Ok(env)
}

/// 解密支持 PBKDF2-SHA256（浏览器兼容）与 Argon2id（端侧原生）。
pub fn decrypt_envelope(env: &Value, pass: &str) -> Result<Vec<u8>> {
    if pass.trim().is_empty() {
        return Err(CoreError::Invalid("passphrase-required".into()));
    }
    let kdf_str = env.get("kdf").and_then(|v| v.as_str()).unwrap_or("PBKDF2-SHA256");
    let kdf = Kdf::parse(kdf_str)?;
    let salt = b64_decode(env.get("salt").and_then(|v| v.as_str()).unwrap_or(""))?;
    let iv = b64_decode(env.get("iv").and_then(|v| v.as_str()).unwrap_or(""))?;
    let data = b64_decode(env.get("data").and_then(|v| v.as_str()).unwrap_or(""))?;
    if salt.len() < 8 || iv.len() != 12 || data.len() < 16 {
        return Err(CoreError::Crypto("decrypt-failed（信封字段缺失）".into()));
    }
    let key = match kdf {
        Kdf::Pbkdf2 => {
            let iter = env.get("iter").and_then(|v| v.as_u64()).unwrap_or(PBKDF2_ITER as u64) as u32;
            derive_key_pbkdf2(pass, &salt, iter)
        }
        Kdf::Argon2id => {
            let m = env.get("m").and_then(|v| v.as_u64()).unwrap_or(ARGON2_M_KIB as u64) as u32;
            let t = env.get("t").and_then(|v| v.as_u64()).unwrap_or(ARGON2_T as u64) as u32;
            let p = env.get("p").and_then(|v| v.as_u64()).unwrap_or(ARGON2_P as u64) as u32;
            derive_key_argon2id(pass, &salt, m, t, p)?
        }
    };
    aes_gcm_decrypt(&key, &iv, &data)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pbkdf2_roundtrip_and_wrong_pass() {
        let mut o = EncryptOpts::default();
        o.iter = 1_000; // 测试提速
        let env = encrypt_bytes(b"hello", "pw", &o).unwrap();
        assert_eq!(decrypt_envelope(&env, "pw").unwrap(), b"hello");
        assert!(decrypt_envelope(&env, "bad").is_err());
        let mut tampered = env.clone();
        tampered["data"] = json!(format!("{}AA", env["data"].as_str().unwrap()));
        assert!(decrypt_envelope(&tampered, "pw").is_err());
    }

    #[test]
    fn argon2id_roundtrip_and_wrong_pass() {
        let mut o = EncryptOpts::default();
        o.kdf = Kdf::Argon2id;
        o.m_kib = 4096;
        o.t = 2;
        let env = encrypt_bytes(b"secret", "pw", &o).unwrap();
        assert_eq!(env["kdf"], "Argon2id");
        assert_eq!(decrypt_envelope(&env, "pw").unwrap(), b"secret");
        assert!(decrypt_envelope(&env, "nope").is_err());
    }
}

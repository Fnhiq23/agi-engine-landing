//! 本地加密金库：随机主密钥用 Argon2id 派生 KEK 包裹（口令不落盘），
//! `secrets` 表中的敏感条目用主密钥 XChaCha20-Poly1305（24 字节 nonce）加密；
//! 旧数据（12 字节 nonce / AES-256-GCM）仍可解密。口令错误无法解包。

use crate::crypto::{
    aes_gcm_decrypt, b64_decode, b64_encode, decrypt_envelope, encrypt_bytes, random_bytes,
    xchacha_decrypt, xchacha_encrypt, Cipher, EncryptOpts, Kdf, ARGON2_M_KIB, ARGON2_P, ARGON2_T,
};
use crate::error::{CoreError, Result};
use crate::memory::now_ms;
use base64::engine::general_purpose::STANDARD as B64;
use base64::Engine;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};

const WRAP_KEY: &str = "vault_wrap";

fn wrap_opts() -> EncryptOpts {
    EncryptOpts {
        kdf: Kdf::Argon2id,
        cipher: Cipher::XChaCha20Poly1305,
        iter: 0,
        m_kib: ARGON2_M_KIB,
        t: ARGON2_T,
        p: ARGON2_P,
    }
}

pub fn init(conn: &Connection, pass: &str, force: bool) -> Result<Value> {
    if pass.trim().is_empty() {
        return Err(CoreError::Invalid("passphrase-required".into()));
    }
    let exists: Option<String> = conn
        .query_row("SELECT value FROM meta WHERE key = ?1", [WRAP_KEY], |r| r.get(0))
        .optional()?;
    if exists.is_some() && !force {
        return Err(CoreError::Invalid("vault-exists（如需重建请加 --force，会清空旧密文）".into()));
    }
    if exists.is_some() && force {
        conn.execute("DELETE FROM secrets", [])?;
    }
    let master = random_bytes(32);
    let env = encrypt_bytes(&master, pass, &wrap_opts())?;
    conn.execute(
        "INSERT INTO meta(key, value) VALUES (?1, ?2)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        params![WRAP_KEY, serde_json::to_string(&env)?],
    )?;
    Ok(json!({
        "ok": true, "kdf": "Argon2id", "cipher": "XChaCha20-Poly1305", "m": ARGON2_M_KIB, "t": ARGON2_T, "p": ARGON2_P,
        "note": "随机主密钥由 Argon2id 包裹后存入本地库；口令不落盘、丢失不可找回"
    }))
}

pub fn unlock(conn: &Connection, pass: &str) -> Result<[u8; 32]> {
    let raw: Option<String> = conn
        .query_row("SELECT value FROM meta WHERE key = ?1", [WRAP_KEY], |r| r.get(0))
        .optional()?;
    let Some(raw) = raw else {
        return Err(CoreError::NotFound("vault-not-initialized".into()));
    };
    let env: Value = serde_json::from_str(&raw)?;
    let master = decrypt_envelope(&env, pass)?;
    if master.len() != 32 {
        return Err(CoreError::Crypto("vault key corrupt".into()));
    }
    let mut out = [0u8; 32];
    out.copy_from_slice(&master);
    Ok(out)
}

pub fn put(conn: &Connection, pass: &str, name: &str, value: &str) -> Result<Value> {
    let slot = name.trim();
    if slot.is_empty() || slot.len() > 64 {
        return Err(CoreError::Invalid("secret name 非法".into()));
    }
    let master = unlock(conn, pass)?;
    let iv = random_bytes(24);
    let ct = xchacha_encrypt(&master, &iv, value.as_bytes())?;
    conn.execute(
        "INSERT INTO secrets(name, iv, data, updated_at_ms) VALUES (?1,?2,?3,?4)
         ON CONFLICT(name) DO UPDATE SET iv=excluded.iv, data=excluded.data, updated_at_ms=excluded.updated_at_ms",
        params![slot, b64_encode(&iv), b64_encode(&ct), now_ms()],
    )?;
    Ok(json!({"ok": true, "name": slot, "bytes": value.as_bytes().len()}))
}

pub fn get(conn: &Connection, pass: &str, name: &str) -> Result<Value> {
    let master = unlock(conn, pass)?;
    let row: Option<(String, String)> = conn
        .query_row("SELECT iv, data FROM secrets WHERE name = ?1", [name], |r| {
            Ok((r.get(0)?, r.get(1)?))
        })
        .optional()?;
    let Some((iv_b64, data_b64)) = row else {
        return Err(CoreError::NotFound("secret-not-found".into()));
    };
    let iv = b64_decode(&iv_b64)?;
    let data = b64_decode(&data_b64)?;
    let pt = if iv.len() == 24 {
        xchacha_decrypt(&master, &iv, &data)?
    } else {
        aes_gcm_decrypt(&master, &iv, &data)?
    };
    let text = String::from_utf8(pt).map_err(|_| CoreError::Crypto("secret 非 UTF-8".into()))?;
    Ok(json!({"ok": true, "name": name, "value": text}))
}

pub fn remove(conn: &Connection, pass: &str, name: &str) -> Result<Value> {
    let _ = unlock(conn, pass)?;
    let n = conn.execute("DELETE FROM secrets WHERE name = ?1", [name])?;
    Ok(json!({"ok": true, "removed": n}))
}

pub fn status(conn: &Connection) -> Result<Value> {
    let wrap: Option<String> = conn
        .query_row("SELECT value FROM meta WHERE key = ?1", [WRAP_KEY], |r| r.get(0))
        .optional()?;
    let count: i64 = conn.query_row("SELECT COUNT(*) FROM secrets", [], |r| r.get(0))?;
    let initialized = wrap.is_some();
    let mut out = json!({
        "ok": true, "initialized": initialized, "secrets": count,
        "kdf": "Argon2id", "cipher": "XChaCha20-Poly1305", "secretsLegacyAesFallback": true,
        "m": ARGON2_M_KIB, "t": ARGON2_T, "p": ARGON2_P
    });
    if let Some(w) = wrap {
        if let Ok(v) = serde_json::from_str::<Value>(&w) {
            out["createdAt"] = json!(v.get("createdAt").cloned().unwrap_or(json!("")));
        }
    }
    Ok(out)
}

// 保留 STANDARD base64 引用，避免未来扩展密文格式时未使用告警
#[allow(dead_code)]
fn _b64(s: &str) -> String {
    B64.encode(s.as_bytes())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::db::Core;
    
    fn tmp_core() -> Core {
        let dir = std::env::temp_dir().join(format!(
            "agi-vault-test-{}",
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        Core::open(&dir.join("core.db")).unwrap()
    }

    #[test]
    fn vault_init_put_get_wrong_pass() {
        let core = tmp_core();
        let r = init(&core.conn, "master-pass", false).unwrap();
        assert_eq!(r["ok"], true);
        put(&core.conn, "master-pass", "api_token", "sk-secret-123").unwrap();
        let got = get(&core.conn, "master-pass", "api_token").unwrap();
        assert_eq!(got["value"], "sk-secret-123");
        assert!(get(&core.conn, "wrong", "api_token").is_err());
        assert!(init(&core.conn, "master-pass", false).is_err());
        // 库内不出现明文
        let stored: String = core
            .conn
            .query_row("SELECT data FROM secrets WHERE name='api_token'", [], |r| r.get(0))
            .unwrap();
        assert!(!stored.contains("sk-secret-123"));
        let st = status(&core.conn).unwrap();
        assert_eq!(st["secrets"], 1);
        assert_eq!(st["initialized"], true);
    }
}

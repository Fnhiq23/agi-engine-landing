//! Passkey（WebAuthn）本机验证：保存 ES256 凭据公钥，验证 assertion（rpIdHash / UP 标志 / 签名 / 计数器）。
//! 诚实边界：不验证注册 attestation；硬件认证器不可用时可用软件模拟器自测（`passkey selftest`）。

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

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PasskeyInfo {
    pub cred_id: String,
    pub rp_id: String,
    pub alg: i64,
    pub sign_count: u32,
    pub name: String,
    pub created_at: String,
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
    // 立即校验为合法曲线点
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

pub fn register(conn: &Connection, cred_id: &str, cose: &[u8], rp_id: &str, name: &str) -> Result<Value> {
    let cred = cred_id.trim();
    if cred.is_empty() || cred.len() > 512 {
        return Err(CoreError::Invalid("cred_id 非法".into()));
    }
    if rp_id.trim().is_empty() {
        return Err(CoreError::Invalid("rp_id 必填".into()));
    }
    let sec1 = parse_cose_es256(cose)?;
    let created = now_iso();
    conn.execute(
        "INSERT INTO passkeys(cred_id, public_key_sec1, alg, rp_id, sign_count, name, created_at)
         VALUES (?1,?2,-7,?3,0,?4,?5)
         ON CONFLICT(cred_id) DO UPDATE SET public_key_sec1=excluded.public_key_sec1,
           rp_id=excluded.rp_id, sign_count=0, name=excluded.name, created_at=excluded.created_at",
        params![cred, sec1, rp_id.trim(), name.trim(), created],
    )?;
    Ok(json!({
        "ok": true, "credId": cred, "rpId": rp_id.trim(), "alg": -7,
        "name": name.trim(), "createdAt": created,
        "note": "已保存 ES256 公钥；注册阶段不验证 attestation（端侧信任本地注册仪式）"
    }))
}

pub fn list(conn: &Connection) -> Result<Vec<PasskeyInfo>> {
    let mut stmt = conn.prepare(
        "SELECT cred_id, rp_id, alg, sign_count, name, created_at FROM passkeys ORDER BY created_at DESC",
    )?;
    let rows = stmt.query_map([], |r| {
        Ok(PasskeyInfo {
            cred_id: r.get(0)?,
            rp_id: r.get(1)?,
            alg: r.get(2)?,
            sign_count: r.get::<_, i64>(3)? as u32,
            name: r.get(4)?,
            created_at: r.get(5)?,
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

/// 验证 WebAuthn assertion。`expected_origin` 为空时退化为校验收据 origin 域名属于 rp_id。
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
    let client: Value = serde_json::from_slice(&client_bytes)
        .map_err(|_| CoreError::Invalid("bad-client-data-json".into()))?;
    let ctype = client.get("type").and_then(|v| v.as_str()).unwrap_or("");
    if ctype != "webauthn.get" {
        return Err(CoreError::Invalid("client-data-type 必须为 webauthn.get".into()));
    }
    let got_chal = client.get("challenge").and_then(|v| v.as_str()).unwrap_or("");
    if got_chal.trim_end_matches('=') != input.challenge.trim_end_matches('=') {
        return Err(CoreError::Invalid("challenge-mismatch".into()));
    }
    let origin = client.get("origin").and_then(|v| v.as_str()).unwrap_or("").to_string();
    if !check_origin(&origin, &rp_id, expected_origin) {
        return Err(CoreError::Invalid("origin-mismatch".into()));
    }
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

    use p256::ecdsa::signature::Verifier;
    use p256::ecdsa::{Signature, VerifyingKey};
    let vk = VerifyingKey::from_sec1_bytes(&pub_sec1)
        .map_err(|_| CoreError::Invalid("stored public key invalid".into()))?;
    let ok = match Signature::from_der(&sig) {
        Ok(s) => vk.verify(&signed, &s).is_ok(),
        Err(_) => match Signature::from_slice(&sig) {
            Ok(s) => vk.verify(&signed, &s).is_ok(),
            Err(_) => false,
        },
    };
    if !ok {
        return Err(CoreError::Crypto("signature-invalid".into()));
    }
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

/// 用可丢弃的临时库跑一遍 Passkey 全流程的合成自测（软件模拟认证器，非硬件安全密钥）。
pub fn selftest() -> Result<Value> {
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
    let signing = p256::ecdsa::SigningKey::from_slice(&random_bytes(32))
        .map_err(|e| CoreError::Invalid(format!("keygen: {e}")))?;
    let vk = signing.verifying_key();
    let point = vk.to_encoded_point(false);
    let x = point.x().ok_or_else(|| CoreError::Invalid("no x".into()))?;
    let y = point.y().ok_or_else(|| CoreError::Invalid("no y".into()))?;
    let cose = encode_cose_es256(&x[..], &y[..]);
    let rp_id = "example.com";
    let origin = "https://example.com";
    register(conn, "cred-selftest", &cose, rp_id, "模拟认证器")?;
    let ch = new_challenge(conn)?;
    let challenge = ch["challenge"].as_str().unwrap().to_string();
    if !consume_challenge(conn, &challenge)? {
        return Err(CoreError::Invalid("challenge consume failed".into()));
    }
    let client_data = json!({"type": "webauthn.get", "challenge": challenge, "origin": origin, "crossOrigin": false});
    let client_bytes = serde_json::to_vec(&client_data)?;
    let mut auth_data = Vec::new();
    auth_data.extend_from_slice(&Sha256::digest(rp_id.as_bytes()));
    auth_data.push(0x05); // UP + UV
    auth_data.extend_from_slice(&1u32.to_be_bytes());
    let mut signed = auth_data.clone();
    signed.extend_from_slice(&Sha256::digest(&client_bytes));
    use p256::ecdsa::signature::Signer;
    let sig: p256::ecdsa::Signature = signing.sign(&signed);
    let input = AssertionInput {
        id: "cred-selftest".into(),
        challenge: challenge.clone(),
        client_data: b64url_encode(&client_bytes),
        auth_data: b64url_encode(&auth_data),
        sig: b64url_encode(&sig.to_der().as_bytes()),
        origin: Some(origin.into()),
    };
    let ok = verify_assertion(conn, &input, Some(origin))?;
    // 篡改挑战应失败
    let mut bad = input.clone();
    bad.challenge = b64url_encode(&random_bytes(32));
    let tamper_rejected = verify_assertion(conn, &bad, Some(origin)).is_err();
    let _ = std::fs::remove_dir_all(&dir);
    Ok(json!({
        "ok": ok.ok && tamper_rejected,
        "alg": ok.alg,
        "rpId": ok.rp_id,
        "signCount": ok.sign_count,
        "userVerified": ok.user_verified,
        "tamperRejected": tamper_rejected,
        "coseBytes": cose.len(),
        "note": "软件模拟 P-256 认证器端到端验证（含挑战/签名/计数器/篡改拒绝）；非硬件安全密钥"
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn selftest_full_flow() {
        let r = selftest().unwrap();
        assert_eq!(r["ok"], true, "{}", r);
        assert_eq!(r["tamperRejected"], true);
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

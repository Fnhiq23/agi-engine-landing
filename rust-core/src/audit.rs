//! 只追加审计链：与运行时 `auditAppend/auditProof` 同一公式：
//!   leaf = sha256(kind|ts|canonical(meta))，hash = sha256(prev|leaf)，Merkle 根覆盖叶子。
//! 元数据白名单过滤正文/隐私字段；另支持 Ed25519 设备签名检查点。

use crate::db::Core;
use crate::error::{CoreError, Result};
use crate::identity::{verify_hex, DeviceIdentity};
use crate::memory::{now_ms, sha256_hex};
use crate::pack::{canonical_json, merkle_root};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use std::fs;
use std::path::Path;

const SENSITIVE_KEYS: [&str; 11] = [
    "content", "text", "prompt", "message", "query", "title", "url", "token", "key", "pass", "email",
];
const AUDIT_MAX_JSONL: usize = 2000;

fn key_is_sensitive(k: &str) -> bool {
    let kl = k.to_lowercase();
    if kl == "ip" || kl.ends_with("_ip") {
        return true;
    }
    SENSITIVE_KEYS.iter().any(|s| kl.contains(s))
}

/// 与 server.mjs `auditMetaClean` 相同的白名单清洗：只留数值/布尔/短标识。
pub fn clean_meta(meta: &Value) -> Value {
    let mut out = Map::new();
    let src = match meta.as_object() {
        Some(m) => m,
        None => return Value::Object(out),
    };
    for (k, v) in src.iter().take(12) {
        if key_is_sensitive(k) {
            continue;
        }
        match v {
            Value::Number(n) => {
                if let Some(f) = n.as_f64() {
                    if f.is_finite() {
                        out.insert(k.clone(), json!(f.round() as i64));
                    }
                }
            }
            Value::Bool(b) => {
                out.insert(k.clone(), json!(b));
            }
            Value::String(s) => {
                let cleaned: String = s
                    .chars()
                    .filter(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | ':' | '-'))
                    .take(40)
                    .collect();
                out.insert(k.clone(), json!(cleaned));
            }
            _ => {}
        }
    }
    Value::Object(out)
}

fn clean_kind(kind: &str) -> String {
    let k: String = kind
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || *c == '-')
        .take(32)
        .collect();
    if k.is_empty() { "event".into() } else { k }
}

/// 追加一条本地审计（仅哈希与白名单元数据）。返回写入的条目。
pub fn append_conn(conn: &Connection, kind: &str, meta: Value) -> Result<Value> {
    let last: Option<(i64, String)> = conn
        .query_row("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1", [], |r| {
            Ok((r.get(0)?, r.get(1)?))
        })
        .ok();
    let seq = last.as_ref().map(|(s, _)| *s + 1).unwrap_or(1);
    let prev = last.map(|(_, h)| h).unwrap_or_else(|| "genesis".into());
    let ts = now_ms();
    let k = clean_kind(kind);
    let clean = clean_meta(&meta);
    let leaf = sha256_hex(&format!("{}|{}|{}", k, ts, canonical_json(&clean)));
    let hash = sha256_hex(&format!("{}|{}", prev, leaf));
    conn.execute(
        "INSERT INTO audit_log(seq, ts, kind, leaf, prev, hash, meta) VALUES (?1,?2,?3,?4,?5,?6,?7)",
        params![seq, ts, k, leaf, prev, hash, serde_json::to_string(&clean)?],
    )?;
    Ok(json!({
        "seq": seq, "ts": ts, "kind": k, "leaf": leaf, "prev": prev, "hash": hash, "meta": clean
    }))
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditVerify {
    pub ok: bool,
    pub algorithm: String,
    pub total: usize,
    pub returned: usize,
    pub chain_verified: bool,
    pub root: String,
    pub errors: Vec<String>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub entries: Vec<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub last_seq: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub last_hash: Option<String>,
}

fn verify_entry_self(e: &Value) -> std::result::Result<(), String> {
    let kind = e.get("kind").and_then(|v| v.as_str()).ok_or("missing kind")?;
    let ts = e
        .get("ts")
        .and_then(|v| v.as_i64().or_else(|| v.as_f64().map(|f| f as i64)))
        .ok_or("missing ts")?;
    let meta = e.get("meta").cloned().unwrap_or_else(|| json!({}));
    let leaf = e.get("leaf").and_then(|v| v.as_str()).ok_or("missing leaf")?;
    let prev = e.get("prev").and_then(|v| v.as_str()).ok_or("missing prev")?;
    let hash = e.get("hash").and_then(|v| v.as_str()).ok_or("missing hash")?;
    let want_leaf = sha256_hex(&format!("{}|{}|{}", kind, ts, canonical_json(&meta)));
    if want_leaf != leaf {
        return Err(format!("leaf mismatch at seq {}", e.get("seq").cloned().unwrap_or(json!(0))));
    }
    let want_hash = sha256_hex(&format!("{}|{}", prev, leaf));
    if want_hash != hash {
        return Err(format!("hash mismatch at seq {}", e.get("seq").cloned().unwrap_or(json!(0))));
    }
    Ok(())
}

/// 校验一组条目（与 `/api/audit/proof` 同口径：相邻 prev 连续 + 逐条重算 leaf/hash）。
/// `require_genesis` 为 true 时要求首条 prev 必须是 genesis（本地完整链）。
pub fn verify_entries(entries: &[Value], require_genesis: bool) -> AuditVerify {
    let mut errors = Vec::new();
    let mut leaves = Vec::new();
    for (i, e) in entries.iter().enumerate() {
        if let Some(leaf) = e.get("leaf").and_then(|v| v.as_str()) {
            leaves.push(leaf.to_string());
        }
        if let Err(err) = verify_entry_self(e) {
            errors.push(err);
        }
        let prev = e.get("prev").and_then(|v| v.as_str()).unwrap_or("");
        if i == 0 {
            if require_genesis && prev != "genesis" {
                errors.push("首条 prev 不是 genesis".into());
            }
        } else {
            let prev_hash = entries[i - 1].get("hash").and_then(|v| v.as_str()).unwrap_or("");
            if prev != prev_hash {
                errors.push(format!("prev 链断裂 at index {i}"));
            }
        }
    }
    let chain_ok = errors.is_empty();
    let root = merkle_root(&leaves);
    AuditVerify {
        ok: chain_ok,
        algorithm: "sha256-chain+merkle".into(),
        total: entries.len(),
        returned: entries.len(),
        chain_verified: chain_ok,
        root,
        errors,
        entries: Vec::new(),
        last_seq: None,
        last_hash: None,
    }
}

/// 校验本地 SQLite 审计链（从 genesis 起连续）。
pub fn verify_db(core: &Core, include_entries: bool) -> Result<AuditVerify> {
    let mut stmt = core
        .conn
        .prepare("SELECT seq, ts, kind, leaf, prev, hash, meta FROM audit_log ORDER BY seq ASC")?;
    let mut entries: Vec<Value> = Vec::new();
    let rows = stmt.query_map([], |r| {
        let meta_txt: String = r.get(6)?;
        let meta: Value = serde_json::from_str(&meta_txt).unwrap_or_else(|_| json!({}));
        Ok(json!({
            "seq": r.get::<_, i64>(0)?,
            "ts": r.get::<_, i64>(1)?,
            "kind": r.get::<_, String>(2)?,
            "leaf": r.get::<_, String>(3)?,
            "prev": r.get::<_, String>(4)?,
            "hash": r.get::<_, String>(5)?,
            "meta": meta
        }))
    })?;
    for r in rows {
        entries.push(r?);
    }
    let mut v = verify_entries(&entries, true);
    v.total = entries.len();
    v.last_seq = entries.last().and_then(|e| e.get("seq").and_then(|x| x.as_i64()));
    v.last_hash = entries.last().and_then(|e| e.get("hash").and_then(|x| x.as_str()).map(String::from));
    if include_entries {
        let skip = entries.len().saturating_sub(50);
        v.entries = entries[skip..].to_vec();
    }
    Ok(v)
}

/// 校验运行时 `audit.jsonl`（环形保留 ≤2000 条，首条 prev 允许指向已被裁剪的旧条目）。
pub fn verify_jsonl(path: &Path) -> Result<AuditVerify> {
    let raw = fs::read_to_string(path)?;
    let mut lines: Vec<&str> = raw.lines().filter(|l| !l.trim().is_empty()).collect();
    if lines.len() > AUDIT_MAX_JSONL {
        lines = lines.split_off(lines.len() - AUDIT_MAX_JSONL);
    }
    let mut entries = Vec::new();
    let mut parse_errors = 0usize;
    for line in &lines {
        match serde_json::from_str::<Value>(line) {
            Ok(v) if v.is_object() => entries.push(v),
            _ => parse_errors += 1,
        }
    }
    let mut v = verify_entries(&entries, false);
    if parse_errors > 0 {
        v.ok = false;
        v.chain_verified = false;
        v.errors.push(format!("{parse_errors} 行无法解析"));
    }
    v.total = entries.len();
    v.last_seq = entries.last().and_then(|e| e.get("seq").and_then(|x| x.as_i64()));
    v.last_hash = entries.last().and_then(|e| e.get("hash").and_then(|x| x.as_str()).map(String::from));
    Ok(v)
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditCheckpoint {
    pub ok: bool,
    pub algorithm: String,
    pub seq: i64,
    pub head: String,
    pub merkle_root: String,
    pub ts: i64,
    pub device_pub: String,
    pub signature: String,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hw_backend: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hw_algorithm: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hw_pub: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hw_signature: Option<String>,
}

/// 对当前链头 + 全量 Merkle 根签名，产出可离线核验的设备检查点。
pub fn sign_checkpoint(core: &Core, identity_path: &Path) -> Result<AuditCheckpoint> {
    let v = verify_db(core, false)?;
    if !v.ok {
        return Err(CoreError::Invalid(format!("audit chain invalid: {}", v.errors.join("; "))));
    }
    let seq = v.last_seq.unwrap_or(0);
    let head = v.last_hash.clone().unwrap_or_else(|| "genesis".into());
    let ts = now_ms();
    let message = format!(
        "agi-audit-checkpoint-v1|{}|{}|{}|{}",
        seq, head, v.root, ts
    );
    let id = DeviceIdentity::load_or_create(identity_path)?;
    let signature = id.sign_hex(&message);
    // v5.16：硬件根（TPM 2.0）可用时追加芯片内 ECDSA P-256 签名；不可用则如实留空，不影响 Ed25519 检查点
    let hw = crate::hardware::sign_message(message.as_bytes()).ok();
    let (hw_backend, hw_algorithm, hw_pub, hw_signature) = match hw {
        Some(h) => (
            h.get("backend").and_then(|x| x.as_str()).map(String::from),
            h.get("algorithm").and_then(|x| x.as_str()).map(String::from),
            h.get("publicKey").and_then(|x| x.as_str()).map(String::from),
            h.get("signature").and_then(|x| x.as_str()).map(String::from),
        ),
        None => (None, None, None, None),
    };
    let algorithm = if hw_signature.is_some() { "Ed25519+ES256" } else { "Ed25519" }.to_string();
    Ok(AuditCheckpoint {
        ok: true,
        algorithm,
        seq,
        head,
        merkle_root: v.root,
        ts,
        device_pub: id.pub_hex,
        signature,
        message,
        hw_backend,
        hw_algorithm,
        hw_pub,
        hw_signature,
    })
}

pub fn verify_checkpoint(cp: &AuditCheckpoint) -> bool {
    let want = format!(
        "agi-audit-checkpoint-v1|{}|{}|{}|{}",
        cp.seq, cp.head, cp.merkle_root, cp.ts
    );
    if want != cp.message {
        return false;
    }
    if !verify_hex(&cp.device_pub, &want, &cp.signature).unwrap_or(false) {
        return false;
    }
    // 硬件签名：四字段要么全无（纯软件检查点），要么齐全且验签通过
    let hw_any = cp.hw_pub.is_some() || cp.hw_signature.is_some() || cp.hw_backend.is_some();
    if hw_any {
        let (Some(pk), Some(sig)) = (cp.hw_pub.as_deref(), cp.hw_signature.as_deref()) else {
            return false;
        };
        if !crate::hardware::verify_signature(pk, sig, want.as_bytes()) {
            return false;
        }
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::db::Core;

    fn tmp_core(name: &str) -> Core {
        let dir = std::env::temp_dir().join(format!(
            "agi-audit-test-{}-{}",
            name,
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        Core::open(&dir.join("core.db")).unwrap()
    }

    #[test]
    fn clean_meta_filters_sensitive_and_formats() {
        let m = json!({
            "content": "绝不能落盘", "message": "x", "query": "y",
            "chars": 12.6, "ok": true, "stage": "v5.15+clean", "nested": {"a": 1}
        });
        let c = clean_meta(&m);
        assert!(c.get("content").is_none());
        assert!(c.get("message").is_none());
        assert!(c.get("query").is_none());
        assert!(c.get("nested").is_none());
        assert_eq!(c["chars"], 13);
        assert_eq!(c["ok"], true);
        assert_eq!(c["stage"], "v5.15clean");
    }

    #[test]
    fn append_verify_and_tamper_detection() {
        let core = tmp_core("chain");
        let e1 = append_conn(&core.conn, "chat", json!({"chars": 120, "k": 3})).unwrap();
        assert_eq!(e1["prev"], "genesis");
        let e2 = append_conn(&core.conn, "kb-scan", json!({"items": 4})).unwrap();
        assert_eq!(e2["prev"], e1["hash"]);
        let v = verify_db(&core, false).unwrap();
        assert!(v.ok, "{:?}", v.errors);
        assert_eq!(v.total, 2);
        // 篡改一条
        core.conn
            .execute("UPDATE audit_log SET meta = '{\"items\":99}' WHERE seq = 2", [])
            .unwrap();
        let bad = verify_db(&core, false).unwrap();
        assert!(!bad.ok);
    }

    #[test]
    fn checkpoint_sign_and_verify() {
        let core = tmp_core("cp");
        append_conn(&core.conn, "chat", json!({"chars": 10})).unwrap();
        let key_path = std::env::temp_dir().join(format!(
            "agi-audit-cp-key-{}.key",
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let cp = sign_checkpoint(&core, &key_path).unwrap();
        assert!(cp.ok);
        assert!(verify_checkpoint(&cp));
        let mut bad = cp.clone();
        bad.seq += 1;
        assert!(!verify_checkpoint(&bad));
    }
}

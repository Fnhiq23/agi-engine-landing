//! 本机侧车 HTTP 服务（默认只绑 127.0.0.1）：供同源 Node 运行时反代，也可被桌面壳直接调用。
//! 所有请求按需打开 SQLite 连接（WAL 支持多读一写），无状态、无明文口令落盘。

use crate::audit;
use crate::crypto::{self, Cipher, EncryptOpts, Kdf};
use crate::db::Core;
use crate::error::{CoreError, Result};
use crate::identity::DeviceIdentity;
use crate::memory::{self, NewMemory};
use crate::pack;
use crate::passkey::{self, AssertionInput};
use crate::vault;
use base64::engine::general_purpose::{STANDARD as B64, URL_SAFE_NO_PAD as B64URL};
use base64::Engine;
use serde_json::{json, Value};
use std::io::Read;
use std::path::PathBuf;
use tiny_http::{Header, Method, Request, Response, Server, StatusCode};

const MAX_BODY: usize = 16 * 1024 * 1024;

pub struct ServerOpts {
    pub db_path: PathBuf,
    pub bind: String,
    pub port: u16,
    pub rp_origin: Option<String>,
}

fn json_response(status: u16, value: &Value) -> Response<std::io::Cursor<Vec<u8>>> {
    let body = serde_json::to_vec(value).unwrap_or_else(|_| b"{\"ok\":false,\"error\":\"encode\"}".to_vec());
    let ct = Header::from_bytes(&b"Content-Type"[..], &b"application/json; charset=utf-8"[..]).unwrap();
    let cache = Header::from_bytes(&b"Cache-Control"[..], &b"no-store"[..]).unwrap();
    Response::from_data(body)
        .with_status_code(StatusCode(status))
        .with_header(ct)
        .with_header(cache)
}

fn err_status(e: &CoreError) -> u16 {
    match e {
        CoreError::Invalid(_) | CoreError::Json(_) | CoreError::Crypto(_) => 400,
        CoreError::NotFound(_) => 404,
        CoreError::Sql(rusqlite::Error::QueryReturnedNoRows) => 404,
        _ => 500,
    }
}

fn parse_query(url: &str) -> (String, Vec<(String, String)>) {
    let (path, qs) = match url.split_once('?') {
        Some((p, q)) => (p.to_string(), q),
        None => (url.to_string(), ""),
    };
    let mut out = Vec::new();
    for pair in qs.split('&').filter(|p| !p.is_empty()) {
        let (k, v) = pair.split_once('=').unwrap_or((pair, ""));
        out.push((percent_decode(k), percent_decode(v)));
    }
    (path, out)
}

fn percent_decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out: Vec<u8> = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(hex) = std::str::from_utf8(&bytes[i + 1..i + 3]) {
                if let Ok(b) = u8::from_str_radix(hex, 16) {
                    out.push(b);
                    i += 3;
                    continue;
                }
            }
        }
        if bytes[i] == b'+' {
            out.push(b' ');
        } else {
            out.push(bytes[i]);
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).to_string()
}

fn qget<'a>(q: &'a [(String, String)], key: &str) -> Option<&'a str> {
    q.iter().find(|(k, _)| k == key).map(|(_, v)| v.as_str())
}

fn read_json(req: &mut Request, allow_empty: bool) -> Result<Value> {
    let mut buf = Vec::new();
    let mut reader = req.as_reader().take((MAX_BODY + 1) as u64);
    reader.read_to_end(&mut buf)?;
    if buf.len() > MAX_BODY {
        return Err(CoreError::Invalid("payload_too_large".into()));
    }
    if buf.is_empty() {
        if allow_empty {
            return Ok(json!({}));
        }
        return Err(CoreError::Invalid("empty_body".into()));
    }
    Ok(serde_json::from_slice(&buf)?)
}

fn decode_flexible_b64(s: &str) -> Result<Vec<u8>> {
    B64URL
        .decode(s.trim().trim_end_matches('='))
        .or_else(|_| B64.decode(s.trim()))
        .map_err(|e| CoreError::Invalid(format!("bad base64: {e}")))
}

fn handle(opts: &ServerOpts, req: &mut Request) -> Result<(u16, Value)> {
    let (path, q) = parse_query(req.url());
    let method = req.method().clone();
    if method == Method::Options {
        return Ok((204, json!({})));
    }
    let core = Core::open(&opts.db_path)?;
    let conn = &core.conn;

    if path == "/api/core/health" && method == Method::Get {
        let stats = memory::stats(&core)?;
        let id = DeviceIdentity::load_or_create(&core.identity_path())?;
        let att_policy = crate::attestation::AttestationPolicy::from_env();
        return Ok((
            200,
            json!({
                "ok": true,
                "name": "agi-core",
                "protocol": "agi-core/1",
                "version": env!("CARGO_PKG_VERSION"),
                "db": core.path.display().to_string(),
                "devicePub": id.pub_hex,
                "vectorDim": crate::text::EMBED_DIM,
                "capabilities": {
                    "wal": true,
                    "fts5": stats.fts5,
                    "sqliteVec": true,
                    "hybridSearch": true,
                    "argon2id": true,
                    "pbkdf2": true,
                    "aes256gcm": true,
                    "passkeyEs256": true,
                    "passkeyAttestation": crate::attestation::SUPPORTED_FORMATS,
                    "passkeyRevocation": att_policy.revocation != crate::attestation::RevocationMode::Off,
                    "fidoMds": att_policy.mds.is_some(),
                    "ed25519Audit": true,
                    "sqlcipher": core.encrypted(),
                    "neuralEmbedding": stats.embedding.starts_with("neural"),
                    "hardwareKey": crate::hardware::status()["available"] == true,
                    "memoryPack": pack::PACK_FORMAT
                },
                "embedding": {"mode": stats.embedding, "dim": stats.vector_dim},
                "attestationPolicy": att_policy.summary(),
                "hardware": crate::hardware::status(),
                "stats": stats
            }),
        ));
    }
    if path == "/api/core/stats" && method == Method::Get {
        return Ok((200, serde_json::to_value(memory::stats(&core)?)?));
    }
    if path == "/api/core/memories" && method == Method::Get {
        let limit: usize = qget(&q, "limit").and_then(|s| s.parse().ok()).unwrap_or(50);
        let items = memory::list_memories(conn, limit)?;
        return Ok((200, json!({"ok": true, "count": items.len(), "items": items})));
    }
    if path == "/api/core/memories" && method == Method::Post {
        let body = read_json(req, false)?;
        let new: NewMemory = serde_json::from_value(body)
            .map_err(|e| CoreError::Invalid(format!("bad memory body: {e}")))?;
        let (mem, added) = memory::remember(&core, &new)?;
        let _ = audit::append_conn(conn, "core-write", json!({"ok": added, "chars": mem.content.chars().count() as i64}));
        return Ok((200, json!({"ok": true, "added": added, "memory": mem})));
    }
    if path == "/api/core/memories/batch" && method == Method::Post {
        let body = read_json(req, false)?;
        let items = body
            .get("items")
            .and_then(|v| v.as_array())
            .ok_or_else(|| CoreError::Invalid("items 必须为数组".into()))?
            .clone();
        if items.len() > 5000 {
            return Err(CoreError::Invalid("items 超过 5000 条上限".into()));
        }
        let mut added = 0usize;
        let mut updated = 0usize;
        for it in items {
            let new: NewMemory = match serde_json::from_value(it) {
                Ok(n) => n,
                Err(_) => continue,
            };
            if new.content.trim().is_empty() {
                continue;
            }
            let (_, is_new) = memory::remember(&core, &new)?;
            if is_new { added += 1 } else { updated += 1 }
        }
        let total = memory::stats(&core)?.memories;
        let _ = audit::append_conn(conn, "core-batch", json!({"added": added as i64, "updated": updated as i64}));
        return Ok((200, json!({"ok": true, "added": added, "updated": updated, "total": total})));
    }
    if path == "/api/core/memories/delete" && method == Method::Post {
        let body = read_json(req, false)?;
        let id = body.get("id").and_then(|v| v.as_str()).unwrap_or("");
        let removed = memory::forget(conn, id)?;
        return match removed {
            Some(m) => {
                let _ = audit::append_conn(conn, "core-forget", json!({"chars": m.content.chars().count() as i64}));
                Ok((200, json!({"ok": true, "id": id})))
            }
            None => Ok((404, json!({"ok": false, "error": "not_found"}))),
        };
    }
    if path == "/api/core/search" && method == Method::Get {
        let query = qget(&q, "q").unwrap_or("").to_string();
        let k: usize = qget(&q, "k").and_then(|s| s.parse().ok()).unwrap_or(8);
        let hits = memory::search(conn, &query, k)?;
        return Ok((200, json!({"ok": true, "query": query, "count": hits.len(), "hits": hits})));
    }
    if path == "/api/core/import-pack" && method == Method::Post {
        let body = read_json(req, false)?;
        let pass = body.get("passphrase").and_then(|v| v.as_str());
        let obj = if body.get("pack").map(|v| v.is_object()).unwrap_or(false) {
            body.get("pack").unwrap()
        } else if body.get("envelope").map(|v| v.is_object()).unwrap_or(false) {
            body.get("envelope").unwrap()
        } else if body.get("format").is_some() {
            &body
        } else {
            return Err(CoreError::Invalid("需要 pack 或 envelope".into()));
        };
        let stats = pack::import_pack_or_envelope(&core, obj, pass, "http")?;
        return Ok((200, serde_json::to_value(stats)?));
    }
    if path == "/api/core/export-pack" && method == Method::Post {
        let body = read_json(req, true)?;
        let lang = body.get("lang").and_then(|v| v.as_str()).unwrap_or("zh-CN");
        let p = pack::export_pack(&core, lang)?;
        let pass = body.get("passphrase").and_then(|v| v.as_str()).map(|s| s.trim()).unwrap_or("");
        let root = p["manifest"]["merkleRoot"].as_str().unwrap_or("").to_string();
        if pass.is_empty() {
            let _ = audit::append_conn(conn, "pack-export", json!({"enc": false}));
            return Ok((200, json!({"ok": true, "encrypted": false, "pack": p})));
        }
        let kdf = body.get("kdf").and_then(|v| v.as_str()).unwrap_or("pbkdf2");
        let cipher = body.get("cipher").and_then(|v| v.as_str()).unwrap_or("aes-256-gcm");
        let mut o = EncryptOpts::default();
        o.kdf = Kdf::parse(kdf)?;
        o.cipher = Cipher::parse(cipher)?;
        let env = pack::encrypt_pack(&p, pass, &o)?;
        let _ = audit::append_conn(conn, "pack-export", json!({"enc": true, "root": root.chars().take(16).collect::<String>(), "cipher": o.cipher.name()}));
        return Ok((200, json!({"ok": true, "encrypted": true, "kdf": o.kdf.name(), "cipher": o.cipher.name(), "envelope": env})));
    }
    if path == "/api/core/audit/verify" && method == Method::Get {
        let include = qget(&q, "entries").map(|v| v == "1" || v == "true").unwrap_or(false);
        let v = audit::verify_db(&core, include)?;
        return Ok((200, serde_json::to_value(v)?));
    }
    if path == "/api/core/audit/append" && method == Method::Post {
        let body = read_json(req, false)?;
        let kind = body.get("kind").and_then(|v| v.as_str()).unwrap_or("event");
        let meta = body.get("meta").cloned().unwrap_or(json!({}));
        let e = audit::append_conn(conn, kind, meta)?;
        return Ok((200, json!({"ok": true, "entry": e})));
    }
    if path == "/api/core/audit/sign" && method == Method::Post {
        let cp = audit::sign_checkpoint(&core, &core.identity_path())?;
        return Ok((200, serde_json::to_value(cp)?));
    }
    if path == "/api/core/passkey/challenge" && method == Method::Post {
        let ch = passkey::new_challenge(conn)?;
        return Ok((200, ch));
    }
    if path == "/api/core/passkey/register" && method == Method::Post {
        let body = read_json(req, false)?;
        let id = body.get("id").and_then(|v| v.as_str()).unwrap_or("");
        let rp = body.get("rpId").and_then(|v| v.as_str()).unwrap_or("");
        let name = body.get("name").and_then(|v| v.as_str()).unwrap_or("");
        let att_s = body
            .get("attestationObject")
            .or_else(|| body.get("attestation_object"))
            .and_then(|v| v.as_str());
        if let Some(att_s) = att_s {
            // 完整注册：验证 attestation（packed/fido-u2f/none）+ clientData + 挑战
            let client_s = body
                .get("clientDataJSON")
                .or_else(|| body.get("client_data"))
                .and_then(|v| v.as_str())
                .unwrap_or("");
            let challenge = body.get("challenge").and_then(|v| v.as_str()).unwrap_or("");
            let origin = body.get("origin").and_then(|v| v.as_str());
            let att = decode_flexible_b64(att_s)?;
            let client = decode_flexible_b64(client_s)?;
            let roots = passkey::trust_roots_from_env();
            let expected = opts.rp_origin.as_deref().or(origin);
            let r = passkey::register_with_attestation(conn, id, &att, &client, challenge, rp, name, expected, &roots)?;
            let att_meta = r.get("attestation").cloned().unwrap_or(json!({}));
            let _ = audit::append_conn(
                conn,
                "passkey-register",
                json!({
                    "att": true,
                    "format": att_meta.get("format"),
                    "trusted": att_meta.get("trusted"),
                    "trustedByMds": att_meta.get("trustedByMds"),
                    "revocation": att_meta.pointer("/revocation/status"),
                }),
            );
            return Ok((200, r));
        }
        let cose_s = body.get("cose").and_then(|v| v.as_str()).unwrap_or("");
        let cose = decode_flexible_b64(cose_s)?;
        let r = passkey::register(conn, id, &cose, rp, name)?;
        return Ok((200, r));
    }
    if path == "/api/core/passkey/list" && method == Method::Get {
        let items = passkey::list(conn)?;
        return Ok((200, json!({"ok": true, "count": items.len(), "items": items})));
    }
    if path == "/api/core/passkey/verify" && method == Method::Post {
        let body = read_json(req, false)?;
        let input: AssertionInput = serde_json::from_value(body.clone())
            .map_err(|e| CoreError::Invalid(format!("bad assertion: {e}")))?;
        if !passkey::consume_challenge(conn, &input.challenge)? {
            return Err(CoreError::Invalid("challenge-invalid-or-expired".into()));
        }
        let expected = opts.rp_origin.as_deref().or(input.origin.as_deref());
        let r = passkey::verify_assertion(conn, &input, expected)?;
        let _ = audit::append_conn(conn, "passkey-verify", json!({"ok": true}));
        return Ok((200, serde_json::to_value(r)?));
    }
    if path == "/api/core/hardware/status" && method == Method::Get {
        return Ok((200, json!({"ok": true, "hardware": crate::hardware::status()})));
    }
    if path == "/api/core/hardware/sign" && method == Method::Post {
        let body = read_json(req, false)?;
        let message = body.get("message").and_then(|v| v.as_str()).unwrap_or("");
        if message.is_empty() {
            return Err(CoreError::Invalid("message 必填".into()));
        }
        let out = crate::hardware::sign_message(message.as_bytes())?;
        return Ok((200, out));
    }
    if path == "/api/core/hardware/selftest" && method == Method::Post {
        return Ok((200, crate::hardware::selftest()?));
    }
    if path == "/api/core/vault/status" && method == Method::Get {
        let st = vault::status(conn)?;
        return Ok((200, st));
    }
    Ok((404, json!({"ok": false, "error": "not_found", "path": path})))
}

pub fn serve(opts: ServerOpts) -> Result<()> {
    let addr = format!("{}:{}", opts.bind, opts.port);
    let server = Server::http(&addr)
        .map_err(|e| CoreError::Invalid(format!("无法监听 {addr}: {e}")))?;
    // 启动即建库校验，避免服务起来了但库不可用
    let core = Core::open(&opts.db_path)?;
    let _ = memory::stats(&core)?;
    println!(
        "agi-core {} listening on http://{} (db={}, wal={})",
        env!("CARGO_PKG_VERSION"),
        addr,
        opts.db_path.display(),
        core.journal_mode().unwrap_or_else(|_| "?".into())
    );
    for mut request in server.incoming_requests() {
        let resp = match handle(&opts, &mut request) {
            Ok((status, val)) => json_response(status, &val),
            Err(e) => json_response(
                err_status(&e),
                &json!({"ok": false, "error": e.to_string()}),
            ),
        };
        let _ = request.respond(resp);
    }
    Ok(())
}

#[allow(dead_code)]
pub fn default_rp_origin() -> Option<String> {
    std::env::var("AGI_CORE_RP_ORIGIN").ok().filter(|s| !s.trim().is_empty())
}

#[allow(dead_code)]
fn _crypto_b64() -> String {
    crypto::b64_encode(b"x")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn query_parsing() {
        let (p, q) = parse_query("/api/core/search?q=%E5%92%96%E5%95%A1&k=5");
        assert_eq!(p, "/api/core/search");
        assert_eq!(qget(&q, "q"), Some("咖啡"));
        assert_eq!(qget(&q, "k"), Some("5"));
    }
}

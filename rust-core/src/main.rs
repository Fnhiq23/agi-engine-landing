use agi_core::audit;
use agi_core::crypto::{Cipher, EncryptOpts, Kdf};
use agi_core::db::{default_db_path, Core};
use agi_core::http::{self, ServerOpts};
use agi_core::hardware;
use agi_core::identity::DeviceIdentity;
use agi_core::memory::{self, NewMemory};
use agi_core::pack;
use agi_core::passkey::{self, AssertionInput};
use agi_core::vault;
use base64::engine::general_purpose::{STANDARD as B64, URL_SAFE_NO_PAD as B64URL};
use base64::Engine;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;
use std::process::ExitCode;

const USAGE: &str = r#"agi-core —— AGI Engine 端侧记忆核心（Rust）

用法: agi-core [--db <path>] <command> [args]

存储与检索:
  init                             初始化/检查本地库（SQLCipher 全库加密 + WAL/FTS5/sqlite-vec）
  stats                            端侧库统计（模式/版本/计数/体积）
  remember <content> [--tags a,b] [--category c] [--source s] [--id id] [--confidence 0.8]
  list [--limit 50]
  search <query> [--k 8]           混合检索：FTS5(bm25) + sqlite-vec(bge 语义 kNN) RRF
  forget <id>                      软删除（保留占位防复活，移除索引）

Memory Pack v2（与前端 window.MemoryPackV2 互通）:
  pack verify <file>
  pack export <out.json> [--passphrase P] [--kdf pbkdf2|argon2id] [--lang zh-CN]
  pack import <file> [--passphrase P]
  pack encrypt <in.json> <out.json> --passphrase P [--kdf pbkdf2|argon2id]
  pack decrypt <in.json> <out.json> --passphrase P

审计链:
  audit verify [--file audit.jsonl] [--entries]
  audit append <kind> [--meta '{"chars":1}']
  audit sign                       生成 Ed25519 设备签名检查点

本地加密金库（Argon2id 包裹主密钥 + AES-256-GCM）:
  vault init --passphrase P [--force]
  vault put <name> <value> --passphrase P
  vault get <name> --passphrase P
  vault rm <name> --passphrase P
  vault status

Passkey（WebAuthn ES256 验签 + attestation 验证）:
  passkey challenge
  passkey register <cred_id> --cose <b64|@file> --rp-id <rp_id> [--name n]          （仅公钥，兼容旧客户端）
  passkey register <cred_id> --attestation <b64|@file> --client-data <b64|@file> --challenge C \
      --rp-id <rp_id> [--name n] [--origin URL]                                      （完整注册，验证 packed/fido-u2f/none）
  passkey list
  passkey verify <cred_id> --challenge C --client-data B64 --auth-data B64 --sig B64 [--origin URL]
  passkey selftest                 全链路自测：packed/TPM/android-key/Apple attestation + OCSP/CRL + FIDO MDS

硬件根信任（TPM 2.0，Linux）:
  hardware status                  探测 TPM 并显示派生公钥
  hardware sign <message>          TPM 内 ECDSA P-256 签名
  hardware selftest                真实签名/验签/篡改拒绝/密钥稳定性自测

本机侧车服务:
  serve [--port 8791] [--bind 127.0.0.1] [--rp-origin URL]

全局: --db <path>（默认 $AGI_CORE_DB 或 ~/.agi-engine/core.db）；口令也可用 $AGI_CORE_PASSPHRASE。
"#;

struct Parsed {
    pos: Vec<String>,
    flags: HashMap<String, String>,
}

impl Parsed {
    fn flag(&self, k: &str) -> Option<&str> {
        self.flags.get(k).map(|s| s.as_str())
    }
    fn has(&self, k: &str) -> bool {
        self.flags.contains_key(k)
    }
    fn passphrase(&self) -> String {
        self.flag("passphrase")
            .map(|s| s.to_string())
            .or_else(|| std::env::var("AGI_CORE_PASSPHRASE").ok())
            .unwrap_or_default()
    }
}

fn parse_args(args: &[String]) -> Parsed {
    let mut pos = Vec::new();
    let mut flags = HashMap::new();
    let mut i = 0;
    while i < args.len() {
        let a = &args[i];
        if let Some(rest) = a.strip_prefix("--") {
            if let Some((k, v)) = rest.split_once('=') {
                flags.insert(k.to_string(), v.to_string());
                i += 1;
                continue;
            }
            let k = rest.to_string();
            let next_flag = args.get(i + 1).map(|x| x.starts_with("--")).unwrap_or(true);
            if next_flag {
                flags.insert(k, "true".into());
                i += 1;
            } else {
                flags.insert(k, args[i + 1].clone());
                i += 2;
            }
        } else {
            pos.push(a.clone());
            i += 1;
        }
    }
    Parsed { pos, flags }
}

fn decode_b64_flex(s: &str) -> Vec<u8> {
    B64URL
        .decode(s.trim().trim_end_matches('='))
        .or_else(|_| B64.decode(s.trim()))
        .unwrap_or_default()
}

fn read_json_file(path: &str) -> agi_core::Result<Value> {
    let raw = fs::read_to_string(path)?;
    Ok(serde_json::from_str(&raw)?)
}

fn write_json_file(path: &str, v: &Value) -> agi_core::Result<()> {
    if let Some(parent) = std::path::Path::new(path).parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)?;
        }
    }
    fs::write(path, format!("{}\n", serde_json::to_string_pretty(v)?))?;
    Ok(())
}

fn run(args: Vec<String>) -> agi_core::Result<Value> {
    // 先抽取全局 --db
    let mut db: Option<String> = None;
    let mut rest: Vec<String> = Vec::new();
    let mut i = 0;
    while i < args.len() {
        if args[i] == "--db" {
            if i + 1 >= args.len() {
                return Err(agi_core::error::CoreError::Invalid("--db 缺少路径".into()));
            }
            db = Some(args[i + 1].clone());
            i += 2;
            continue;
        }
        rest.push(args[i].clone());
        i += 1;
    }
    if rest.is_empty() || rest[0] == "-h" || rest[0] == "--help" || rest[0] == "help" {
        return Ok(json!({"ok": true, "usage": USAGE}));
    }
    let db_path = db.map(PathBuf::from).unwrap_or_else(default_db_path);
    let cmd = rest[0].as_str();
    let parsed = parse_args(&rest[1..]);
    let p = &parsed;

    if cmd == "version" {
        return Ok(json!({
            "ok": true, "name": "agi-core", "version": agi_core::CORE_VERSION,
            "protocol": "agi-core/1"
        }));
    }

    let core = Core::open(&db_path)?;

    match cmd {
        "init" => {
            let stats = memory::stats(&core)?;
            Ok(json!({
                "ok": true, "db": core.path.display().to_string(), "stats": stats,
                "capabilities": {
                    "wal": true, "fts5": stats.fts5, "sqliteVec": true,
                    "sqlcipher": stats.encrypted, "neuralEmbedding": stats.embedding.starts_with("neural"),
                    "argon2id": true, "passkeyEs256": true, "passkeyAttestation": true,
                    "hardwareKey": hardware::status()["available"] == true,
                    "memoryPack": pack::PACK_FORMAT
                }
            }))
        }
        "stats" => Ok(serde_json::to_value(memory::stats(&core)?)?),
        "remember" => {
            let content = p.pos.first().cloned().unwrap_or_default();
            let tags = p
                .flag("tags")
                .map(|s| s.split(',').map(|x| x.trim().to_string()).filter(|x| !x.is_empty()).collect())
                .unwrap_or_default();
            let new = NewMemory {
                id: p.flag("id").map(String::from),
                content,
                tags,
                category: p.flag("category").map(String::from),
                kind: p.flag("kind").map(String::from),
                source: p.flag("source").map(String::from),
                confidence: p.flag("confidence").and_then(|s| s.parse::<f64>().ok()),
                created_at: None,
                occurred_at: None,
                taint_level: None,
                sensitivity: None,
            };
            let (mem, added) = memory::remember(&core, &new)?;
            Ok(json!({"ok": true, "added": added, "memory": mem}))
        }
        "list" => {
            let limit: usize = p.flag("limit").and_then(|s| s.parse().ok()).unwrap_or(50);
            let items = memory::list_memories(&core.conn, limit)?;
            Ok(json!({"ok": true, "count": items.len(), "items": items}))
        }
        "search" => {
            let q = p.pos.first().cloned().unwrap_or_default();
            let k: usize = p.flag("k").and_then(|s| s.parse().ok()).unwrap_or(8);
            let hits = memory::search(&core.conn, &q, k)?;
            Ok(json!({"ok": true, "query": q, "count": hits.len(), "hits": hits}))
        }
        "forget" => {
            let id = p.pos.first().cloned().unwrap_or_default();
            let removed = memory::forget(&core.conn, &id)?;
            Ok(json!({"ok": removed.is_some(), "id": id}))
        }
        "pack" => {
            let sub = p.pos.first().map(|s| s.as_str()).unwrap_or("");
            let pass = p.passphrase();
            match sub {
                "verify" => {
                    let file = p.pos.get(1).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少文件".into()))?;
                    let v = read_json_file(file)?;
                    if v.get("format").and_then(|x| x.as_str()) == Some(pack::PACK_ENC_FORMAT) {
                        let inner = pack::decrypt_pack(&v, &pass)?;
                        let vr = pack::verify_pack(&inner);
                        Ok(json!({"ok": vr.ok, "encrypted": true, "verify": vr}))
                    } else {
                        let vr = pack::verify_pack(&v);
                        Ok(json!({"ok": vr.ok, "encrypted": false, "verify": vr}))
                    }
                }
                "export" => {
                    let out = p.pos.get(1).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少输出路径".into()))?;
                    let lang = p.flag("lang").unwrap_or("zh-CN");
                    let mut pack = pack::export_pack(&core, lang)?;
                    let root = pack["manifest"]["merkleRoot"].as_str().unwrap_or("").to_string();
                    let counts = pack["manifest"]["counts"].clone();
                    let mut encrypted = false;
                    let mut kdf_name = String::new();
                    let mut cipher_name = String::new();
                    if !pass.trim().is_empty() {
                        let kdf = Kdf::parse(p.flag("kdf").unwrap_or("pbkdf2"))?;
                        let cipher = Cipher::parse(p.flag("cipher").unwrap_or("aes-256-gcm"))?;
                        let mut o = EncryptOpts::default();
                        o.kdf = kdf;
                        o.cipher = cipher;
                        pack = pack::encrypt_pack(&pack, &pass, &o)?;
                        encrypted = true;
                        kdf_name = kdf.name().to_string();
                        cipher_name = cipher.name().to_string();
                    }
                    write_json_file(out, &pack)?;
                    Ok(json!({"ok": true, "out": out, "encrypted": encrypted, "kdf": kdf_name, "cipher": cipher_name, "root": root, "counts": counts}))
                }
                "import" => {
                    let file = p.pos.get(1).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少文件".into()))?;
                    let v = read_json_file(file)?;
                    let stats = pack::import_pack_or_envelope(&core, &v, Some(&pass), "cli")?;
                    Ok(serde_json::to_value(stats)?)
                }
                "encrypt" => {
                    let inp = p.pos.get(1).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少输入文件".into()))?;
                    let outp = p.pos.get(2).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少输出文件".into()))?;
                    let v = read_json_file(inp)?;
                    let kdf = Kdf::parse(p.flag("kdf").unwrap_or("pbkdf2"))?;
                    let cipher = Cipher::parse(p.flag("cipher").unwrap_or("aes-256-gcm"))?;
                    let mut o = EncryptOpts::default();
                    o.kdf = kdf;
                    o.cipher = cipher;
                    let env = pack::encrypt_pack(&v, &pass, &o)?;
                    write_json_file(outp, &env)?;
                    Ok(json!({"ok": true, "out": outp, "kdf": o.kdf.name(), "cipher": o.cipher.name(), "format": pack::PACK_ENC_FORMAT}))
                }
                "decrypt" => {
                    let inp = p.pos.get(1).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少输入文件".into()))?;
                    let outp = p.pos.get(2).ok_or_else(|| agi_core::error::CoreError::Invalid("缺少输出文件".into()))?;
                    let env = read_json_file(inp)?;
                    let pack = pack::decrypt_pack(&env, &pass)?;
                    write_json_file(outp, &pack)?;
                    let root = pack["manifest"]["merkleRoot"].as_str().unwrap_or("");
                    Ok(json!({"ok": true, "out": outp, "root": root}))
                }
                other => Err(agi_core::error::CoreError::Invalid(format!("未知 pack 子命令: {other}"))),
            }
        }
        "audit" => {
            let sub = p.pos.first().map(|s| s.as_str()).unwrap_or("");
            match sub {
                "verify" => {
                    if let Some(file) = p.flag("file") {
                        let v = audit::verify_jsonl(std::path::Path::new(file))?;
                        Ok(serde_json::to_value(v)?)
                    } else {
                        let v = audit::verify_db(&core, p.has("entries"))?;
                        Ok(serde_json::to_value(v)?)
                    }
                }
                "append" => {
                    let kind = p.pos.get(1).map(|s| s.as_str()).unwrap_or("event");
                    let meta: Value = p
                        .flag("meta")
                        .map(|s| serde_json::from_str(s).unwrap_or_else(|_| json!({})))
                        .unwrap_or_else(|| json!({}));
                    let e = audit::append_conn(&core.conn, kind, meta)?;
                    Ok(json!({"ok": true, "entry": e}))
                }
                "sign" => {
                    let cp = audit::sign_checkpoint(&core, &core.identity_path())?;
                    let valid = audit::verify_checkpoint(&cp);
                    let mut out = serde_json::to_value(cp)?;
                    out["checkpointVerified"] = json!(valid);
                    Ok(out)
                }
                other => Err(agi_core::error::CoreError::Invalid(format!("未知 audit 子命令: {other}"))),
            }
        }
        "vault" => {
            let sub = p.pos.first().map(|s| s.as_str()).unwrap_or("");
            let pass = p.passphrase();
            match sub {
                "init" => vault::init(&core.conn, &pass, p.has("force")),
                "put" => {
                    let name = p.pos.get(1).cloned().unwrap_or_default();
                    let value = p.pos.get(2).cloned().unwrap_or_default();
                    vault::put(&core.conn, &pass, &name, &value)
                }
                "get" => {
                    let name = p.pos.get(1).cloned().unwrap_or_default();
                    vault::get(&core.conn, &pass, &name)
                }
                "rm" => {
                    let name = p.pos.get(1).cloned().unwrap_or_default();
                    vault::remove(&core.conn, &pass, &name)
                }
                "status" => vault::status(&core.conn),
                other => Err(agi_core::error::CoreError::Invalid(format!("未知 vault 子命令: {other}"))),
            }
        }
        "passkey" => {
            let sub = p.pos.first().map(|s| s.as_str()).unwrap_or("");
            match sub {
                "challenge" => passkey::new_challenge(&core.conn),
                "register" => {
                    let id = p.pos.get(1).cloned().unwrap_or_default();
                    let rp = p.flag("rp-id").unwrap_or("");
                    let name = p.flag("name").unwrap_or("");
                    let read_arg = |v: &str| -> agi_core::Result<Vec<u8>> {
                        if let Some(path) = v.strip_prefix('@') {
                            Ok(fs::read(path)?)
                        } else {
                            Ok(decode_b64_flex(v))
                        }
                    };
                    if let Some(att_s) = p.flag("attestation") {
                        let att = read_arg(att_s)?;
                        let client = read_arg(p.flag("client-data").unwrap_or(""))?;
                        let challenge = p.flag("challenge").unwrap_or("");
                        let origin = p.flag("origin");
                        let roots = passkey::trust_roots_from_env();
                        passkey::register_with_attestation(
                            &core.conn, &id, &att, &client, challenge, rp, name,
                            origin.or(p.flag("rp-origin")), &roots,
                        )
                    } else {
                        let cose = read_arg(p.flag("cose").unwrap_or(""))?;
                        passkey::register(&core.conn, &id, &cose, rp, name)
                    }
                }
                "list" => {
                    let items = passkey::list(&core.conn)?;
                    Ok(json!({"ok": true, "count": items.len(), "items": items}))
                }
                "verify" => {
                    let id = p.pos.get(1).cloned().unwrap_or_default();
                    let input = AssertionInput {
                        id,
                        challenge: p.flag("challenge").unwrap_or("").to_string(),
                        client_data: p.flag("client-data").unwrap_or("").to_string(),
                        auth_data: p.flag("auth-data").unwrap_or("").to_string(),
                        sig: p.flag("sig").unwrap_or("").to_string(),
                        origin: p.flag("origin").map(String::from),
                    };
                    let expected = p.flag("origin");
                    let r = passkey::verify_assertion(&core.conn, &input, expected)?;
                    Ok(serde_json::to_value(r)?)
                }
                "selftest" => passkey::selftest(),
                other => Err(agi_core::error::CoreError::Invalid(format!("未知 passkey 子命令: {other}"))),
            }
        }
        "hardware" => {
            let sub = p.pos.first().map(|s| s.as_str()).unwrap_or("status");
            match sub {
                "status" => Ok(json!({"ok": true, "hardware": hardware::status()})),
                "sign" => {
                    let msg = p.pos.get(1).cloned().unwrap_or_default();
                    hardware::sign_message(msg.as_bytes())
                }
                "selftest" => hardware::selftest(),
                other => Err(agi_core::error::CoreError::Invalid(format!("未知 hardware 子命令: {other}"))),
            }
        }
        "serve" => {
            let port: u16 = p.flag("port").and_then(|s| s.parse().ok()).unwrap_or(8791);
            let bind = p.flag("bind").unwrap_or("127.0.0.1").to_string();
            let rp_origin = p.flag("rp-origin").map(String::from).or_else(http::default_rp_origin);
            let id = DeviceIdentity::load_or_create(&core.identity_path())?;
            drop(core);
            eprintln!("agi-core device pubkey: {}", id.pub_hex);
            http::serve(ServerOpts { db_path, bind, port, rp_origin })?;
            Ok(json!({"ok": true}))
        }
        other => Err(agi_core::error::CoreError::Invalid(format!("未知命令: {other}"))),
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match run(args) {
        Ok(v) => {
            if let Some(u) = v.get("usage").and_then(|x| x.as_str()) {
                if v.get("ok").and_then(|x| x.as_bool()).unwrap_or(false) && args_like_help() {
                    println!("{u}");
                }
            }
            if !args_like_help() {
                println!("{}", serde_json::to_string(&v).unwrap_or_else(|_| "{}".into()));
            }
            if v.get("ok").and_then(|x| x.as_bool()) == Some(false) {
                ExitCode::FAILURE
            } else {
                ExitCode::SUCCESS
            }
        }
        Err(e) => {
            println!("{}", json!({"ok": false, "error": e.to_string()}));
            ExitCode::FAILURE
        }
    }
}

fn args_like_help() -> bool {
    let args: Vec<String> = std::env::args().skip(1).collect();
    args.is_empty() || args.iter().any(|a| a == "-h" || a == "--help" || a == "help")
}

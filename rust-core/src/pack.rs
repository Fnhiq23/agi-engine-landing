//! Memory Pack v2：与前端 `window.MemoryPackV2` 完全同构的规范化 JSON / 叶子哈希 / Merkle 根 / 校验，
//! 以及明文包、密文包的导出/导入/合并（跨端互通由 e2e 双端验证）。

use crate::audit;
use crate::crypto::{self, EncryptOpts};
use crate::db::Core;
use crate::error::{CoreError, Result};
use crate::memory::{
    insert_if_absent, now_iso, now_ms, sha256_hex, truncate_chars, Memory, NewMemory,
};
use crate::text::embed;
use rusqlite::{params, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};

pub const PACK_FORMAT: &str = "memory-pack/2";
pub const PACK_ENC_FORMAT: &str = "memory-pack/2-enc";

/// 稳定序列化：对象键按字典序递归排序，数组保序；与前端 `cstr`/`ctxCanonical` 逐字节对齐。
pub fn canonical_json(v: &Value) -> String {
    match v {
        Value::Null => "null".into(),
        Value::Bool(b) => if *b { "true".into() } else { "false".into() },
        Value::Number(n) => js_number(n),
        Value::String(s) => serde_json::to_string(s).unwrap_or_else(|_| "\"\"".into()),
        Value::Array(arr) => format!(
            "[{}]",
            arr.iter().map(canonical_json).collect::<Vec<_>>().join(",")
        ),
        Value::Object(map) => {
            let mut keys: Vec<&String> = map.keys().collect();
            keys.sort();
            let parts: Vec<String> = keys
                .iter()
                .map(|k| {
                    format!(
                        "{}:{}",
                        serde_json::to_string(k).unwrap_or_else(|_| "\"\"".into()),
                        canonical_json(&map[*k])
                    )
                })
                .collect();
            format!("{{{}}}", parts.join(","))
        }
    }
}

fn js_number(n: &serde_json::Number) -> String {
    if let Some(i) = n.as_i64() {
        return i.to_string();
    }
    if let Some(u) = n.as_u64() {
        return u.to_string();
    }
    let f = n.as_f64().unwrap_or(0.0);
    if f.fract() == 0.0 && f.abs() < 9.0e15 {
        return format!("{:.0}", f);
    }
    f.to_string()
}

pub fn leaf_hash(unit: &Value) -> String {
    sha256_hex(&canonical_json(unit))
}

pub fn merkle_root(leaves: &[String]) -> String {
    if leaves.is_empty() {
        return sha256_hex("");
    }
    let mut level: Vec<String> = leaves.to_vec();
    while level.len() > 1 {
        let mut next = Vec::with_capacity(level.len().div_ceil(2));
        let mut i = 0;
        while i < level.len() {
            let a = &level[i];
            let b = if i + 1 < level.len() { &level[i + 1] } else { &level[i] };
            next.push(sha256_hex(&format!("{a}|{b}")));
            i += 2;
        }
        level = next;
    }
    level[0].clone()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackVerify {
    pub ok: bool,
    pub reason: String,
    pub counts: Counts,
    #[serde(skip_serializing_if = "String::is_empty")]
    pub root: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Counts {
    pub semantic: usize,
    pub episodic: usize,
    pub procedural: usize,
}

fn arr_items<'a>(pack: &'a Value, key: &str) -> &'a [Value] {
    pack.get(key)
        .and_then(|x| x.get("items"))
        .and_then(|x| x.as_array())
        .map(|v| v.as_slice())
        .unwrap_or(&[])
}

pub fn verify_pack(pack: &Value) -> PackVerify {
    let mut out = PackVerify {
        ok: false,
        reason: String::new(),
        counts: Counts::default(),
        root: String::new(),
    };
    if pack.get("format").and_then(|v| v.as_str()) != Some(PACK_FORMAT) {
        out.reason = "格式不匹配".into();
        return out;
    }
    let Some(mf) = pack.get("manifest").and_then(|v| v.as_object()) else {
        out.reason = "缺少 manifest".into();
        return out;
    };
    let sem = arr_items(pack, "semantic");
    let epi = arr_items(pack, "episodic");
    let pro = arr_items(pack, "procedural");
    if let Some(counts) = mf.get("counts").and_then(|v| v.as_object()) {
        let check = |k: &str, actual: usize| -> Option<&'static str> {
            if let Some(n) = counts.get(k).and_then(|v| v.as_u64()) {
                if n as usize != actual {
                    return Some(match k {
                        "semantic" => "语义条目数与清单不符",
                        "episodic" => "情景条目数与清单不符",
                        _ => "程序条目数与清单不符",
                    });
                }
            }
            None
        };
        if let Some(msg) = check("semantic", sem.len()).or_else(|| check("episodic", epi.len())).or_else(|| check("procedural", pro.len())) {
            out.reason = msg.into();
            return out;
        }
    }
    let mut units: Vec<&Value> = Vec::with_capacity(sem.len() + epi.len() + pro.len());
    units.extend(sem.iter());
    units.extend(epi.iter());
    units.extend(pro.iter());
    let leaves: Vec<String> = units.iter().map(|u| leaf_hash(u)).collect();
    let root = merkle_root(&leaves);
    let declared = mf.get("merkleRoot").and_then(|v| v.as_str()).unwrap_or("");
    if declared.is_empty() || declared != root {
        out.reason = "Merkle 根不匹配（文件被改动或损坏）".into();
        return out;
    }
    if let Some(aroot) = pack.get("audit").and_then(|a| a.get("root")).and_then(|v| v.as_str()) {
        if !aroot.is_empty() && aroot != root {
            out.reason = "审计段根哈希不一致".into();
            return out;
        }
    }
    for (j, u) in sem.iter().enumerate() {
        if let Some(ch) = u.get("content_hash").and_then(|v| v.as_str()) {
            if !ch.is_empty() {
                let content = u.get("content").and_then(|v| v.as_str()).unwrap_or("");
                if sha256_hex(content) != ch {
                    out.reason = format!("第 {} 条语义记忆内容哈希不符", j + 1);
                    return out;
                }
            }
        }
    }
    out.ok = true;
    out.counts = Counts { semantic: sem.len(), episodic: epi.len(), procedural: pro.len() };
    out.root = root;
    out
}

fn top_tags(mems: &[Memory]) -> Vec<String> {
    let mut counts: std::collections::HashMap<String, usize> = std::collections::HashMap::new();
    for m in mems {
        for t in &m.tags {
            if !t.is_empty() {
                *counts.entry(t.clone()).or_insert(0) += 1;
            }
        }
    }
    let mut v: Vec<(String, usize)> = counts.into_iter().collect();
    v.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    v.into_iter().take(8).map(|(t, _)| t).collect()
}

fn top_categories(mems: &[Memory]) -> Vec<String> {
    let mut counts: std::collections::HashMap<String, usize> = std::collections::HashMap::new();
    for m in mems {
        if !m.category.is_empty() {
            *counts.entry(m.category.clone()).or_insert(0) += 1;
        }
    }
    let mut v: Vec<(String, usize)> = counts.into_iter().collect();
    v.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    v.into_iter().take(5).map(|(t, _)| t).collect()
}

/// 从端侧库构建 Memory Pack v2（只含未删除条目；授权策略不外带，与前端一致）。
pub fn export_pack(core: &Core, lang: &str) -> Result<Value> {
    let conn = &core.conn;
    let mut mstmt = conn.prepare(
        "SELECT id, content, tags, category, kind, source, created_at, occurred_at, confidence, taint_level, sensitivity, version
         FROM memories WHERE deleted = 0 ORDER BY rowid ASC",
    )?;
    let mems: Vec<Memory> = mstmt
        .query_map([], |r| {
            let tags_json: String = r.get(2)?;
            Ok(Memory {
                id: r.get(0)?,
                content: r.get(1)?,
                content_hash: String::new(),
                tags: serde_json::from_str(&tags_json).unwrap_or_default(),
                category: r.get(3)?,
                kind: r.get(4)?,
                source: r.get(5)?,
                created_at: r.get(6)?,
                occurred_at: r.get(7)?,
                confidence: r.get(8)?,
                taint_level: r.get(9)?,
                sensitivity: r.get(10)?,
                version: r.get(11)?,
                updated_at_ms: 0,
            })
        })?
        .collect::<std::result::Result<Vec<_>, _>>()?;

    let mut semantic: Vec<Value> = Vec::new();
    for m in &mems {
        semantic.push(json!({
            "id": m.id,
            "type": "semantic",
            "content": truncate_chars(&m.content, 20000),
            "content_hash": sha256_hex(&truncate_chars(&m.content, 20000)),
            "tags": m.tags,
            "category": m.category,
            "kind": m.kind,
            "created_at": m.created_at,
            "occurred_at": m.occurred_at,
            "confidence": m.confidence,
            "source_type": m.source,
            "taint_level": m.taint_level,
            "sensitivity": "private",
            "version": 1
        }));
    }

    let mut estmt = conn.prepare(
        "SELECT id, content, occurred_at, created_at, valid_to, source_type, confidence, taint_level, sensitivity, version
         FROM (SELECT rowid AS rid, * FROM episodic WHERE deleted = 0 ORDER BY rowid DESC LIMIT 300)
         ORDER BY rid ASC",
    )?;
    let episodic: Vec<Value> = estmt
        .query_map([], |r| {
            Ok(json!({
                "id": r.get::<_, String>(0)?,
                "type": "episodic",
                "content": truncate_chars(&r.get::<_, String>(1)?, 4000),
                "occurred_at": r.get::<_, String>(2)?,
                "created_at": r.get::<_, String>(3)?,
                "valid_to": r.get::<_, String>(4)?,
                "source_type": r.get::<_, String>(5)?,
                "confidence": r.get::<_, f64>(6)?,
                "taint_level": r.get::<_, i64>(7)?,
                "sensitivity": "private",
                "version": r.get::<_, i64>(9)?
            }))
        })?
        .collect::<std::result::Result<Vec<_>, _>>()?;

    let mut leaves: Vec<String> = Vec::new();
    for u in semantic.iter().chain(episodic.iter()) {
        leaves.push(leaf_hash(u));
    }
    let root = merkle_root(&leaves);
    let policy_summary = json!({
        "grantsExcluded": true,
        "taintIsolation": true,
        "exportScope": "live-only",
        "algorithm": "sha256-merkle"
    });
    let policy_hash = sha256_hex(&canonical_json(&policy_summary));
    let manifest = json!({
        "format": PACK_FORMAT,
        "version": 2,
        "exportedAt": now_iso(),
        "app": "agi-engine",
        "counts": {
            "semantic": semantic.len(),
            "episodic": episodic.len(),
            "procedural": 0,
            "leaves": leaves.len()
        },
        "hashAlg": "sha256",
        "integrity": "merkle-sha256（完整性校验，非密码学签名）",
        "policyHash": policy_hash,
        "merkleRoot": root,
        "privacy": {
            "grantsExcluded": true,
            "externalIsolation": true,
            "plaintextOnDeviceOnly": true
        }
    });
    let cats = top_categories(&mems);
    let tags = top_tags(&mems);
    let persona = format!(
        "# Persona\n\n- 名称：（未设置）\n- 语言：{}\n- 语义记忆：{} 条；情景记忆：{} 条\n- 主题分布：{}\n- 高频标签：{}\n\n## 说明\n\n暂无自我描述；本文件由端侧自动生成，可手动修改。\n",
        if lang.trim().is_empty() { "zh-CN" } else { lang },
        mems.len(),
        episodic.len(),
        if cats.is_empty() { "暂无".to_string() } else { cats.join("、") },
        if tags.is_empty() { "暂无".to_string() } else { tags.join("、") }
    );
    Ok(json!({
        "format": PACK_FORMAT,
        "manifest": manifest,
        "persona": persona,
        "semantic": { "items": semantic },
        "episodic": { "items": episodic },
        "procedural": { "items": [] },
        "audit": { "algorithm": "sha256-merkle", "leaves": leaves, "root": root },
        "grants": { "items": [], "note": "授权决策按设计保留在本机隔离区，不随记忆包外带" }
    }))
}

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct ImportStats {
    pub ok: bool,
    pub root: String,
    pub semantic: usize,
    pub episodic: usize,
    pub added_semantic: usize,
    pub added_episodic: usize,
    pub skipped_semantic: usize,
    pub skipped_episodic: usize,
    #[serde(skip_serializing_if = "String::is_empty")]
    pub source: String,
}

fn str_field(v: &Value, k: &str) -> String {
    v.get(k).and_then(|x| x.as_str()).unwrap_or("").to_string()
}

/// 导入校验通过后的记忆包：先按 id 去重写入（不覆盖本机已有），再记录导入日志与审计。
pub fn import_pack(core: &Core, pack: &Value, source: &str) -> Result<ImportStats> {
    let v = verify_pack(pack);
    if !v.ok {
        return Err(CoreError::Invalid(format!("integrity:{}", v.reason)));
    }
    let sem = arr_items(pack, "semantic");
    let epi = arr_items(pack, "episodic");
    let tx = core.conn.unchecked_transaction()?;
    let mut st = ImportStats {
        ok: true,
        root: v.root.clone(),
        semantic: sem.len(),
        episodic: epi.len(),
        source: source.to_string(),
        ..Default::default()
    };
    for u in sem {
        if u.get("deleted").and_then(|d| d.as_bool()).unwrap_or(false) {
            st.skipped_semantic += 1;
            continue;
        }
        let content = truncate_chars(&str_field(u, "content"), 20000);
        if content.trim().is_empty() {
            st.skipped_semantic += 1;
            continue;
        }
        let id = str_field(u, "id");
        let id = if id.is_empty() { format!("pack_{}", sha256_hex(&content)[..12].to_string()) } else { id };
        let created = {
            let c = str_field(u, "created_at");
            if c.is_empty() { str_field(u, "occurred_at") } else { c }
        };
        let tags: Vec<String> = u
            .get("tags")
            .and_then(|t| t.as_array())
            .map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect())
            .unwrap_or_default();
        let mem = Memory {
            id: crate::memory::sanitize_id(&id),
            content: content.clone(),
            content_hash: sha256_hex(&content),
            tags,
            category: truncate_chars(&str_field(u, "category"), 40),
            kind: truncate_chars(&if str_field(u, "kind").is_empty() { "text".into() } else { str_field(u, "kind") }, 20),
            source: {
                let s = str_field(u, "source_type");
                if s.is_empty() { "import".into() } else { s }
            },
            created_at: if created.is_empty() { now_iso() } else { created },
            occurred_at: if str_field(u, "occurred_at").is_empty() { now_iso() } else { str_field(u, "occurred_at") },
            confidence: u.get("confidence").and_then(|x| x.as_f64()).unwrap_or(0.8).clamp(0.0, 1.0),
            taint_level: u.get("taint_level").and_then(|x| x.as_i64()).unwrap_or(1).max(1),
            sensitivity: "private".into(),
            version: u.get("version").and_then(|x| x.as_i64()).unwrap_or(1),
            updated_at_ms: now_ms(),
        };
        if mem.id.is_empty() {
            st.skipped_semantic += 1;
            continue;
        }
        if insert_if_absent(&tx, &mem)? {
            st.added_semantic += 1;
        } else {
            st.skipped_semantic += 1;
        }
    }
    for u in epi {
        if u.get("deleted").and_then(|d| d.as_bool()).unwrap_or(false) {
            st.skipped_episodic += 1;
            continue;
        }
        let content = truncate_chars(&str_field(u, "content"), 4000);
        let id = crate::memory::sanitize_id(&str_field(u, "id"));
        if id.is_empty() || content.trim().is_empty() {
            st.skipped_episodic += 1;
            continue;
        }
        let existed: Option<i64> = tx
            .query_row("SELECT 1 FROM episodic WHERE id = ?1", [&id], |r| r.get(0))
            .optional()?;
        if existed.is_some() {
            st.skipped_episodic += 1;
            continue;
        }
        tx.execute(
            "INSERT INTO episodic(id, content, occurred_at, created_at, valid_to, source_type, confidence, taint_level, sensitivity, version, deleted, updated_at_ms)
             VALUES (?1,?2,?3,?4,?5,?6,?7,?8,'private',?9,0,?10)",
            params![
                id,
                content,
                str_field(u, "occurred_at"),
                str_field(u, "created_at"),
                str_field(u, "valid_to"),
                if str_field(u, "source_type").is_empty() { "pack".into() } else { str_field(u, "source_type") },
                u.get("confidence").and_then(|x| x.as_f64()).unwrap_or(0.7),
                u.get("taint_level").and_then(|x| x.as_i64()).unwrap_or(1).max(1),
                u.get("version").and_then(|x| x.as_i64()).unwrap_or(1),
                now_ms()
            ],
        )?;
        st.added_episodic += 1;
    }
    tx.execute(
        "INSERT INTO pack_imports(ts, root, semantic, episodic, added_semantic, added_episodic, source)
         VALUES (?1,?2,?3,?4,?5,?6,?7)",
        params![
            now_ms(),
            st.root,
            st.semantic as i64,
            st.episodic as i64,
            st.added_semantic as i64,
            st.added_episodic as i64,
            if source.is_empty() { "file" } else { source }
        ],
    )?;
    audit::append_conn(
        &tx,
        "pack-import",
        json!({
            "root": st.root.chars().take(16).collect::<String>(),
            "sem": st.added_semantic as i64,
            "epi": st.added_episodic as i64,
            "src": if source.is_empty() { "file" } else { source },
        }),
    )?;
    tx.commit()?;
    Ok(st)
}

/// 加密整包：先校验完整性，再 AES-256-GCM；外层只留清单根/计数，不含明文正文。
pub fn encrypt_pack(pack: &Value, pass: &str, opts: &EncryptOpts) -> Result<Value> {
    let v = verify_pack(pack);
    if !v.ok {
        return Err(CoreError::Invalid(format!("integrity:{}", v.reason)));
    }
    let plain = serde_json::to_vec(pack)?;
    let enc = crypto::encrypt_bytes(&plain, pass, opts)?;
    let mf = pack.get("manifest").cloned().unwrap_or(json!({}));
    let mut env = Map::new();
    env.insert("format".into(), json!(PACK_ENC_FORMAT));
    env.insert("v".into(), json!(1));
    for k in ["kdf", "alg", "iter", "m", "t", "p", "salt", "iv", "data"] {
        if let Some(val) = enc.get(k) {
            env.insert(k.into(), val.clone());
        }
    }
    env.insert(
        "manifest".into(),
        json!({
            "merkleRoot": mf.get("merkleRoot").cloned().unwrap_or(json!("")),
            "counts": mf.get("counts").cloned().unwrap_or(json!({})),
            "exportedAt": mf.get("exportedAt").cloned().unwrap_or(json!("")),
            "plaintext": false
        }),
    );
    Ok(Value::Object(env))
}

/// 解密整包：支持浏览器 PBKDF2-SHA256 旧包与端侧 Argon2id 新包；解密后重算 Merkle 并核对清单根。
pub fn decrypt_pack(env: &Value, pass: &str) -> Result<Value> {
    if env.get("format").and_then(|v| v.as_str()) != Some(PACK_ENC_FORMAT) {
        return Err(CoreError::Invalid("not-encrypted-pack".into()));
    }
    let plain = crypto::decrypt_envelope(env, pass)?;
    let pack: Value = serde_json::from_slice(&plain)
        .map_err(|_| CoreError::Crypto("decrypt-failed（明文结构损坏）".into()))?;
    let v = verify_pack(&pack);
    if !v.ok {
        return Err(CoreError::Invalid(format!("integrity:{}", v.reason)));
    }
    if let Some(declared) = env
        .get("manifest")
        .and_then(|m| m.get("merkleRoot"))
        .and_then(|x| x.as_str())
    {
        if !declared.is_empty() && declared != v.root {
            return Err(CoreError::Invalid("integrity:外层清单根与解密内容不一致".into()));
        }
    }
    Ok(pack)
}

pub fn import_pack_or_envelope(core: &Core, obj: &Value, pass: Option<&str>, source: &str) -> Result<ImportStats> {
    match obj.get("format").and_then(|v| v.as_str()) {
        Some(PACK_FORMAT) => import_pack(core, obj, source),
        Some(PACK_ENC_FORMAT) => {
            let p = pass.unwrap_or("");
            if p.trim().is_empty() {
                return Err(CoreError::Invalid("passphrase-required".into()));
            }
            let pack = decrypt_pack(obj, p)?;
            import_pack(core, &pack, source)
        }
        _ => Err(CoreError::Invalid("unsupported pack format".into())),
    }
}

pub fn new_memory_from_pack_unit(u: &Value) -> Option<NewMemory> {
    let content = str_field(u, "content");
    if content.trim().is_empty() {
        return None;
    }
    Some(NewMemory {
        id: Some(str_field(u, "id")),
        content,
        tags: u
            .get("tags")
            .and_then(|t| t.as_array())
            .map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect())
            .unwrap_or_default(),
        category: Some(str_field(u, "category")),
        kind: Some(str_field(u, "kind")),
        source: Some("import".into()),
        confidence: u.get("confidence").and_then(|x| x.as_f64()),
        created_at: Some(str_field(u, "created_at")),
        occurred_at: Some(str_field(u, "occurred_at")),
        taint_level: Some(1),
        sensitivity: Some("private".into()),
    })
}

/// 供其它模块复用的向量一致性检查（在测试/健康检查中可选调用）。
pub fn embedding_digest(text: &str) -> String {
    sha256_hex(&serde_json::to_string(&embed(text)).unwrap_or_default())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::db::Core;

    fn tmp_core(name: &str) -> Core {
        let dir = std::env::temp_dir().join(format!(
            "agi-pack-test-{}-{}",
            name,
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        Core::open(&dir.join("core.db")).unwrap()
    }

    #[test]
    fn canonical_matches_expected() {
        let v = json!({"b": 1, "a": [2, {"z": true, "c": "中文"}]});
        assert_eq!(canonical_json(&v), r#"{"a":[2,{"c":"中文","z":true}],"b":1}"#);
        assert_eq!(merkle_root(&[]), sha256_hex(""));
        let leaves = vec!["a".into(), "b".into(), "c".into()];
        let l2 = vec![sha256_hex("a|b"), sha256_hex("c|c")];
        assert_eq!(merkle_root(&leaves), merkle_root(&l2));
    }

    #[test]
    fn pack_export_verify_import_roundtrip() {
        let core = tmp_core("rt");
        crate::memory::remember(
            &core,
            &NewMemory { content: "用户喜欢手冲咖啡".into(), tags: vec!["咖啡".into()], ..Default::default() },
        )
        .unwrap();
        crate::memory::remember(
            &core,
            &NewMemory { content: "周末去爬山".into(), tags: vec!["运动".into()], ..Default::default() },
        )
        .unwrap();
        let pack = export_pack(&core, "zh-CN").unwrap();
        let v = verify_pack(&pack);
        assert!(v.ok, "{}", v.reason);
        assert_eq!(v.counts.semantic, 2);
        // 篡改正文 → 校验失败
        let mut bad = pack.clone();
        bad["semantic"]["items"][0]["content"] = json!("被改过的内容");
        assert!(!verify_pack(&bad).ok);
        // 导入新库
        let core2 = tmp_core("rt2");
        let st = import_pack(&core2, &pack, "test").unwrap();
        assert_eq!(st.added_semantic, 2);
        let hits = crate::memory::search(&core2.conn, "咖啡", 5).unwrap();
        assert_eq!(hits.len(), 1);
        // 再次导入去重
        let st2 = import_pack(&core2, &pack, "test").unwrap();
        assert_eq!(st2.added_semantic, 0);
        assert_eq!(st2.skipped_semantic, 2);
    }

    #[test]
    fn encrypted_pack_roundtrip_pbkdf2_and_argon2() {
        let core = tmp_core("enc");
        crate::memory::remember(
            &core,
            &NewMemory { content: "秘密记忆内容".into(), ..Default::default() },
        )
        .unwrap();
        let pack = export_pack(&core, "zh-CN").unwrap();
        for kdf in [crypto::Kdf::Pbkdf2, crypto::Kdf::Argon2id] {
            let mut opts = EncryptOpts::default();
            opts.kdf = kdf;
            if kdf == crypto::Kdf::Pbkdf2 {
                opts.iter = 2_000;
            } else {
                opts.m_kib = 4096;
                opts.t = 2;
            }
            let env = encrypt_pack(&pack, "pass-123", &opts).unwrap();
            assert_eq!(env["format"], PACK_ENC_FORMAT);
            assert!(env["data"].as_str().unwrap().len() > 20);
            assert!(env.get("semantic").is_none());
            let dec = decrypt_pack(&env, "pass-123").unwrap();
            assert_eq!(dec["manifest"]["merkleRoot"], pack["manifest"]["merkleRoot"]);
            assert!(decrypt_pack(&env, "wrong").is_err());
            let mut tampered = env.clone();
            let d = tampered["data"].as_str().unwrap().to_string();
            let flipped = format!("{}AAAA", &d[..d.len() - 4]);
            tampered["data"] = json!(flipped);
            assert!(decrypt_pack(&tampered, "pass-123").is_err());
        }
    }
}

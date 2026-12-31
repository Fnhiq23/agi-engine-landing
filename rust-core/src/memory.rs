//! 记忆事实源：写入/软删除、中文 FTS5 + sqlite-vec 向量混合检索（RRF 融合）。

use crate::db::Core;
use crate::error::{CoreError, Result};
use crate::text::{embed, embed_query, fts_match_expr, index_text, min_cosine, query_terms, EMBED_DIM};
use chrono::{SecondsFormat, Utc};
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::HashMap;

pub fn now_iso() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Millis, true)
}

pub fn now_ms() -> i64 {
    Utc::now().timestamp_millis()
}

pub fn sha256_hex(s: &str) -> String {
    let mut h = Sha256::new();
    h.update(s.as_bytes());
    hex::encode(h.finalize())
}

pub fn truncate_chars(s: &str, max: usize) -> String {
    s.chars().take(max).collect()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Memory {
    pub id: String,
    pub content: String,
    pub content_hash: String,
    pub tags: Vec<String>,
    pub category: String,
    pub kind: String,
    pub source: String,
    pub created_at: String,
    pub occurred_at: String,
    pub confidence: f64,
    pub taint_level: i64,
    pub sensitivity: String,
    pub version: i64,
    pub updated_at_ms: i64,
}

#[derive(Debug, Clone, Deserialize, Default)]
pub struct NewMemory {
    pub id: Option<String>,
    pub content: String,
    #[serde(default)]
    pub tags: Vec<String>,
    pub category: Option<String>,
    pub kind: Option<String>,
    pub source: Option<String>,
    pub confidence: Option<f64>,
    pub created_at: Option<String>,
    pub occurred_at: Option<String>,
    pub taint_level: Option<i64>,
    pub sensitivity: Option<String>,
}

pub fn sanitize_id(raw: &str) -> String {
    let s: String = raw
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || *c == '_' || *c == '-')
        .take(40)
        .collect();
    s
}

fn gen_id() -> String {
    format!("m_{}_{}", now_ms(), hex::encode(&crate::crypto::random_bytes(2)))
}

fn sanitize_tags(tags: &[String]) -> Vec<String> {
    let mut out = Vec::new();
    for t in tags.iter().take(8) {
        let s: String = t.trim().chars().take(40).collect();
        if !s.is_empty() {
            out.push(s);
        }
    }
    out
}

pub fn build_memory(new: &NewMemory) -> Result<Memory> {
    let content = truncate_chars(new.content.trim(), 20000);
    if content.is_empty() {
        return Err(CoreError::Invalid("content 不能为空".into()));
    }
    let id_raw = new.id.clone().unwrap_or_default();
    let id = sanitize_id(&id_raw);
    let id = if id.is_empty() { gen_id() } else { id };
    let created = new
        .created_at
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(now_iso);
    let occurred = new
        .occurred_at
        .clone()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| created.clone());
    let confidence = new.confidence.unwrap_or(0.8).clamp(0.0, 1.0);
    Ok(Memory {
        id,
        content_hash: sha256_hex(&content),
        content,
        tags: sanitize_tags(&new.tags),
        category: truncate_chars(new.category.as_deref().unwrap_or(""), 40),
        kind: truncate_chars(new.kind.as_deref().unwrap_or("text"), 20),
        source: truncate_chars(new.source.as_deref().unwrap_or("manual"), 24),
        created_at: created,
        occurred_at: occurred,
        confidence,
        taint_level: new.taint_level.unwrap_or(0),
        sensitivity: truncate_chars(new.sensitivity.as_deref().unwrap_or("private"), 20),
        version: 1,
        updated_at_ms: now_ms(),
    })
}

fn row_to_memory(row: &rusqlite::Row<'_>) -> rusqlite::Result<Memory> {
    let tags_json: String = row.get("tags")?;
    let tags: Vec<String> = serde_json::from_str(&tags_json).unwrap_or_default();
    Ok(Memory {
        id: row.get("id")?,
        content: row.get("content")?,
        content_hash: row.get("content_hash")?,
        tags,
        category: row.get("category")?,
        kind: row.get("kind")?,
        source: row.get("source")?,
        created_at: row.get("created_at")?,
        occurred_at: row.get("occurred_at")?,
        confidence: row.get("confidence")?,
        taint_level: row.get("taint_level")?,
        sensitivity: row.get("sensitivity")?,
        version: row.get("version")?,
        updated_at_ms: row.get("updated_at_ms")?,
    })
}

const SELECT_COLS: &str = "id, content, content_hash, tags, category, kind, source, created_at, occurred_at, confidence, taint_level, sensitivity, version, updated_at_ms";

pub fn get_memory(conn: &Connection, id: &str) -> Result<Option<Memory>> {
    let sql = format!("SELECT {SELECT_COLS} FROM memories WHERE id = ?1 AND deleted = 0");
    let m = conn
        .query_row(&sql, [id], row_to_memory)
        .optional()?;
    Ok(m)
}

fn exists_any(conn: &Connection, id: &str) -> Result<bool> {
    let n: i64 = conn.query_row("SELECT COUNT(*) FROM memories WHERE id = ?1", [id], |r| r.get(0))?;
    Ok(n > 0)
}

/// 刷新单条记忆的 FTS 与向量索引（先删后插，幂等）。
pub fn index_memory(conn: &Connection, id: &str) -> Result<()> {
    let sql = format!("SELECT rowid, {SELECT_COLS} FROM memories WHERE id = ?1");
    let (rowid, mem): (i64, Memory) = conn.query_row(&sql, [id], |row| {
        let rid: i64 = row.get(0)?;
        // 列偏移 1：复用 row_to_memory 需同名列，因此手工按列名读取
        let tags_json: String = row.get("tags")?;
        let tags: Vec<String> = serde_json::from_str(&tags_json).unwrap_or_default();
        Ok((
            rid,
            Memory {
                id: row.get("id")?,
                content: row.get("content")?,
                content_hash: row.get("content_hash")?,
                tags,
                category: row.get("category")?,
                kind: row.get("kind")?,
                source: row.get("source")?,
                created_at: row.get("created_at")?,
                occurred_at: row.get("occurred_at")?,
                confidence: row.get("confidence")?,
                taint_level: row.get("taint_level")?,
                sensitivity: row.get("sensitivity")?,
                version: row.get("version")?,
                updated_at_ms: row.get("updated_at_ms")?,
            },
        ))
    })?;
    conn.execute("DELETE FROM memories_fts WHERE mem_id = ?1", [&mem.id])?;
    let idx_text = index_text(&mem.content, &mem.tags, &mem.category);
    conn.execute(
        "INSERT INTO memories_fts(mem_id, search_text) VALUES (?1, ?2)",
        params![mem.id, idx_text],
    )?;
    conn.execute("DELETE FROM memories_vec WHERE rowid = ?1", [rowid])?;
    let v = embed(&format!("{} {} {}", mem.content, mem.tags.join(" "), mem.category));
    debug_assert_eq!(v.len(), EMBED_DIM);
    let v_json = serde_json::to_string(&v)?;
    conn.execute(
        "INSERT INTO memories_vec(rowid, embedding) VALUES (?1, ?2)",
        params![rowid, v_json],
    )?;
    Ok(())
}

/// 重建全部未删除记忆的向量索引（模型/维度切换后调用）。FTS 不受影响。
pub fn rebuild_vectors(conn: &Connection) -> Result<usize> {
    let mut stmt = conn.prepare("SELECT rowid, content, tags, category FROM memories WHERE deleted = 0")?;
    let rows = stmt.query_map([], |row| {
        Ok((
            row.get::<_, i64>(0)?,
            row.get::<_, String>(1)?,
            row.get::<_, String>(2)?,
            row.get::<_, String>(3)?,
        ))
    })?;
    let mut items: Vec<(i64, String, String, String)> = Vec::new();
    for r in rows {
        items.push(r?);
    }
    drop(stmt);
    // 清空向量表后再灌入，避免旧维度/旧模型向量残留
    conn.execute("DELETE FROM memories_vec", [])?;
    for (rowid, content, tags_json, category) in &items {
        let tags: Vec<String> = serde_json::from_str(tags_json).unwrap_or_default();
        let v = embed(&format!("{} {} {}", content, tags.join(" "), category));
        debug_assert_eq!(v.len(), EMBED_DIM);
        let v_json = serde_json::to_string(&v)?;
        conn.execute(
            "INSERT INTO memories_vec(rowid, embedding) VALUES (?1, ?2)",
            params![rowid, v_json],
        )?;
    }
    Ok(items.len())
}

/// 覆盖写（同 id 更新并重新索引），返回 (记录, 是否为新增)。
pub fn upsert_memory(conn: &Connection, mem: &Memory) -> Result<(Memory, bool)> {
    let existed = exists_any(conn, &mem.id)?;
    conn.execute(
        "INSERT INTO memories(id, content, content_hash, tags, category, kind, source, created_at, occurred_at,
             confidence, taint_level, sensitivity, version, deleted, deleted_at, updated_at_ms)
         VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,?13,0,NULL,?14)
         ON CONFLICT(id) DO UPDATE SET
           content=excluded.content, content_hash=excluded.content_hash, tags=excluded.tags,
           category=excluded.category, kind=excluded.kind, source=excluded.source,
           created_at=excluded.created_at, occurred_at=excluded.occurred_at,
           confidence=excluded.confidence, taint_level=excluded.taint_level,
           sensitivity=excluded.sensitivity, version=excluded.version,
           deleted=0, deleted_at=NULL, updated_at_ms=excluded.updated_at_ms",
        params![
            mem.id,
            mem.content,
            mem.content_hash,
            serde_json::to_string(&mem.tags)?,
            mem.category,
            mem.kind,
            mem.source,
            mem.created_at,
            mem.occurred_at,
            mem.confidence,
            mem.taint_level,
            mem.sensitivity,
            mem.version,
            mem.updated_at_ms
        ],
    )?;
    index_memory(conn, &mem.id)?;
    let saved = get_memory(conn, &mem.id)?.unwrap_or_else(|| mem.clone());
    Ok((saved, !existed))
}

pub fn remember(core: &Core, new: &NewMemory) -> Result<(Memory, bool)> {
    let mem = build_memory(new)?;
    upsert_memory(&core.conn, &mem)
}

/// 导入语义：同 id 已存在（含软删除占位）则跳过，不覆盖本机数据。
pub fn insert_if_absent(conn: &Connection, mem: &Memory) -> Result<bool> {
    if exists_any(conn, &mem.id)? {
        return Ok(false);
    }
    conn.execute(
        "INSERT INTO memories(id, content, content_hash, tags, category, kind, source, created_at, occurred_at,
             confidence, taint_level, sensitivity, version, deleted, deleted_at, updated_at_ms)
         VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,?13,0,NULL,?14)",
        params![
            mem.id,
            mem.content,
            mem.content_hash,
            serde_json::to_string(&mem.tags)?,
            mem.category,
            mem.kind,
            mem.source,
            mem.created_at,
            mem.occurred_at,
            mem.confidence,
            mem.taint_level,
            mem.sensitivity,
            mem.version,
            mem.updated_at_ms
        ],
    )?;
    index_memory(conn, &mem.id)?;
    Ok(true)
}

/// 软删除：保留占位防复活（与前端导入语义一致），同时移除检索索引与向量。
pub fn forget(conn: &Connection, id: &str) -> Result<Option<Memory>> {
    let existing = get_memory(conn, id)?;
    let Some(m) = existing else { return Ok(None) };
    let rowid: i64 = conn
        .query_row("SELECT rowid FROM memories WHERE id = ?1", [id], |r| r.get(0))
        .optional()?
        .unwrap_or(-1);
    conn.execute(
        "UPDATE memories SET deleted = 1, deleted_at = ?1, updated_at_ms = ?2 WHERE id = ?3",
        params![now_iso(), now_ms(), id],
    )?;
    conn.execute("DELETE FROM memories_fts WHERE mem_id = ?1", [id])?;
    if rowid >= 0 {
        conn.execute("DELETE FROM memories_vec WHERE rowid = ?1", [rowid])?;
    }
    Ok(Some(m))
}

pub fn list_memories(conn: &Connection, limit: usize) -> Result<Vec<Memory>> {
    let lim = limit.clamp(1, 500) as i64;
    let sql = format!(
        "SELECT {SELECT_COLS} FROM memories WHERE deleted = 0 ORDER BY updated_at_ms DESC LIMIT ?1"
    );
    let mut stmt = conn.prepare(&sql)?;
    let rows = stmt.query_map([lim], row_to_memory)?;
    let mut out = Vec::new();
    for r in rows {
        out.push(r?);
    }
    Ok(out)
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchHit {
    pub id: String,
    pub content: String,
    pub tags: Vec<String>,
    pub category: String,
    pub created_at: String,
    pub score: f64,
    pub matched_by: Vec<String>,
    pub distance: Option<f64>,
}

/// 混合检索：FTS5(bm25) + sqlite-vec(kNN) RRF 融合 + 原文子串轻加权。
pub fn search(conn: &Connection, q: &str, k: usize) -> Result<Vec<SearchHit>> {
    let q = q.trim();
    if q.is_empty() {
        return Ok(Vec::new());
    }
    let k = k.clamp(1, 50);
    let terms = query_terms(q);
    if terms.is_empty() {
        return Ok(Vec::new());
    }

    let mut fts_rank: HashMap<String, usize> = HashMap::new();
    let expr = fts_match_expr(&terms);
    let mut fts_err = false;
    match conn.prepare("SELECT mem_id FROM memories_fts WHERE memories_fts MATCH ?1 ORDER BY bm25(memories_fts) LIMIT 32") {
        Ok(mut stmt) => {
            let rows = stmt.query_map([&expr], |r| r.get::<_, String>(0));
            match rows {
                Ok(rows) => {
                    for (i, r) in rows.enumerate() {
                        if let Ok(id) = r {
                            fts_rank.entry(id).or_insert(i);
                        }
                    }
                }
                Err(_) => fts_err = true,
            }
        }
        Err(_) => fts_err = true,
    }

    let mut vec_rank: HashMap<String, (usize, f64)> = HashMap::new();
    let qv = embed_query(q);
    let qv_json = serde_json::to_string(&qv)?;
    let mut stmt = conn.prepare("SELECT rowid, distance FROM memories_vec WHERE embedding MATCH ?1 AND k = 24 ORDER BY distance")?;
    let vrows = stmt.query_map([&qv_json], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, f64>(1)?)))?;
    let mut vlist: Vec<(i64, f64)> = Vec::new();
    for r in vrows {
        if let Ok(x) = r {
            vlist.push(x);
        }
    }
    let mut vstmt = conn.prepare("SELECT id, deleted FROM memories WHERE rowid = ?1")?;
    for (rowid, dist) in vlist.into_iter() {
        // 归一化向量的 L2 距离 → 余弦相似度；按当前向量模式过滤低相似噪声命中
        let cos = 1.0 - dist * dist / 2.0;
        if cos < min_cosine() as f64 {
            continue;
        }
        if let Ok((id, deleted)) = vstmt.query_row([rowid], |r| Ok((r.get::<_, String>(0)?, r.get::<_, i64>(1)?))) {
            if deleted == 0 {
                let rank = vec_rank.len();
                vec_rank.entry(id).or_insert((rank, dist));
            }
        }
    }

    let ql = q.to_lowercase();
    let mut ids: Vec<String> = fts_rank.keys().chain(vec_rank.keys()).cloned().collect();
    ids.sort();
    ids.dedup();
    if ids.is_empty() || fts_err {
        // FTS 无命中或异常时，按原文子串兜底
        let like = format!("%{}%", q.replace('%', "\\%").replace('_', "\\_"));
        let mut s = conn.prepare(
            "SELECT id FROM memories WHERE deleted = 0 AND (content LIKE ?1 ESCAPE '\\' OR tags LIKE ?1 ESCAPE '\\' OR category LIKE ?1 ESCAPE '\\') ORDER BY updated_at_ms DESC LIMIT ?2",
        )?;
        let rows = s.query_map(params![like, k as i64], |r| r.get::<_, String>(0))?;
        for (i, r) in rows.enumerate() {
            if let Ok(id) = r {
                fts_rank.entry(id).or_insert(i);
            }
        }
        ids = fts_rank.keys().cloned().collect();
        ids.sort();
    }

    let mut hits: Vec<SearchHit> = Vec::new();
    for id in ids {
        let Some(mem) = get_memory(conn, &id)? else { continue };
        let mut score = 0.0f64;
        let mut matched: Vec<String> = Vec::new();
        let mut distance: Option<f64> = None;
        if let Some(r) = fts_rank.get(&id) {
            score += 1.0 / (60.0 + *r as f64);
            matched.push("fts".into());
        }
        if let Some((r, d)) = vec_rank.get(&id) {
            score += 0.7 / (60.0 + *r as f64);
            matched.push("vec".into());
            distance = Some(*d);
        }
        let hay = format!("{} {} {}", mem.content, mem.tags.join(" "), mem.category).to_lowercase();
        if !ql.is_empty() && hay.contains(&ql) {
            score += 0.02;
            if !matched.iter().any(|x| x == "substring") {
                matched.push("substring".into());
            }
        }
        hits.push(SearchHit {
            id: mem.id,
            content: mem.content,
            tags: mem.tags,
            category: mem.category,
            created_at: mem.created_at,
            score,
            matched_by: matched,
            distance,
        });
    }
    hits.sort_by(|a, b| b.score.partial_cmp(&a.score).unwrap_or(std::cmp::Ordering::Equal).then(a.id.cmp(&b.id)));
    hits.truncate(k);
    Ok(hits)
}

#[derive(Debug, Clone, Serialize)]
pub struct CoreStats {
    pub ok: bool,
    pub db: String,
    pub db_bytes: u64,
    pub journal_mode: String,
    pub sqlite_version: String,
    pub vec_version: String,
    pub fts5: bool,
    pub memories: i64,
    pub memories_deleted: i64,
    pub episodic: i64,
    pub audit_entries: i64,
    pub secrets: i64,
    pub passkeys: i64,
    pub pack_imports: i64,
    pub encrypted: bool,
    pub cipher: String,
    pub embedding: String,
    pub vector_dim: usize,
}

pub fn stats(core: &Core) -> Result<CoreStats> {
    let c = &core.conn;
    let count = |table: &str, where_clause: &str| -> Result<i64> {
        let sql = format!("SELECT COUNT(*) FROM {table} {where_clause}");
        Ok(c.query_row(&sql, [], |r| r.get(0))?)
    };
    let mut bytes = 0u64;
    for suffix in ["", "-wal", "-shm"] {
        let p = format!("{}{}", core.path.display(), suffix);
        if let Ok(md) = std::fs::metadata(&p) {
            bytes += md.len();
        }
    }
    Ok(CoreStats {
        ok: true,
        db: core.path.display().to_string(),
        db_bytes: bytes,
        journal_mode: core.journal_mode()?,
        sqlite_version: core.sqlite_version()?,
        vec_version: core.vec_version()?,
        fts5: core.fts5_enabled()?,
        memories: count("memories", "WHERE deleted = 0")?,
        memories_deleted: count("memories", "WHERE deleted = 1")?,
        episodic: count("episodic", "WHERE deleted = 0")?,
        audit_entries: count("audit_log", "")?,
        secrets: count("secrets", "")?,
        passkeys: count("passkeys", "")?,
        pack_imports: count("pack_imports", "")?,
        encrypted: core.encrypted(),
        cipher: core.cipher_version.clone(),
        embedding: crate::text::embedding_mode().to_string(),
        vector_dim: EMBED_DIM,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::db::Core;

    fn tmp_core(name: &str) -> Core {
        let dir = std::env::temp_dir().join(format!("agi-core-test-{}-{}", name, uuid_like()));
        let _ = std::fs::remove_dir_all(&dir);
        Core::open(&dir.join("core.db")).unwrap()
    }

    fn uuid_like() -> u128 {
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    }

    #[test]
    fn remember_search_hybrid_and_forget() {
        let core = tmp_core("mem");
        let (m1, added) = remember(
            &core,
            &NewMemory {
                content: "用户喜欢喝手冲咖啡，偏爱耶加雪菲".into(),
                tags: vec!["咖啡".into(), "偏好".into()],
                category: Some("preference".into()),
                ..Default::default()
            },
        )
        .unwrap();
        assert!(added);
        remember(
            &core,
            &NewMemory {
                content: "明天下午去机场接朋友".into(),
                tags: vec!["行程".into()],
                ..Default::default()
            },
        )
        .unwrap();
        let hits = search(&core.conn, "咖啡", 5).unwrap();
        assert!(!hits.is_empty());
        assert_eq!(hits[0].id, m1.id);
        assert!(hits[0].matched_by.iter().any(|x| x == "fts"));
        // 语义召回：换一种说法仍应找到「手冲咖啡」这条记忆
        let semantic = search(&core.conn, "现磨黑咖啡", 5).unwrap();
        assert!(semantic.iter().any(|h| h.id == m1.id), "semantic miss: {semantic:?}");
        let partial = search(&core.conn, "手冲", 5).unwrap();
        assert!(partial.iter().any(|h| h.id == m1.id));
        let (_, added2) = remember(
            &core,
            &NewMemory {
                content: "用户喜欢喝手冲咖啡，偏爱耶加雪菲".into(),
                id: Some(m1.id.clone()),
                tags: vec!["咖啡".into()],
                ..Default::default()
            },
        )
        .unwrap();
        assert!(!added2);
        let removed = forget(&core.conn, &m1.id).unwrap();
        assert!(removed.is_some());
        assert!(get_memory(&core.conn, &m1.id).unwrap().is_none());
        assert!(search(&core.conn, "咖啡", 5).unwrap().is_empty());
        let st = stats(&core).unwrap();
        assert_eq!(st.journal_mode.to_lowercase(), "wal");
        assert!(st.fts5);
        assert!(st.encrypted, "主库应为 SQLCipher 密文");
        assert!(!st.cipher.is_empty());
        assert_eq!(st.vector_dim, EMBED_DIM);
        assert_eq!(st.memories, 1);
        assert_eq!(st.memories_deleted, 1);
    }
}

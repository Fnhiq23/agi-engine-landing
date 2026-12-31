//! 端侧存储：SQLite WAL + FTS5 + sqlite-vec。
//! 所有表本机创建；数据库文件权限收紧为 0600（若为新建）。

use crate::error::Result;
use rusqlite::Connection;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Once;

static VEC_INIT: Once = Once::new();

fn register_sqlite_vec() {
    VEC_INIT.call_once(|| unsafe {
        rusqlite::ffi::sqlite3_auto_extension(Some(std::mem::transmute(
            sqlite_vec::sqlite3_vec_init as *const (),
        )));
    });
}

const SCHEMA: &str = r#"
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memories (
  id TEXT PRIMARY KEY,
  content TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  tags TEXT NOT NULL DEFAULT '[]',
  category TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'text',
  source TEXT NOT NULL DEFAULT 'manual',
  created_at TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0.8,
  taint_level INTEGER NOT NULL DEFAULT 0,
  sensitivity TEXT NOT NULL DEFAULT 'private',
  version INTEGER NOT NULL DEFAULT 1,
  deleted INTEGER NOT NULL DEFAULT 0,
  deleted_at TEXT,
  updated_at_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_memories_deleted ON memories(deleted, updated_at_ms DESC);

CREATE TABLE IF NOT EXISTS episodic (
  id TEXT PRIMARY KEY,
  content TEXT NOT NULL,
  occurred_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT '',
  valid_to TEXT NOT NULL DEFAULT '',
  source_type TEXT NOT NULL DEFAULT 'trust',
  confidence REAL NOT NULL DEFAULT 0.7,
  taint_level INTEGER NOT NULL DEFAULT 0,
  sensitivity TEXT NOT NULL DEFAULT 'private',
  version INTEGER NOT NULL DEFAULT 1,
  deleted INTEGER NOT NULL DEFAULT 0,
  updated_at_ms INTEGER NOT NULL DEFAULT 0
);

CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
  mem_id UNINDEXED,
  search_text,
  tokenize = 'unicode61 remove_diacritics 2'
);

CREATE VIRTUAL TABLE IF NOT EXISTS memories_vec USING vec0(
  embedding float[256]
);

CREATE TABLE IF NOT EXISTS audit_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,
  kind TEXT NOT NULL,
  leaf TEXT NOT NULL,
  prev TEXT NOT NULL,
  hash TEXT NOT NULL,
  meta TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS secrets (
  name TEXT PRIMARY KEY,
  iv TEXT NOT NULL,
  data TEXT NOT NULL,
  updated_at_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS passkeys (
  cred_id TEXT PRIMARY KEY,
  public_key_sec1 BLOB NOT NULL,
  alg INTEGER NOT NULL DEFAULT -7,
  rp_id TEXT NOT NULL,
  sign_count INTEGER NOT NULL DEFAULT 0,
  name TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS passkey_challenges (
  challenge TEXT PRIMARY KEY,
  expires_ms INTEGER NOT NULL,
  used INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pack_imports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,
  root TEXT NOT NULL,
  semantic INTEGER NOT NULL DEFAULT 0,
  episodic INTEGER NOT NULL DEFAULT 0,
  added_semantic INTEGER NOT NULL DEFAULT 0,
  added_episodic INTEGER NOT NULL DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'file'
);
"#;

pub struct Core {
    pub conn: Connection,
    pub path: PathBuf,
}

impl Core {
    pub fn open(path: &Path) -> Result<Self> {
        register_sqlite_vec();
        if let Some(parent) = path.parent() {
            if !parent.as_os_str().is_empty() {
                fs::create_dir_all(parent)?;
            }
        }
        let is_new = !path.exists();
        let conn = Connection::open(path)?;
        conn.execute_batch(
            "PRAGMA journal_mode=WAL;
             PRAGMA synchronous=NORMAL;
             PRAGMA foreign_keys=ON;
             PRAGMA busy_timeout=5000;",
        )?;
        conn.execute_batch(SCHEMA)?;
        if is_new {
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = fs::set_permissions(path, fs::Permissions::from_mode(0o600));
            }
        }
        Ok(Self { conn, path: path.to_path_buf() })
    }

    pub fn open_default() -> Result<Self> {
        let path = default_db_path();
        Self::open(&path)
    }

    pub fn identity_path(&self) -> PathBuf {
        let mut p = self.path.clone();
        let name = format!(
            "{}.device.key",
            p.file_name().map(|s| s.to_string_lossy().to_string()).unwrap_or_else(|| "core.db".into())
        );
        p.set_file_name(name);
        p
    }

    pub fn get_meta(&self, key: &str) -> Result<Option<String>> {
        let mut stmt = self.conn.prepare("SELECT value FROM meta WHERE key = ?1")?;
        let mut rows = stmt.query([key])?;
        if let Some(row) = rows.next()? {
            Ok(Some(row.get(0)?))
        } else {
            Ok(None)
        }
    }

    pub fn set_meta(&self, key: &str, value: &str) -> Result<()> {
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES (?1, ?2)
             ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            [key, value],
        )?;
        Ok(())
    }

    pub fn journal_mode(&self) -> Result<String> {
        let m: String = self.conn.query_row("PRAGMA journal_mode", [], |r| r.get(0))?;
        Ok(m)
    }

    pub fn sqlite_version(&self) -> Result<String> {
        Ok(self.conn.query_row("SELECT sqlite_version()", [], |r| r.get(0))?)
    }

    pub fn vec_version(&self) -> Result<String> {
        Ok(self.conn.query_row("SELECT vec_version()", [], |r| r.get(0))?)
    }

    pub fn fts5_enabled(&self) -> Result<bool> {
        let n: i64 = self
            .conn
            .query_row("SELECT sqlite_compileoption_used('ENABLE_FTS5')", [], |r| r.get(0))?;
        Ok(n == 1)
    }
}

pub fn default_db_path() -> PathBuf {
    if let Ok(p) = std::env::var("AGI_CORE_DB") {
        if !p.trim().is_empty() {
            return PathBuf::from(p);
        }
    }
    if let Ok(home) = std::env::var("HOME") {
        if !home.trim().is_empty() {
            return PathBuf::from(home).join(".agi-engine").join("core.db");
        }
    }
    PathBuf::from("agi-core.db")
}

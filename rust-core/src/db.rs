//! 端侧存储：SQLCipher 全库静态加密 + SQLite WAL + FTS5 + sqlite-vec（512 维神经语义向量）。
//! 密钥：随机 32 字节库密钥落盘 `<db>.key`（0600，仅密文/权限保护）；可用 `AGI_CORE_DB_KEY` 注入外部密钥。
//! 兼容升级：自动把 v5.15 明文 SQLite 迁移为 SQLCipher 密文库；向量维度/模型切换时自动重建向量索引。

use crate::error::{CoreError, Result};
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
  embedding float[512]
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
  created_at TEXT NOT NULL,
  attestation_fmt TEXT NOT NULL DEFAULT '',
  attestation_type TEXT NOT NULL DEFAULT '',
  aaguid TEXT NOT NULL DEFAULT '',
  attestation_trusted INTEGER NOT NULL DEFAULT 0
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
    pub cipher_version: String,
}

fn key_path_for(db: &Path) -> PathBuf {
    let mut os = db.as_os_str().to_os_string();
    os.push(".key");
    PathBuf::from(os)
}

fn parse_key_hex(s: &str) -> Result<[u8; 32]> {
    let t = s.trim();
    let bytes = hex::decode(t).map_err(|_| CoreError::Invalid("db key 必须为 64 位 hex".into()))?;
    if bytes.len() != 32 {
        return Err(CoreError::Invalid("db key 长度必须为 32 字节".into()));
    }
    let mut k = [0u8; 32];
    k.copy_from_slice(&bytes);
    Ok(k)
}

/// 读取或生成 32 字节库密钥：优先 `AGI_CORE_DB_KEY`（hex），否则 `<db>.key`（0600）。
fn load_or_create_db_key(db: &Path) -> Result<[u8; 32]> {
    if let Ok(injected) = std::env::var("AGI_CORE_DB_KEY") {
        if !injected.trim().is_empty() {
            return parse_key_hex(&injected);
        }
    }
    let kp = key_path_for(db);
    if kp.exists() {
        let raw = fs::read_to_string(&kp)?;
        return parse_key_hex(&raw);
    }
    if let Some(parent) = kp.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)?;
        }
    }
    let key = crate::crypto::random_bytes(32);
    let mut arr = [0u8; 32];
    arr.copy_from_slice(&key);
    fs::write(&kp, hex::encode(arr))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = fs::set_permissions(&kp, fs::Permissions::from_mode(0o600));
    }
    Ok(arr)
}

fn is_plaintext_sqlite(path: &Path) -> bool {
    match fs::read(path) {
        Ok(buf) => buf.len() >= 16 && &buf[..16] == b"SQLite format 3\0",
        Err(_) => false,
    }
}

/// v5.15 明文库 → SQLCipher 密文库（保留全部表与数据）。先导出到临时库再原子替换。
fn migrate_plaintext_to_encrypted(path: &Path, key_hex: &str) -> Result<()> {
    let tmp = path.with_file_name(format!(
        "{}.scmig",
        path.file_name().map(|s| s.to_string_lossy().to_string()).unwrap_or_else(|| "core.db".into())
    ));
    let _ = fs::remove_file(&tmp);
    let _ = fs::remove_file(format!("{}-wal", tmp.display()));
    let _ = fs::remove_file(format!("{}-shm", tmp.display()));
    let old = Connection::open(path)?;
    let tmp_sql = tmp.display().to_string().replace('\'', "''");
    old.execute_batch(&format!(
        "ATTACH DATABASE '{tmp_sql}' AS enc KEY \"x'{key_hex}'\";\nSELECT sqlcipher_export('enc');\nDETACH DATABASE enc;"
    ))?;
    drop(old);
    // 关闭旧库后移除明文主文件与 WAL/SHM，换入密文临时库
    let _ = fs::remove_file(path);
    let _ = fs::remove_file(format!("{}-wal", path.display()));
    let _ = fs::remove_file(format!("{}-shm", path.display()));
    fs::rename(&tmp, path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = fs::set_permissions(path, fs::Permissions::from_mode(0o600));
    }
    Ok(())
}

fn table_exists(conn: &Connection, name: &str) -> Result<bool> {
    let n: i64 = conn.query_row(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name=?1",
        [name],
        |r| r.get(0),
    )?;
    Ok(n > 0)
}

fn ensure_column(conn: &Connection, table: &str, column: &str, ddl: &str) -> Result<()> {
    let mut stmt = conn.prepare(&format!("PRAGMA table_info({table})"))?;
    let rows = stmt.query_map([], |r| r.get::<_, String>(1))?;
    let mut found = false;
    for r in rows {
        if r? == column {
            found = true;
            break;
        }
    }
    drop(stmt);
    if !found {
        conn.execute_batch(&format!("ALTER TABLE {table} ADD COLUMN {column} {ddl}"))?;
    }
    Ok(())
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
        let key = load_or_create_db_key(path)?;
        let key_hex = hex::encode(key);
        if !is_new && is_plaintext_sqlite(path) {
            migrate_plaintext_to_encrypted(path, &key_hex)?;
        }
        let conn = Connection::open(path)?;
        conn.execute_batch(&format!(
            "PRAGMA key = \"x'{key_hex}'\";
             PRAGMA cipher_memory_security = ON;
             PRAGMA journal_mode=WAL;
             PRAGMA synchronous=NORMAL;
             PRAGMA foreign_keys=ON;
             PRAGMA busy_timeout=5000;"
        ))
        .map_err(|e| CoreError::Crypto(format!("db key/pragma 失败: {e}")))?;
        // 立刻验证密钥可解（密钥错误/文件损坏在此暴露，而不是在后续随机查询）
        conn.query_row("SELECT COUNT(*) FROM sqlite_master", [], |r| r.get::<_, i64>(0))
            .map_err(|_| CoreError::Crypto("db 密钥错误或密文损坏".into()))?;
        let cipher_version: String = conn
            .query_row("PRAGMA cipher_version", [], |r| r.get(0))
            .unwrap_or_default();
        conn.execute_batch(SCHEMA)?;
        // v5.16：补 Passkey attestation 列（老库平滑升级）
        ensure_column(&conn, "passkeys", "attestation_fmt", "TEXT NOT NULL DEFAULT ''")?;
        ensure_column(&conn, "passkeys", "attestation_type", "TEXT NOT NULL DEFAULT ''")?;
        ensure_column(&conn, "passkeys", "aaguid", "TEXT NOT NULL DEFAULT ''")?;
        ensure_column(&conn, "passkeys", "attestation_trusted", "INTEGER NOT NULL DEFAULT 0")?;
        if is_new {
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = fs::set_permissions(path, fs::Permissions::from_mode(0o600));
            }
        }
        let core = Self { conn, path: path.to_path_buf(), cipher_version };
        core.ensure_vector_index()?;
        Ok(core)
    }

    /// 向量模型/维度变更时自动重建 vec0 表与全部记忆向量（幂等，仅首次或换模型时执行）。
    fn ensure_vector_index(&self) -> Result<()> {
        let want = crate::text::embedding_mode();
        let cur = self.get_meta("embed_model")?;
        let mut dim_ok = false;
        if table_exists(&self.conn, "memories_vec")? {
            let sql: Option<String> = self
                .conn
                .query_row("SELECT sql FROM sqlite_master WHERE type='table' AND name='memories_vec'", [], |r| r.get(0))
                .ok();
            dim_ok = sql.map(|s| s.contains(&format!("float[{}]", crate::text::EMBED_DIM))).unwrap_or(false);
        }
        if cur.as_deref() == Some(want) && dim_ok {
            return Ok(());
        }
        self.conn.execute_batch(&format!(
            "DROP TABLE IF EXISTS memories_vec;
             CREATE VIRTUAL TABLE memories_vec USING vec0(embedding float[{}]);",
            crate::text::EMBED_DIM
        ))?;
        self.set_meta("embed_model", want)?;
        self.set_meta("embed_dim", &crate::text::EMBED_DIM.to_string())?;
        crate::memory::rebuild_vectors(&self.conn)?;
        Ok(())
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

    pub fn encrypted(&self) -> bool {
        !self.cipher_version.trim().is_empty()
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

#[cfg(test)]
mod tests {
    use super::*;

    fn tmpdir(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!(
            "agi-core-db-{tag}-{}",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn new_db_is_sqlcipher_encrypted_on_disk() {
        let dir = tmpdir("enc");
        let p = dir.join("core.db");
        let core = Core::open(&p).unwrap();
        assert!(core.encrypted(), "cipher_version 应为非空");
        assert!(!core.cipher_version.is_empty());
        assert_eq!(core.journal_mode().unwrap().to_lowercase(), "wal");
        // 主库文件头必须是密文，不能是明文 SQLite 魔数
        let head = fs::read(&p).unwrap();
        assert!(head.len() >= 16);
        assert_ne!(&head[..16], b"SQLite format 3\0", "落盘文件不应为明文 SQLite");
        // 密钥文件存在且权限为 0600
        let kp = key_path_for(&p);
        assert!(kp.exists());
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&kp).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600, "db key 文件权限应为 0600");
            let dbmode = fs::metadata(&p).unwrap().permissions().mode() & 0o777;
            assert_eq!(dbmode, 0o600, "db 文件权限应为 0600");
        }
        // 重开同库（同 key）可读
        drop(core);
        let core2 = Core::open(&p).unwrap();
        assert!(core2.encrypted());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn plaintext_v515_db_migrates_to_encrypted() {
        let dir = tmpdir("mig");
        let p = dir.join("core.db");
        // 模拟 v5.15 明文库：不设置 key 直接建库写数据
        {
            let old = Connection::open(&p).unwrap();
            old.execute_batch(
                "PRAGMA journal_mode=DELETE;
                 CREATE TABLE legacy_note (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
                 INSERT INTO legacy_note(body) VALUES ('明文时代的记忆');",
            )
            .unwrap();
        }
        let before = fs::read(&p).unwrap();
        assert_eq!(&before[..16], b"SQLite format 3\0", "迁移前应为明文");

        // Core::open 自动检测并迁移为密文库，数据保留
        let core = Core::open(&p).unwrap();
        assert!(core.encrypted());
        let body: String = core
            .conn
            .query_row("SELECT body FROM legacy_note WHERE id = 1", [], |r| r.get(0))
            .unwrap();
        assert_eq!(body, "明文时代的记忆");
        let after = fs::read(&p).unwrap();
        assert_ne!(&after[..16], b"SQLite format 3\0", "迁移后应为密文");
        // 迁移后重启仍可读
        drop(core);
        let core2 = Core::open(&p).unwrap();
        let n: i64 = core2
            .conn
            .query_row("SELECT COUNT(*) FROM legacy_note", [], |r| r.get(0))
            .unwrap();
        assert_eq!(n, 1);
        let _ = fs::remove_dir_all(&dir);
    }
}

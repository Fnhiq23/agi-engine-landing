//! AGI Engine 端侧记忆核心（Rust）。
//! 模块：SQLCipher 全库加密 + WAL 存储 / 中文 FTS5 + sqlite-vec + bge 神经语义向量 / Memory Pack v2 /
//! Argon2id+AES-256-GCM 金库与密文包 / 只追加审计链 + Ed25519 设备签名 / 硬件根（TPM 2.0）签名 /
//! Passkey（ES256）验签 + none/packed/fido-u2f/tpm/android-key/apple attestation 验证 + OCSP/CRL 吊销 + FIDO MDS 元数据校验。

pub mod attestation;
pub mod audit;
pub mod crypto;
pub mod db;
pub mod error;
pub mod hardware;
pub mod http;
pub mod identity;
pub mod memory;
pub mod pack;
pub mod passkey;
pub mod text;
pub mod vault;

pub use error::{CoreError, Result};

pub const CORE_VERSION: &str = env!("CARGO_PKG_VERSION");

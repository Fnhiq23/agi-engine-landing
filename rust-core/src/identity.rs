//! 设备身份：Ed25519 私钥本地生成、0600 落盘；用于给审计检查点签名（可验证来源，不替代平台 Passkey）。

use crate::crypto::random_bytes;
use crate::error::{CoreError, Result};
use ed25519_dalek::{Signature, Signer, SigningKey, Verifier, VerifyingKey};
use std::fs;
use std::path::{Path, PathBuf};

pub struct DeviceIdentity {
    signing: SigningKey,
    pub pub_hex: String,
    pub path: PathBuf,
}

impl DeviceIdentity {
    pub fn load_or_create(path: &Path) -> Result<Self> {
        if let Some(parent) = path.parent() {
            if !parent.as_os_str().is_empty() {
                fs::create_dir_all(parent)?;
            }
        }
        let signing = if path.exists() {
            let raw = fs::read_to_string(path)?;
            let txt = raw.trim();
            let bytes = hex::decode(txt)
                .map_err(|_| CoreError::Invalid("device key 文件不是有效 hex".into()))?;
            if bytes.len() != 32 {
                return Err(CoreError::Invalid("device key 长度必须为 32 字节".into()));
            }
            let arr: [u8; 32] = bytes.try_into().unwrap();
            SigningKey::from_bytes(&arr)
        } else {
            let mut seed = [0u8; 32];
            seed.copy_from_slice(&random_bytes(32));
            let sk = SigningKey::from_bytes(&seed);
            fs::write(path, hex::encode(seed))?;
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = fs::set_permissions(path, fs::Permissions::from_mode(0o600));
            }
            sk
        };
        let vk: VerifyingKey = signing.verifying_key();
        Ok(Self {
            pub_hex: hex::encode(vk.to_bytes()),
            signing,
            path: path.to_path_buf(),
        })
    }

    pub fn sign_hex(&self, msg: &str) -> String {
        let sig: Signature = self.signing.sign(msg.as_bytes());
        hex::encode(sig.to_bytes())
    }
}

pub fn verify_hex(pub_hex: &str, msg: &str, sig_hex: &str) -> Result<bool> {
    let pk = hex::decode(pub_hex).map_err(|_| CoreError::Invalid("bad pubkey hex".into()))?;
    let sig = hex::decode(sig_hex).map_err(|_| CoreError::Invalid("bad signature hex".into()))?;
    if pk.len() != 32 || sig.len() != 64 {
        return Ok(false);
    }
    let pk_arr: [u8; 32] = pk.try_into().unwrap();
    let sig_arr: [u8; 64] = sig.try_into().unwrap();
    let vk = VerifyingKey::from_bytes(&pk_arr).map_err(|_| CoreError::Invalid("bad pubkey".into()))?;
    let signature = Signature::from_bytes(&sig_arr);
    Ok(vk.verify(msg.as_bytes(), &signature).is_ok())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identity_persists_and_verifies() {
        let dir = std::env::temp_dir().join(format!(
            "agi-id-test-{}",
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        let p = dir.join("device.key");
        let id1 = DeviceIdentity::load_or_create(&p).unwrap();
        let id2 = DeviceIdentity::load_or_create(&p).unwrap();
        assert_eq!(id1.pub_hex, id2.pub_hex);
        let sig = id1.sign_hex("hello");
        assert!(verify_hex(&id1.pub_hex, "hello", &sig).unwrap());
        assert!(!verify_hex(&id1.pub_hex, "hello!", &sig).unwrap());
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&p).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600);
        }
    }
}

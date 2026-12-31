//! 文本处理：
//! - 中文 bigram 切分（供 FTS5 索引/查询）
//! - 神经语义向量：本地 ONNX 量化模型 BAAI/bge-small-zh-v1.5（512 维，CLS 池化 + L2 归一化）
//! - 模型不可用时退回确定性词法特征哈希（同样 512 维，明确标注 `hash` 模式，不冒充语义模型）

use fastembed::{
    InitOptionsUserDefined, Pooling, TextEmbedding, TokenizerFiles, UserDefinedEmbeddingModel,
};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

/// 语义向量维度：bge-small-zh-v1.5 输出 512 维；哈希回退亦保持 512 维以共用同一 vec0 表。
pub const EMBED_DIM: usize = 512;
/// BGE 中文 v1.5 检索建议的查询前缀（仅用于 query 侧，文档侧不加）。
const BGE_QUERY_PREFIX: &str = "为这个句子生成表示以用于检索相关文章：";
pub const EMBED_MODEL_ID: &str = "bge-small-zh-v1.5-q8";
pub const EMBED_MODE_NEURAL: &str = "neural:bge-small-zh-v1.5-q8";
pub const EMBED_MODE_HASH: &str = "hash:sha256-512";

pub fn is_cjk(c: char) -> bool {
    matches!(c as u32,
        0x3400..=0x4DBF | 0x4E00..=0x9FFF | 0xF900..=0xFAFF |
        0x3040..=0x30FF | 0xAC00..=0xD7AF)
}

fn is_word_char(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_' || c == '\'' || c == '-'
}

/// 同时用于索引与查询的 token 序列：
/// - 连续中文/假名/谚文切成 bigram（单字保留单字）；
/// - 拉丁/数字按词切分并转小写。
pub fn tokens(text: &str) -> Vec<String> {
    let chars: Vec<char> = text.chars().collect();
    let mut out: Vec<String> = Vec::new();
    let mut i = 0;
    while i < chars.len() {
        let c = chars[i];
        if is_cjk(c) {
            let start = i;
            while i < chars.len() && is_cjk(chars[i]) {
                i += 1;
            }
            let run = &chars[start..i];
            if run.len() == 1 {
                out.push(run[0].to_string());
            } else {
                for w in run.windows(2) {
                    out.push(w.iter().collect::<String>());
                }
            }
            continue;
        }
        if is_word_char(c) {
            let start = i;
            while i < chars.len() && is_word_char(chars[i]) {
                i += 1;
            }
            let w: String = chars[start..i].iter().collect();
            let lower = w.to_lowercase();
            if !lower.is_empty() {
                out.push(lower);
            }
            continue;
        }
        i += 1;
    }
    out
}

/// 写入 FTS 的文本：token 以空格连接，保证 unicode61 能正确切出中文 bigram 与英文词。
pub fn index_text(content: &str, tags: &[String], category: &str) -> String {
    let mut parts = tokens(content);
    for t in tags {
        parts.extend(tokens(t));
    }
    if !category.is_empty() {
        parts.extend(tokens(category));
    }
    // 额外收录中文单字，保证「猫」「茶」这类单字查询也能命中 FTS；多字查询仍走 bigram，不会因此放宽。
    for c in content.chars().chain(tags.iter().flat_map(|t| t.chars())).chain(category.chars()) {
        if is_cjk(c) {
            parts.push(c.to_string());
        }
    }
    parts.join(" ")
}

/// 查询词去重、限量，防止构造超长 MATCH 表达式。
pub fn query_terms(q: &str) -> Vec<String> {
    let mut seen = std::collections::HashSet::new();
    let mut out = Vec::new();
    for t in tokens(q) {
        if t.chars().count() > 64 {
            continue;
        }
        if seen.insert(t.clone()) {
            out.push(t);
        }
        if out.len() >= 16 {
            break;
        }
    }
    out
}

/// FTS5 MATCH 表达式：每个 token 做引号转义（内部双引号翻倍），OR 连接。
pub fn fts_match_expr(terms: &[String]) -> String {
    terms
        .iter()
        .map(|t| format!("\"{}\"", t.replace('"', "\"\"")))
        .collect::<Vec<_>>()
        .join(" OR ")
}

fn hash_feature(token: &str, salt: &str) -> (usize, f32) {
    let mut h = Sha256::new();
    h.update(salt.as_bytes());
    h.update(token.as_bytes());
    let d = h.finalize();
    let idx = u32::from_le_bytes([d[0], d[1], d[2], d[3]]) as usize % EMBED_DIM;
    let sign = if d[4] & 1 == 0 { 1.0 } else { -1.0 };
    (idx, sign)
}

fn normalize(mut v: Vec<f32>) -> Vec<f32> {
    let norm = v.iter().map(|x| x * x).sum::<f32>().sqrt();
    if norm > 0.0 {
        for x in v.iter_mut() {
            *x /= norm;
        }
    }
    v
}

/// 词法特征哈希向量（回退路径）：中文 bigram + 英文词 + 字符 3-gram + 弱单字特征，512 维。
pub fn embed_hash(text: &str) -> Vec<f32> {
    let mut v = vec![0f32; EMBED_DIM];
    let toks = tokens(text);
    for t in &toks {
        let (idx, sign) = hash_feature(t, "w|");
        v[idx] += sign;
        let cc: Vec<char> = t.chars().collect();
        if cc.len() > 3 && !t.chars().any(is_cjk) {
            for tri in cc.windows(3) {
                let s: String = tri.iter().collect();
                let (i2, s2) = hash_feature(&s, "c|");
                v[i2] += 0.45 * s2;
            }
        }
    }
    for c in text.chars() {
        if is_cjk(c) {
            let (idx, sign) = hash_feature(&c.to_string(), "u|");
            v[idx] += 0.35 * sign;
        }
    }
    normalize(v)
}

/// 定位本地模型目录：环境变量 → 仓库内 `models/bge-small-zh-v1.5` → 二进制旁 `models/...` → 当前目录。
pub fn resolve_model_dir() -> Option<PathBuf> {
    let mut cands: Vec<PathBuf> = Vec::new();
    if let Ok(p) = std::env::var("AGI_CORE_EMBED_MODEL") {
        if !p.trim().is_empty() {
            cands.push(PathBuf::from(p));
        }
    }
    cands.push(Path::new(env!("CARGO_MANIFEST_DIR")).join("models").join("bge-small-zh-v1.5"));
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            cands.push(dir.join("models").join("bge-small-zh-v1.5"));
            if let Some(p) = dir.parent() {
                cands.push(p.join("models").join("bge-small-zh-v1.5"));
            }
        }
    }
    cands.push(PathBuf::from("models/bge-small-zh-v1.5"));
    cands.into_iter().find(|d| d.join("model.onnx").is_file() && d.join("tokenizer.json").is_file())
}

fn load_neural() -> Option<TextEmbedding> {
    if std::env::var("AGI_CORE_EMBED_DISABLE").ok().as_deref() == Some("1") {
        return None;
    }
    let dir = resolve_model_dir()?;
    let read = |name: &str| std::fs::read(dir.join(name)).ok();
    let tf = TokenizerFiles {
        tokenizer_file: read("tokenizer.json")?,
        config_file: read("config.json")?,
        special_tokens_map_file: read("special_tokens_map.json")?,
        tokenizer_config_file: read("tokenizer_config.json")?,
    };
    let mut model = UserDefinedEmbeddingModel::new(read("model.onnx")?, tf);
    model.pooling = Some(Pooling::Cls);
    let opts = InitOptionsUserDefined::default();
    let mut te = TextEmbedding::try_new_from_user_defined(model, opts).ok()?;
    // 预热：首次推理初始化 ORT 内核，避免首条记忆写入抖动。
    let _ = te.embed(vec!["预热"], Some(1));
    Some(te)
}

static NEURAL: OnceLock<Option<Mutex<TextEmbedding>>> = OnceLock::new();

fn neural() -> Option<&'static Mutex<TextEmbedding>> {
    NEURAL.get_or_init(|| load_neural().map(Mutex::new)).as_ref()
}

/// 当前生效的向量模式（`neural:...` 或 `hash:...`）。切换模式会触发全量重建向量索引。
pub fn embedding_mode() -> &'static str {
    if neural().is_some() { EMBED_MODE_NEURAL } else { EMBED_MODE_HASH }
}

/// 文档/记忆侧向量（不叠加查询指令前缀）。
pub fn embed(text: &str) -> Vec<f32> {
    if let Some(m) = neural() {
        let mut guard = match m.lock() {
            Ok(g) => g,
            Err(p) => p.into_inner(),
        };
        if let Ok(mut out) = guard.embed(vec![text], Some(1)) {
            if let Some(v) = out.pop() {
                if v.len() == EMBED_DIM {
                    return normalize(v);
                }
            }
        }
    }
    embed_hash(text)
}

/// 查询侧向量：神经模式加 BGE 中文检索前缀；回退模式与文档侧一致。
pub fn embed_query(text: &str) -> Vec<f32> {
    if neural().is_some() {
        return embed(&format!("{BGE_QUERY_PREFIX}{text}"));
    }
    embed_hash(text)
}

/// 余弦相似度阈值：神经模式过滤弱相关噪声（bge 无关句通常 ≈0.3），哈希模式保持原阈值。
pub fn min_cosine() -> f32 {
    if neural().is_some() { 0.42 } else { 0.18 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cjk_bigrams() {
        assert_eq!(tokens("我喜欢喝咖啡"), vec!["我喜", "喜欢", "欢喝", "喝咖", "咖啡"]);
        assert_eq!(tokens("Hello, 世界 AI"), vec!["hello", "世界", "ai"]);
    }

    #[test]
    fn hash_embed_normalized_and_similar() {
        let a = embed_hash("用户喜欢喝手冲咖啡");
        let b = embed_hash("我喜欢手冲咖啡和茶");
        let c = embed_hash("明天去机场接朋友");
        assert_eq!(a.len(), EMBED_DIM);
        let dot = |x: &[f32], y: &[f32]| x.iter().zip(y.iter()).map(|(p, q)| p * q).sum::<f32>();
        assert!((dot(&a, &a) - 1.0).abs() < 1e-4);
        assert!(dot(&a, &b) > dot(&a, &c));
    }

    #[test]
    fn neural_embed_semantic_similarity() {
        if resolve_model_dir().is_none() {
            eprintln!("跳过神经向量测试：未找到本地模型");
            return;
        }
        let a = embed("用户喜欢喝手冲咖啡");
        let b = embed("我爱喝现磨黑咖啡");
        let c = embed("明天下午去机场接朋友");
        assert_eq!(a.len(), EMBED_DIM, "神经向量应为 512 维");
        let dot = |x: &[f32], y: &[f32]| x.iter().zip(y.iter()).map(|(p, q)| p * q).sum::<f32>();
        assert!((dot(&a, &a) - 1.0).abs() < 1e-3);
        // 语义相近（咖啡 vs 咖啡）应显著高于无关句（机场接朋友）
        let sim_ab = dot(&a, &b);
        let sim_ac = dot(&a, &c);
        assert!(sim_ab > sim_ac + 0.15, "sim_ab={sim_ab} sim_ac={sim_ac}");
        assert_eq!(embedding_mode(), EMBED_MODE_NEURAL);
    }
}

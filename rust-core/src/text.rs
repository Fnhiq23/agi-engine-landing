//! 文本处理：中文 bigram 切分（供 FTS5 索引/查询）+ 离线特征哈希向量（256 维，L2 归一化）。
//! 说明：向量是确定性的本地词法特征哈希，不依赖外部模型，离线可复现；不冒充语义模型。

use sha2::{Digest, Sha256};

pub const EMBED_DIM: usize = 256;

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

/// 特征哈希向量：中文 bigram + 英文词 + 字符 3-gram（拉丁词长 >3 时）加权累加后 L2 归一化。
pub fn embed(text: &str) -> Vec<f32> {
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
    // 中文单字弱特征（权重 0.35）：让单字查询与含该字的文档有稳定向量重叠，同时不淹没 bigram。
    for c in text.chars() {
        if is_cjk(c) {
            let (idx, sign) = hash_feature(&c.to_string(), "u|");
            v[idx] += 0.35 * sign;
        }
    }
    let norm = v.iter().map(|x| x * x).sum::<f32>().sqrt();
    if norm > 0.0 {
        for x in v.iter_mut() {
            *x /= norm;
        }
    }
    v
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
    fn embed_normalized_and_similar() {
        let a = embed("用户喜欢喝手冲咖啡");
        let b = embed("我喜欢手冲咖啡和茶");
        let c = embed("明天去机场接朋友");
        let dot = |x: &[f32], y: &[f32]| x.iter().zip(y.iter()).map(|(p, q)| p * q).sum::<f32>();
        assert!((dot(&a, &a) - 1.0).abs() < 1e-4);
        assert!(dot(&a, &b) > dot(&a, &c));
    }
}

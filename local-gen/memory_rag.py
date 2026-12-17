#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
memory_rag.py —— 本机知识库 + 向量库（稀疏词法 + 稠密语义双通道）+ 检索 + RAG 问答（大脑"记忆层"）

补齐大脑此前诚实边界声明中"没有"的能力：
  1) 知识库存储/检索：投喂语料的原文片段 + 出处（逐条可溯源），保真落盘。
  2) 向量库·稀疏通道：字符 n-gram TF-IDF 稀疏向量（词法精确匹配）。
  3) 向量库·稠密通道：LSA/TruncatedSVD 稠密语义 embedding（256维，捕捉潜在语义相关）。
  4) 检索：稀疏余弦 + 稠密余弦混合排序 top-k，返回带 source 的命中。
  5) 逐字复述：命中片段原文原样返回（verbatim），不做改写。
  6) 事实锚定：answer() 的回答由检索命中片段拼接并标注出处，不编造语料外内容。

宪法 v4.2 大脑训练自主附则（TI1-TI4）遵从声明：
  - TI1 语料自生成/本机自取：语料来自本机已有资产（会话 jsonl + /workspace 产出物），
    复用 feed_corpus.harvest_*，零外部数据集下载、零 huggingface/wget/curl。
  - TI2 零外部模型调用：全程本机 sklearn/scipy/numpy 词法+降维，零付费模型/闭源 API、零积分。
  - TI3 无工具自举：没有现成向量库/RAG 工具就用本脚本自己造。
  - TI4 自主可审计：产出 kb_report.json，corpus_source 声明语料来源/规模/向量维度/检索配置。

诚实边界（A4，不可删改）：
  - 稀疏通道是【词法检索】（字符 2-4gram TF-IDF），稠密通道是【LSA 潜在语义分析】
    （TruncatedSVD 对 TF-IDF 降维），二者都是线性代数方法，不是神经网络语义 embedding，
    不是 LLM、不是生成式模型；"逐字复述"=返回索引里保真的原文片段，"事实正确"仅限
    "答案锚定在投喂语料、可溯源核对"，超出语料会如实返回"语料中未找到"而非编造。
  - LSA 稠密向量能捕捉一定潜在语义相关（同义/共现），但不等同深度语义理解；字面命中可能
    仍占主导。检索增强（retrieval）不做多跳推理/常识推断。
  - 上层 TextGen 是耗积分/须授权的通道，与本引擎正交、不在本引擎内调用。
  - 属 local-gen 资产随仓库入库；kb_report.json 含 corpus_source 供审计。

用法：
  python3 memory_rag.py --build                      # 采集本机语料 → 建索引(双通道) → 落盘 + 报告
  python3 memory_rag.py --stat                       # 只看索引状态
  python3 memory_rag.py --recall "核心资产不外泄"       # 逐字复述：返回原文命中
  python3 memory_rag.py --answer "大脑文本层是什么"     # RAG 溯源问答
  python3 memory_rag.py --json --answer "..."         # JSON 输出（供大脑程序调用）
"""
import os
import re
import sys
import json
import glob
import argparse
from datetime import datetime, timezone, timedelta
from collections import Counter

import numpy as np
from scipy import sparse
from sklearn.decomposition import TruncatedSVD

# ---- 复用本机语料采集（TI1：同一套 harvest，保证训练/检索语料同源）----
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed_corpus as fc

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "memory-rag")
KB_DOCS = os.path.join(OUT, "kb_docs.json")        # 知识库：原文片段 + 出处
KB_MATRIX = os.path.join(OUT, "kb_tfidf.npz")      # 稀疏向量库：TF-IDF CSR
KB_VOCAB = os.path.join(OUT, "kb_vocab.json")      # 词表（n-gram → 列号）
KB_IDF = os.path.join(OUT, "kb_idf.npy")           # IDF 权重
KB_DENSE = os.path.join(OUT, "kb_dense.npy")       # 稠密语义 embedding（LSA，N×D）
KB_SVD = os.path.join(OUT, "kb_svd_components.npy")  # SVD 投影矩阵（D×V），供查询投影
KB_REPORT = os.path.join(OUT, "kb_report.json")    # 审计报告
TOP_K = 5
MIN_SCORE = 0.06
DENSE_DIM = 256
W_SPARSE = 0.55                                     # 混合检索：稀疏词法权重
W_DENSE = 0.45                                      # 稠密语义权重


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ===================== 知识库采集：原文片段 + 出处 =====================
def _collect():
    """返回 [{text, source, kind, ts}]，text 为保真原文片段，source 为可核对出处。"""
    docs = []
    jl = fc.SESSION_JSONL
    if os.path.exists(jl):
        with open(jl, encoding="utf-8", errors="ignore") as f:
            for lineno, line in enumerate(f, 1):
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("type") != "message":
                    continue
                content = o.get("content")
                if not isinstance(content, list):
                    continue
                ts = str(o.get("timestamp", ""))
                sid = str(o.get("sessionId", ""))[:8]
                role = o.get("role", "?")
                for blk in content:
                    if not isinstance(blk, dict) or blk.get("type") not in ("input_text", "output_text", "text"):
                        continue
                    raw = blk.get("text", "")
                    if not raw:
                        continue
                    t = fc._clean(raw)
                    if not t:
                        continue
                    for seg in fc._segment(t):
                        docs.append({
                            "text": seg,
                            "source": "会话 line=%d role=%s ts=%s sid=%s" % (lineno, role, ts[:19], sid),
                            "kind": "dialogue",
                            "ts": ts[:19],
                        })
    for ext in ("md", "txt", "html", "htm"):
        for p in glob.glob(os.path.join(fc.WORKSPACE, "*." + ext)):
            try:
                raw = open(p, encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            if ext in ("html", "htm"):
                try:
                    from bs4 import BeautifulSoup
                    raw = BeautifulSoup(raw, "html.parser").get_text(" ")
                except Exception:
                    raw = re.sub(r"<[^>]+>", " ", raw)
            for seg in fc._segment(fc._clean(raw)):
                docs.append({"text": seg, "source": "产出物 " + os.path.basename(p),
                             "kind": "artifact", "ts": ""})
    try:
        import subprocess
        for p in glob.glob(os.path.join(fc.WORKSPACE, "*.pdf")):
            try:
                r = subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True, timeout=30)
                if r.returncode == 0:
                    for seg in fc._segment(fc._clean(r.stdout[:6000])):
                        docs.append({"text": seg, "source": "产出物 " + os.path.basename(p) + "(pdf)",
                                     "kind": "artifact", "ts": ""})
            except Exception:
                continue
    except ImportError:
        pass
    return docs


# ============ 向量库：稀疏 TF-IDF + 稠密 LSA（纯本机线性代数）============
_NGRAM_RANGES = (2, 3, 4)
MAX_FEATURES = 60000


def _ngrams(text):
    c = Counter()
    for n in _NGRAM_RANGES:
        for i in range(len(text) - n + 1):
            c[text[i:i + n]] += 1
    return c


def _build_vocab_docs(texts):
    df, docs = Counter(), []
    for t in texts:
        c = _ngrams(t)
        docs.append(c)
        df.update(c.keys())
    top = [g for g, _ in df.most_common(MAX_FEATURES)]
    return {g: i for i, g in enumerate(top)}, df, docs


def _csr_tfidf(docs, vocab, idf):
    """稀疏构造 TF-IDF（coo→csr），避免稠密 vstack 的 4GB 内存瓶颈。"""
    rows, cols, vals = [], [], []
    for r, c in enumerate(docs):
        for g, n in c.items():
            j = vocab.get(g)
            if j is None:
                continue
            rows.append(r); cols.append(j)
            vals.append((1.0 + np.log(n)) * idf[j])
    mat = sparse.coo_matrix((np.asarray(vals, dtype=np.float32), (rows, cols)),
                            shape=(len(docs), len(vocab))).tocsr()
    norm = np.sqrt(mat.multiply(mat).sum(axis=1)).A.ravel()
    norm[norm == 0] = 1.0
    mat = sparse.diags(1.0 / norm) @ mat
    return mat


def fit_vectors(texts, dim=DENSE_DIM, verbose=True):
    """稀疏词法 + 稠密语义双通道；建库与检索共用同一套词表/idf/svd。"""
    vocab, df, docs = _build_vocab_docs(texts)
    N = len(docs)
    idf = np.array([np.log((N + 1) / (df[g] + 1)) + 1.0 for g in vocab], dtype=np.float32)
    mat = _csr_tfidf(docs, vocab, idf)
    # 稠密语义层：LSA/TruncatedSVD
    d = min(dim, min(mat.shape) - 1)
    svd = TruncatedSVD(n_components=d, n_iter=5, random_state=20261217)
    dense = svd.fit_transform(mat).astype(np.float32)
    dn = np.linalg.norm(dense, axis=1, keepdims=True)
    dn[dn == 0] = 1.0
    dense = dense / dn
    comp = svd.components_.astype(np.float32)  # (d, V)
    if verbose:
        print("[向量库] 稀疏 %s / 稠密 %s | 解释方差 %.3f" %
              (mat.shape, dense.shape, float(svd.explained_variance_ratio_.sum())))
    return mat, vocab, idf, dense, comp


def build():
    os.makedirs(OUT, exist_ok=True)
    docs = _collect()
    seen, uniq = set(), []
    for d in docs:
        k = d["text"]
        if k in seen:
            continue
        seen.add(k)
        uniq.append(d)
    texts = [d["text"] for d in uniq]
    if not texts:
        raise RuntimeError("本机语料为空，无法建库")
    mat, vocab, idf, dense, comp = fit_vectors(texts)
    sparse.save_npz(KB_MATRIX, mat)
    np.save(KB_IDF, idf)
    np.save(KB_DENSE, dense)
    np.save(KB_SVD, comp)
    with open(KB_DOCS, "w", encoding="utf-8") as f:
        json.dump(uniq, f, ensure_ascii=False)
    with open(KB_VOCAB, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)
    kinds = {}
    for d in uniq:
        kinds[d["kind"]] = kinds.get(d["kind"], 0) + 1
    report = {
        "kb_version": "v2.0",
        "built_at": _now(),
        "corpus_source": ("本机会话记录（jsonl，逐行含 role/timestamp/sessionId 溯源）+ "
                          "/workspace 产出物（md/html/txt + pdf 经本机 pdftotext）；"
                          "复用 feed_corpus 同源采集；零外部数据集/零付费API/零积分"),
        "docs": len(uniq), "raw_docs": len(docs), "deduplicated": len(docs) - len(uniq),
        "kinds": kinds,
        "sparse": {"dim": len(vocab), "shape": list(mat.shape), "method": "char-2-4gram TF-IDF (纯numpy稀疏)"},
        "dense": {"dim": int(dense.shape[1]), "shape": list(dense.shape),
                  "method": "LSA/TruncatedSVD 稠密语义 embedding (本机sklearn)"},
        "hybrid": {"w_sparse": W_SPARSE, "w_dense": W_DENSE},
        "top_k": TOP_K, "min_score": MIN_SCORE,
        "honesty": ("稀疏=词法检索、稠密=LSA潜在语义降维，均线性代数方法，非神经网络embedding/非LLM；"
                    "逐字复述=原文片段原样返回；事实正确=答案锚定语料可溯源，语料外返回未找到不编造；"
                    "不做多跳推理；不做生成式编造"),
    }
    with open(KB_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


# ===================== 加载 + 双通道混合检索 =====================
def _load():
    need = [KB_DOCS, KB_MATRIX, KB_VOCAB, KB_IDF, KB_DENSE, KB_SVD]
    if not all(os.path.exists(p) for p in need):
        return None
    return (json.load(open(KB_DOCS, encoding="utf-8")),
            json.load(open(KB_VOCAB, encoding="utf-8")),
            np.load(KB_IDF), sparse.load_npz(KB_MATRIX),
            np.load(KB_DENSE), np.load(KB_SVD))


def _vec_sparse(counter, vocab, idf):
    rows, cols, vals = [], [], []
    for g, n in counter.items():
        j = vocab.get(g)
        if j is None:
            continue
        rows.append(0); cols.append(j); vals.append((1.0 + np.log(n)) * idf[j])
    m = sparse.coo_matrix((np.asarray(vals, dtype=np.float32), (rows, cols)),
                          shape=(1, len(vocab))).tocsr()
    norm = np.sqrt(m.multiply(m).sum(axis=1)).A.ravel()
    norm[norm == 0] = 1.0
    return sparse.diags(1.0 / norm) @ m


def retrieve(query, top_k=TOP_K):
    """稀疏词法余弦 + 稠密语义余弦混合排序，返回带出处的命中。"""
    loaded = _load()
    if loaded is None:
        return []
    docs, vocab, idf, mat, dense, comp = loaded
    c = _ngrams(query)
    q_sp = _vec_sparse(c, vocab, idf)
    s_sp = (mat @ q_sp.T).toarray().ravel()
    q_dn = np.asarray(q_sp @ comp.T).ravel()       # (1,V)@(V,d) -> (d,)；稀疏@稠密返回ndarray
    qn = np.linalg.norm(q_dn)
    if qn:
        q_dn = q_dn / qn
    s_dn = dense @ q_dn
    # 各通道归一化到[0,1]后加权，避免量纲差异
    def norm01(a):
        lo, hi = float(a.min()), float(a.max())
        return (a - lo) / (hi - lo) if hi > lo else np.zeros_like(a)
    score = W_SPARSE * norm01(s_sp) + W_DENSE * norm01(s_dn)
    # 诚实拒答：混合分是相对排名，须再用原始余弦绝对值设门槛，
    # 否则语料外的弱字面重合也会被 min-max 拉成高分（诚实性缺陷）。
    RAW_LEX_MIN, RAW_SEM_MIN = 0.26, 0.58
    order = np.argsort(-score)[:top_k]
    hits = []
    for i in order:
        s = float(score[i])
        if s < MIN_SCORE:
            continue
        if float(s_sp[i]) < RAW_LEX_MIN and float(s_dn[i]) < RAW_SEM_MIN:
            continue  # 词法、语义双低 → 语料外，拒答
        d = docs[int(i)]
        hits.append({"text": d["text"], "source": d["source"], "kind": d["kind"],
                     "ts": d.get("ts", ""), "score": round(s, 4),
                     "score_lexical": round(float(s_sp[i]), 4),
                     "score_semantic": round(float(s_dn[i]), 4)})
    return hits


def recall(query, top_k=TOP_K):
    """逐字复述：返回检索命中的原文片段（原样，不改写）。"""
    return retrieve(query, top_k)


def answer(query, top_k=TOP_K):
    """RAG 溯源问答：答案 = 命中原文 + 出处；语料外如实返回未找到。"""
    hits = retrieve(query, top_k)
    if not hits:
        return {"query": query, "found": False,
                "answer": "语料中未找到与「%s」相关的内容（不编造）。" % query,
                "evidence": [], "honesty": "答案锚定语料，超出语料如实返回未找到"}
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append("[%d] %s\n    出处：%s（混合分 %.4f / 词法 %.4f / 语义 %.4f）" %
                     (i, h["text"], h["source"], h["score"],
                      h["score_lexical"], h["score_semantic"]))
    return {
        "query": query, "found": True,
        "answer": "依据本机投喂语料，检索到 %d 条相关原文：\n" % len(hits) + "\n".join(parts),
        "evidence": hits,
        "honesty": ("逐字复述=原文片段原样返回；事实正确=答案锚定语料可溯源；"
                    "稀疏词法+LSA语义均线性代数非LLM；不做生成式编造与多跳推理"),
    }


def stat():
    if not os.path.exists(KB_REPORT):
        return {"built": False}
    r = json.load(open(KB_REPORT, encoding="utf-8"))
    r["built"] = True
    return r


def main():
    ap = argparse.ArgumentParser(description="本机知识库/向量库(双通道)/RAG 大脑记忆层")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--stat", action="store_true")
    ap.add_argument("--recall", metavar="Q")
    ap.add_argument("--answer", metavar="Q")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top-k", type=int, default=TOP_K)
    a = ap.parse_args()
    if a.build:
        print(json.dumps(build(), ensure_ascii=False, indent=2)); return 0
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return 0
    if a.recall:
        hits = recall(a.recall, a.top_k)
        if a.json:
            print(json.dumps({"query": a.recall, "hits": hits}, ensure_ascii=False, indent=2))
        else:
            print("=== 逐字复述（原文命中）: %s ===" % a.recall)
            for i, h in enumerate(hits, 1):
                print("[%d] %.4f(词%.3f/语%.3f) | %s\n    出处：%s" %
                      (i, h["score"], h["score_lexical"], h["score_semantic"],
                       h["text"], h["source"]))
            if not hits:
                print("语料中未找到。")
        return 0
    if a.answer:
        r = answer(a.answer, a.top_k)
        print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else r["answer"])
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

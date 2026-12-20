#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""char_cooccur.py —— 用本机中文语料训练中文字符共现向量（v258）。

任务：用本机中文语料训练一个中文字符共现向量。
方法：从本机投喂语料 kb_docs.json 抽取中文字符序列，按窗口统计字符共现次数，
      构造 PPMI（正逐点互信息）稀疏矩阵，用截断 SVD 降维得到每个字符的稠密向量。
      纯 numpy CPU、零外部模型/零网络/零积分（宪法 TI1–TI4，numpy 属开源基础库）。

这是一份"字符共现分布"向量，不是语义理解、不是聊天模型：
  - 向量距离反映"两字在语料中是否出现在相似上下文"（分布假设），
    能抓到构词搭配（如 神~经、网~络），但抓不到世界知识真伪。
  - 与 v257 审计结论一致：字符共现是"字形/用字泄漏"的主要来源，
    本模块把这种共现显式训练成可复用、可审计的向量资产，供上层做泄漏量化/对照。

诚实边界（A4，不可删改）：本向量捕捉语料内的字符共现统计，非人类级语义理解、
非 AGI、非通用大模型；近邻是"共现相似"而非"同义"，不保证事实正确。

用法：
  python3 char_cooccur.py --train [--dim 96] [--window 5] [--min-count 5]
  python3 char_cooccur.py --demo     # 加载已训练模型演示近邻/相似度
  python3 char_cooccur.py --stat     # 只看模型 manifest
"""
import os, re, sys, json, math, time, hashlib, argparse, datetime
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "output", "memory-rag", "kb_docs.json")
MODEL_DIR = os.path.join(HERE, "output", "model")
MODEL_PATH = os.path.join(MODEL_DIR, "char_cooccur.json")
REPORT_PATH = os.path.join(MODEL_DIR, "char_cooccur_report.json")
SCHEMA = "char_cooccur/1"
VERSION = "v258"
SEED = 20261220
CJK = re.compile(r"[\u4e00-\u9fff]")

# 默认超参：语料 42 万字 / 1753 字，96 维足够且 CPU 秒级
DEFAULT = dict(dim=96, window=5, min_count=5, power=0.75, shift=1.0)


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


# ---------------- 语料（TI1：本机已落盘，零网络） ----------------
def load_corpus(path=CORPUS):
    """从本机 kb_docs.json 抽取中文文本行（只取 text 字段，零网络）。"""
    if not os.path.exists(path):
        raise FileNotFoundError("本机语料不存在: %s" % path)
    data = json.load(open(path, encoding="utf-8"))
    texts = []
    for row in data:
        if isinstance(row, dict):
            t = row.get("text")
            if isinstance(t, str) and CJK.search(t):
                texts.append(t)
    return texts


def _char_seq(text):
    return [c for c in text if CJK.match(c)]


# ---------------- 训练：共现计数 → PPMI → 截断 SVD ----------------
def build_cooccurrence(texts, window=5, min_count=5, power=0.75):
    """统计字符共现计数矩阵。返回 (vocab, cooc, char_count)。

    - 先按字频过滤 min_count，控制词表规模与噪声。
    - 窗口内共现按距离加权 1/dist（越近权重越高），power 对计数做幂压缩（抑制高频虚词）。
    """
    counter = Counter()
    seqs = []
    for t in texts:
        s = _char_seq(t)
        seqs.append(s)
        counter.update(s)
    vocab = [c for c, n in counter.most_common() if n >= min_count]
    w2i = {c: i for i, c in enumerate(vocab)}
    V = len(vocab)
    cooc = np.zeros((V, V), dtype=np.float64)
    for s in seqs:
        ids = [w2i[c] for c in s if c in w2i]
        L = len(ids)
        for i, ci in enumerate(ids):
            lo = max(0, i - window)
            hi = min(L, i + window + 1)
            for j in range(lo, hi):
                if j == i:
                    continue
                d = abs(i - j)
                cooc[ci, ids[j]] += 1.0 / d
    # 对称化（共现无方向）+ 幂压缩
    cooc = cooc + cooc.T
    cooc = np.power(cooc, power)
    return vocab, cooc, dict(counter)


def ppmi(cooc, shift=1.0):
    """正逐点互信息矩阵：PMI = log( P(i,j) / (P(i)P(j)) )，负值截断为 0。"""
    total = cooc.sum()
    row = cooc.sum(axis=1, keepdims=True)
    col = cooc.sum(axis=0, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        pmi = np.log((cooc * total) / (row * col + 1e-12) + 1e-12)
    pmi = np.maximum(pmi - math.log(shift) if shift > 1 else pmi, 0.0)
    pmi[~np.isfinite(pmi)] = 0.0
    return pmi


def fit_vectors(pmi, dim=96):
    """截断 SVD：U[:, :dim] * sqrt(S[:dim]) 作为字符向量，再 L2 归一化。"""
    U, S, _ = np.linalg.svd(pmi, full_matrices=False)
    k = min(dim, len(S))
    vecs = U[:, :k] * np.sqrt(S[:k])
    norm = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
    vecs = vecs / norm
    return vecs, [round(float(s), 6) for s in S[:k]]


# ---------------- 模型文件：版本 + 指纹 + 原子写 + 校验 ----------------
def _fingerprint(vocab, vectors, cfg, corpus_chars, corpus_docs):
    core = {
        "schema": SCHEMA, "vocab": vocab,
        "vectors": [[round(float(x), 6) for x in row] for row in vectors],
        "cfg": cfg, "corpus_chars": corpus_chars, "corpus_docs": corpus_docs,
    }
    blob = json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def save(vocab, vectors, char_count, cfg, corpus_docs, report, path=MODEL_PATH):
    corpus_chars = int(sum(char_count.values()))
    vecs6 = [[round(float(x), 6) for x in row] for row in vectors]
    payload = {
        "schema": SCHEMA, "version": VERSION, "created_at": _now(),
        "source": "本机投喂语料 kb_docs.json（会话对话，零网络/零外部数据集）",
        "method": "共现计数(距离加权) → PPMI → 截断SVD → L2归一化",
        "corpus_docs": corpus_docs, "corpus_chars": corpus_chars,
        "vocab_size": len(vocab), "char_count": char_count,
        "cfg": cfg, "vocab": vocab, "vectors": vecs6,
        "singular_values": report.get("singular_values"),
        "honesty": ("字符共现分布向量；近邻=共现相似而非同义；非语义理解/AGI/通用大模型；"
                    "不保证事实真伪；零外部模型/零积分。"),
    }
    payload["fingerprint"] = _fingerprint(vocab, vecs6, cfg, corpus_chars, corpus_docs)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    # 报告单独落盘（不含向量，便于审计）
    rep = {k: v for k, v in payload.items() if k not in ("vectors", "vocab", "char_count")}
    rep.update({k: v for k, v in report.items() if k != "singular_values"})
    rep["fingerprint"] = payload["fingerprint"]
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return payload


def load(path=MODEL_PATH):
    if not os.path.exists(path):
        raise FileNotFoundError("模型文件不存在: %s（请先 --train）" % path)
    p = json.load(open(path, encoding="utf-8"))
    if p.get("schema") != SCHEMA:
        raise ValueError("模型 schema 不符: %s" % p.get("schema"))
    want = _fingerprint(p["vocab"], p["vectors"], p["cfg"],
                        p["corpus_chars"], p["corpus_docs"])
    if p.get("fingerprint") != want:
        raise ValueError("模型指纹校验失败：文件可能被篡改或截断")
    return p


def manifest(path=MODEL_PATH):
    p = load(path)
    return {k: p.get(k) for k in (
        "schema", "version", "created_at", "source", "method", "corpus_docs",
        "corpus_chars", "vocab_size", "cfg", "fingerprint", "honesty")}


# ---------------- 查询接口：近邻 / 相似度 / 构词搭配 ----------------
def _vecs(p):
    return np.asarray(p["vectors"], dtype=np.float64)


def neighbors(chars, k=8, path=MODEL_PATH):
    p = load(path)
    vecs = _vecs(p)
    vocab = p["vocab"]
    w2i = {c: i for i, c in enumerate(vocab)}
    out = {}
    for ch in chars:
        if ch not in w2i:
            out[ch] = {"in_vocab": False}
            continue
        i = w2i[ch]
        sim = vecs @ vecs[i]
        sim[i] = -2
        top = np.argsort(-sim)[:k]
        out[ch] = {
            "in_vocab": True,
            "neighbors": [{"char": vocab[int(t)], "cos": round(float(sim[t]), 3)} for t in top],
        }
    return out


def similarity(pairs, path=MODEL_PATH):
    p = load(path)
    vecs = _vecs(p)
    w2i = {c: i for i, c in enumerate(p["vocab"])}
    out = {}
    for a, b in pairs:
        if a in w2i and b in w2i:
            out[a + "~" + b] = round(float(vecs[w2i[a]] @ vecs[w2i[b]]), 3)
        else:
            out[a + "~" + b] = None
    return out


# ---------------- 诚实评估：共现 vs 随机基线 ----------------
def evaluate(p, path=MODEL_PATH):
    """用构词搭配对 vs 随机字对验证共现信号是否真实存在（非语义理解）。"""
    vecs = _vecs(p)
    vocab = p["vocab"]
    w2i = {c: i for i, c in enumerate(vocab)}
    # 从语料里抽真实相邻字对（共现正样本）与随机字对（负样本）
    texts = load_corpus()
    real_pairs = []
    for t in texts[:4000]:
        s = _char_seq(t)
        for a, b in zip(s, s[1:]):
            if a in w2i and b in w2i and a != b:
                real_pairs.append((a, b))
        if len(real_pairs) >= 2000:
            break
    rng = np.random.default_rng(SEED)
    real_sim = [float(vecs[w2i[a]] @ vecs[w2i[b]]) for a, b in real_pairs[:2000]]
    rand_sim = []
    for _ in range(2000):
        i, j = rng.integers(0, len(vocab), size=2)
        rand_sim.append(float(vecs[i] @ vecs[j]))
    return {
        "method": "真实相邻字对 vs 随机字对的余弦相似度均值差",
        "real_pair_mean": round(float(np.mean(real_sim)), 4),
        "random_pair_mean": round(float(np.mean(rand_sim)), 4),
        "lift": round(float(np.mean(real_sim) - np.mean(rand_sim)), 4),
        "real_pairs": len(real_sim), "random_pairs": len(rand_sim),
        "note": "差值>0说明向量编码了共现统计；这是共现信号证据，非语义理解证据。",
    }


# ---------------- 训练主流程 ----------------
def train(dim=96, window=5, min_count=5, power=0.75, shift=1.0, demo=True):
    t0 = time.time()
    cfg = dict(dim=dim, window=window, min_count=min_count, power=power, shift=shift, seed=SEED)
    texts = load_corpus()
    vocab, cooc, char_count = build_cooccurrence(texts, window, min_count, power)
    print(f"[语料] 中文文本 {len(texts)} 行 / 出现字符总数 {sum(char_count.values())} / 不同字符 {len(char_count)}")
    print(f"[词表] min_count={min_count} 后 {len(vocab)} 字")
    pmi = ppmi(cooc, shift)
    vecs, S = fit_vectors(pmi, dim)
    print(f"[训练] PPMI→SVD 完成，向量 {vecs.shape}，耗时 {time.time()-t0:.1f}s")
    report = {"singular_values": S, "elapsed_sec": round(time.time() - t0, 1),
              "device": "cpu", "numpy": np.__version__}
    payload = save(vocab, vecs, char_count, cfg, len(texts), report)
    ev = evaluate(payload)
    print(f"[评估] 真实相邻字对 {ev['real_pair_mean']} vs 随机 {ev['random_pair_mean']} / lift {ev['lift']}")
    if demo:
        print_demo(payload)
    print(f"[落盘] {MODEL_PATH} / {REPORT_PATH} / 指纹 {payload['fingerprint'][:16]}…")
    return payload


def print_demo(p):
    probes = ["神", "网", "计", "学", "电", "脑", "数", "据", "图", "像", "模", "型"]
    nb = neighbors(probes, k=6)
    print("\n=== 字符共现向量近邻（共现相似，非同义）===")
    for ch in probes:
        r = nb[ch]
        if r.get("in_vocab"):
            print(f"  {ch}: " + ", ".join(f"{x['char']}({x['cos']})" for x in r["neighbors"]))
    sim = similarity([("神", "经"), ("网", "络"), ("计", "算"), ("数", "据"), ("神", "络")])
    print("  相似度:", sim)


def stat():
    if not os.path.exists(MODEL_PATH):
        return {"trained": False}
    m = manifest()
    m["trained"] = True
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--stat", action="store_true")
    ap.add_argument("--dim", type=int, default=DEFAULT["dim"])
    ap.add_argument("--window", type=int, default=DEFAULT["window"])
    ap.add_argument("--min-count", type=int, default=DEFAULT["min_count"])
    ap.add_argument("--power", type=float, default=DEFAULT["power"])
    ap.add_argument("--shift", type=float, default=DEFAULT["shift"])
    a = ap.parse_args()
    if a.train:
        train(a.dim, a.window, a.min_count, a.power, a.shift)
    elif a.demo:
        print_demo(load())
    elif a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2))
    else:
        train(a.dim, a.window, a.min_count, a.power, a.shift)


if __name__ == "__main__":
    main()

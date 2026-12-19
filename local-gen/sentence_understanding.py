#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""句子级语义理解引擎（本机 CPU 自举，零外部模型/零积分）

在已训练的 word2vec 词向量之上，用馆藏真实「description ↔ topics」正样本对
做 InfoNCE 对比学习，训练一个句子编码器：把整段描述编码成语义向量。
- 词向量固定复用 semantic-brain/vectors.npy（分布式语义已验证）
- 仅训练轻量投影层 W + LayerNorm（对比学习对齐"同一仓库的两种文本视图"）
- 全库仓库编码入库，提供语义检索：一句自然语言 → 最相关的真实仓库

输出落盘可审计：sentence_encoder.pt / sentence_index.npy / sentence_index.json / sentence_report.json
"""
import os, re, json, math, argparse, time
from datetime import datetime, timezone, timedelta
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output", "sentence-brain")
W2V_DIR = os.path.join(BASE, "output", "semantic-brain")
ASSETS = json_path = os.path.join(BASE, "output", "github-assets", "github_assets.json")

ENC_PT = os.path.join(OUT, "sentence_encoder.pt")
IDX_NPY = os.path.join(OUT, "sentence_index.npy")
IDX_JSON = os.path.join(OUT, "sentence_index.json")
REPORT = os.path.join(OUT, "sentence_report.json")

TOKEN_RE = re.compile(r"[a-z]+[0-9]*|[0-9]+")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def tokenize(s):
    return TOKEN_RE.findall((s or "").lower())


def load_w2v():
    vecs = np.load(os.path.join(W2V_DIR, "vectors.npy")).astype(np.float32)
    vocab = json.load(open(os.path.join(W2V_DIR, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    return vecs, w2i


def load_corpus(limit=0):
    """递归收集所有带 full_name+description 的仓库条目，full_name 去重。"""
    d = json.load(open(ASSETS, encoding="utf-8"))
    assets = d.get("assets", {})
    seen = set()
    rows = []

    def walk(o, cat=""):
        if isinstance(o, dict):
            if "full_name" in o and "description" in o:
                fn = o.get("full_name")
                desc = o.get("description") or ""
                topics = o.get("topics") or []
                if isinstance(topics, (list, tuple)) and fn and fn not in seen and desc.strip():
                    seen.add(fn)
                    rows.append({"full_name": fn, "desc": desc, "topics": list(topics),
                                 "cat": cat, "stars": o.get("stargazers_count", 0),
                                 "url": o.get("html_url", "")})
                return
            for k, v in o.items():
                walk(v, cat or (k if k in ("papers", "code", "skills", "videos", "images") else cat))
        elif isinstance(o, list):
            for v in o:
                walk(v, cat)

    walk(assets)
    if limit and len(rows) > limit:
        rows = rows[:limit]
    return rows


def build_idf(rows, w2i):
    """文档频率 IDF（基于 description 语料）。"""
    df = {}
    n = 0
    for r in rows:
        n += 1
        toks = set(tokenize(r["desc"]))
        for t in toks:
            if t in w2i:
                df[t] = df.get(t, 0) + 1
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
    return idf


def sent_vec(text, vecs, w2i, idf, fallback):
    toks = tokenize(text)
    idxs = []
    ws = []
    for t in toks:
        i = w2i.get(t)
        if i is not None:
            idxs.append(i)
            ws.append(idf.get(t, 1.0))
    if not idxs:
        return fallback.copy()
    V = vecs[idxs]
    W = np.asarray(ws, dtype=np.float32)[:, None]
    return (V * W).sum(0) / W.sum()


class Projector(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.W = nn.Parameter(torch.eye(dim))
        self.ln = nn.LayerNorm(dim)

    def forward(self, x):
        return F.normalize(self.ln(x @ self.W), dim=-1)


def encode_all(vecs_np, model, batch=4096):
    model.eval()
    out = []
    with torch.no_grad():
        x = torch.from_numpy(vecs_np)
        for i in range(0, len(x), batch):
            out.append(model(x[i:i + batch]).numpy())
    return np.vstack(out).astype(np.float32)


def train(args):
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    vecs, w2i = load_w2v()
    dim = vecs.shape[1]
    # 全局词向量均值作为空句回退
    fallback = vecs.mean(0)
    rows = load_corpus(limit=args.limit)
    # 只保留 topics 非空（可构造正样本对）
    pair_rows = [r for r in rows if r["topics"]]
    print(f"[语料] 仓库 {len(rows)} 条，含 topics 可做对比对 {len(pair_rows)} 条，词向量 {vecs.shape}")

    idf = build_idf(rows, w2i)
    print(f"[IDF] 覆盖词条 {len(idf)}，耗时 {time.time()-t0:.1f}s")

    # 预计算句向量（numpy，快）
    D = np.vstack([sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in pair_rows]).astype(np.float32)
    T = np.vstack([sent_vec(" ".join(r["topics"]), vecs, w2i, idf, fallback) for r in pair_rows]).astype(np.float32)
    # L2 归一化输入
    D = D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-8)
    T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-8)

    model = Projector(dim)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    Dt, Tt = torch.from_numpy(D), torch.from_numpy(T)
    n = len(pair_rows)
    rng = np.random.RandomState(42)
    curve = []
    for ep in range(1, args.epochs + 1):
        perm = rng.permutation(n)
        tot = 0.0
        nb = 0
        for i in range(0, n, args.batch):
            idx = torch.from_numpy(perm[i:i + args.batch])
            pd = model(Dt[idx])
            pt = model(Tt[idx])
            logits = (pd @ pt.t()) / args.tau
            labels = torch.arange(len(idx))
            loss = (F.cross_entropy(logits, labels) + F.cross_entropy(logits.t(), labels)) / 2
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.detach())
            nb += 1
        curve.append(round(tot / nb, 4))
        print(f"[epoch {ep}/{args.epochs}] loss={curve[-1]:.4f}")

    torch.save({"W": model.W.detach(), "ln_weight": model.ln.weight.detach(),
                "ln_bias": model.ln.bias.detach(), "dim": dim, "idf": idf},
               ENC_PT)

    # 语义检索 demo：编码全库 description，测几条自然语言查询
    all_vecs = np.vstack([sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    all_vecs = all_vecs / (np.linalg.norm(all_vecs, axis=1, keepdims=True) + 1e-8)
    emb = encode_all(all_vecs, model)
    np.save(IDX_NPY, emb)
    # 索引元信息（供检索展示）
    meta = [{"full_name": r["full_name"], "cat": r["cat"], "stars": r["stars"],
             "desc": r["desc"][:160], "url": r["url"]} for r in rows]
    json.dump(meta, open(IDX_JSON, "w", encoding="utf-8"), ensure_ascii=False)

    # 句子相似度 + 语义检索实测
    demo = {}
    for q in args.demo:
        qv = sent_vec(q, vecs, w2i, idf, fallback)
        qv = qv / (np.linalg.norm(qv) + 1e-8)
        qe = encode_all(qv[None, :], model)[0]
        sims = emb @ qe
        top = np.argsort(-sims)[:5]
        demo[q] = [{"full_name": meta[j]["full_name"], "sim": round(float(sims[j]), 3),
                    "desc": meta[j]["desc"][:100]} for j in top]
        print(f"\n[检索] '{q}'")
        for j in top:
            print(f"  {sims[j]:.3f}  {meta[j]['full_name']} :: {meta[j]['desc'][:70]}")

    report = {
        "at": now(), "method": "词向量IDF加权池化 + 对比学习(InfoNCE)投影层，本机CPU自举",
        "corpus_repos": len(rows), "pairs": len(pair_rows), "dim": dim,
        "params": dim * dim + 2 * dim, "epochs": args.epochs, "batch": args.batch,
        "tau": args.tau, "lr": args.lr, "loss_curve": curve,
        "final_loss": curve[-1] if curve else None, "elapsed_sec": round(time.time() - t0, 1),
        "index_vectors": len(meta), "idf_terms": len(idf),
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "honesty": "句向量捕捉语料中共现与对比对齐的语义关联，可测句子相似度与语义检索；属分布式语义表示，能力随馆藏语料与词向量质量而定。",
        "demo": demo,
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[完成] 句向量 {len(meta)} 条入库，报告 {REPORT}，耗时 {time.time()-t0:.1f}s")


def rebuild_index(save=True):
    """用当前编码器 + 检查点内 idf 重建全库句向量索引，确保索引与权重同步。

    历史缺陷：索引 npy 与 encoder.pt 曾因分别训练而失配（自查询 rank 3 万+），
    导致 search() 全库检索失效。此函数统一从检查点恢复同一份权重/idf 重算索引，
    search() 与评测共用，保证检索空间与查询编码一致。纯 CPU，秒级完成。
    """
    if not os.path.exists(ENC_PT):
        return {"error": "句子编码器尚未训练"}
    vecs, w2i = load_w2v()
    fallback = vecs.mean(0)
    rows = load_corpus()
    ck = torch.load(ENC_PT, map_location="cpu", weights_only=True)
    model = Projector(ck["dim"])
    model.W.data = ck["W"]
    model.ln.weight.data = ck["ln_weight"]
    model.ln.bias.data = ck["ln_bias"]
    idf = ck["idf"]
    all_vecs = np.vstack([sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    all_vecs = all_vecs / (np.linalg.norm(all_vecs, axis=1, keepdims=True) + 1e-8)
    emb = encode_all(all_vecs, model)
    meta = [{"full_name": r["full_name"], "cat": r["cat"], "stars": r["stars"],
             "desc": r["desc"][:160], "url": r["url"]} for r in rows]
    if save:
        np.save(IDX_NPY, emb)
        json.dump(meta, open(IDX_JSON, "w", encoding="utf-8"), ensure_ascii=False)
    return {"emb": emb, "meta": meta, "n": len(meta)}


def stat():
    if not os.path.exists(REPORT):
        return {"trained": False}
    d = json.load(open(REPORT, encoding="utf-8"))
    return {"trained": True, "corpus_repos": d.get("corpus_repos"), "pairs": d.get("pairs"),
            "dim": d.get("dim"), "params": d.get("params"), "final_loss": d.get("final_loss"),
            "index_vectors": d.get("index_vectors"), "method": d.get("method"), "at": d.get("at")}


def search(query, top_k=5):
    """语义检索：一句自然语言 → 最相关真实仓库。"""
    if not (os.path.exists(ENC_PT) and os.path.exists(IDX_NPY)):
        return {"error": "句子编码器尚未训练"}
    vecs, w2i = load_w2v()
    ck = torch.load(ENC_PT, map_location="cpu", weights_only=True)
    model = Projector(ck["dim"])
    model.W.data = ck["W"]
    model.ln.weight.data = ck["ln_weight"]
    model.ln.bias.data = ck["ln_bias"]
    idf = ck["idf"]
    fallback = vecs.mean(0)
    qv = sent_vec(query, vecs, w2i, idf, fallback)
    qv = qv / (np.linalg.norm(qv) + 1e-8)
    qe = encode_all(qv[None, :], model)[0]
    emb = np.load(IDX_NPY)
    meta = json.load(open(IDX_JSON, encoding="utf-8"))
    sims = emb @ qe
    top = np.argsort(-sims)[:top_k]
    return {"query": query, "results": [
        {"full_name": meta[j]["full_name"], "similarity": round(float(sims[j]), 4),
         "category": meta[j]["cat"], "stars": meta[j]["stars"],
         "description": meta[j]["desc"], "url": meta[j]["url"]} for j in top]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--preset", default="final", choices=["small", "final"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--lr", type=float, default=0.01)
    ap.add_argument("--tau", type=float, default=0.07)
    ap.add_argument("--search", metavar="TEXT")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--demo", nargs="*", default=[
        "neural network for image classification",
        "reinforcement learning agent",
        "awesome list of papers",
        "web framework for building api",
    ])
    a = ap.parse_args()
    if a.search:
        print(json.dumps(search(a.search, a.top_k), ensure_ascii=False, indent=2))
        return 0
    if a.preset == "small":
        a.limit = a.limit or 6000
        a.epochs = min(a.epochs, 3)
    if a.train:
        train(a)
        return 0
    print(json.dumps(stat(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

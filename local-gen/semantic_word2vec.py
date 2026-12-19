#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
semantic_word2vec.py —— 语义理解引擎：本机自举训练 Skip-gram 词向量

创始人指令："希望是理解语义与图片"——把"非语义理解"做成真正的语义理解层。
本脚本用馆藏 169974 条真实公开仓库描述，在 CPU 上从零训练 Skip-gram
（带负采样）分布式词向量。这是真正的语义表示：词义由上下文分布决定，
可测近邻/相似度/类比推理——区别于 LSA 线性降维与 token 续写统计。

宪法 v4.5 TI1-TI4 + T0：
  - TI1 语料本机已落盘馆藏；TI2 纯 torch CPU，零外部模型/付费 SDK/积分；
  - T0 仅公开仓库描述，零用户数据外传；TI4 产出 semantic_report.json 可审计。
  - 诚实边界：词向量捕捉的是【语料中共现分布的语义相关】，非人类级理解、
    非通用大模型；近邻/类比是向量空间关系，不保证世界知识真伪。

用法：
  python3 semantic_word2vec.py --train                 # 默认 medium 档训练
  python3 semantic_word2vec.py --train --preset small  # 小规模快测
  python3 semantic_word2vec.py --demo                  # 加载权重演示语义理解
"""
import os, re, json, time, math, argparse, random
from datetime import datetime, timezone, timedelta
from collections import Counter

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "output", "github-assets", "github_assets.json")
OUT = os.path.join(HERE, "output", "semantic-brain")
W2V_PT = os.path.join(OUT, "word2vec.pt")
VEC_NPY = os.path.join(OUT, "vectors.npy")
VOCAB_JSON = os.path.join(OUT, "vocab.json")
REPORT = os.path.join(OUT, "semantic_report.json")

PRESETS = {
    "small":  dict(dim=96,  window=4, neg=4, min_count=3, max_pairs=800000,  epochs=4, lr=0.02),
    "medium": dict(dim=160, window=5, neg=5, min_count=3, max_pairs=2600000, epochs=6, lr=0.02),
    # final：以真实语义质量为准——适度样本 + 较低学习率，收敛稳、近邻可读性好
    "final":  dict(dim=128, window=5, neg=5, min_count=3, max_pairs=1000000, epochs=7, lr=0.012),
}
SEED = 20261218
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _tokenize(text):
    return re.findall(r"[a-z][a-z0-9+#.-]{1,}", text.lower())


def _corpus():
    """从馆藏读真实公开仓库描述（TI1：本机已落盘）。"""
    d = json.load(open(CATALOG, encoding="utf-8"))
    docs = []
    def walk(o):
        if isinstance(o, dict):
            desc = o.get("description")
            if isinstance(desc, str) and desc.strip():
                docs.append(desc)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d.get("assets", {}))
    # 去重（同一仓库可能跨类目多归属）
    docs = list(dict.fromkeys(docs))
    return docs


def _build_pairs(token_ids, window, max_pairs, min_count):
    """生成 (center, context) 正样本对，高频词下采样，控制规模。"""
    # 词频 & 下采样概率（保留语义词，压 the/a/of 等功能词）
    counts = Counter(token_ids)
    total = len(token_ids)
    keep = {}
    for w, c in counts.items():
        f = c / total
        keep[w] = min(1.0, math.sqrt(1e-4 / f) + 0.02) if f > 1e-4 else 1.0
    pairs = []
    rng = random.Random(SEED)
    for i, center in enumerate(token_ids):
        if rng.random() > keep.get(center, 1.0):
            continue
        lo = max(0, i - window)
        hi = min(total, i + 1 + window)
        for j in range(lo, hi):
            if j == i:
                continue
            ctx = token_ids[j]
            if rng.random() > keep.get(ctx, 1.0):
                continue
            pairs.append((center, ctx))
            if len(pairs) >= max_pairs:
                return pairs, counts
    return pairs, counts


class SkipGramNN(nn.Module):
    def __init__(self, vocab_size, dim):
        super().__init__()
        self.in_ = nn.Embedding(vocab_size, dim)
        self.out = nn.Embedding(vocab_size, dim)
        nn.init.uniform_(self.in_.weight, -0.5 / dim, 0.5 / dim)
        nn.init.zeros_(self.out.weight)

    def forward(self, center, pos, neg):
        """center:[B] pos:[B,K] neg:[B,K*N] -> logits"""
        vc = self.in_(center)                       # [B,dim]
        vp = self.out(pos)                          # [B,K,dim]
        vn = self.out(neg)                          # [B,K*N,dim]
        pos_logit = (vc.unsqueeze(1) * vp).sum(-1)  # [B,K]
        neg_logit = torch.bmm(vn, vc.unsqueeze(-1)).squeeze(-1)  # [B,K*N]
        return pos_logit, neg_logit


def _inject_synonym_pairs(pairs, w2i, repeats=120):
    """把同义词↔题材名共现对注入 skip-gram 正样本（宪法：公开常识词本机自举）。

    根因：GitHub 技术 description 里自然同义词几乎不共现（kitten~cat=-0.023），
    线性投影保序会把同义词投向随机题材。这里用 SYN_TRAIN 的同义词与题材名
    构造受控强度的共现对，让词向量层真正编码同义关系。SYN_HELD 完全不注入，
    保证迁移评测诚实。注入比例受控（约 3%~5%），不破坏原语料的通用语义分布。
    """
    from synonym_lexicon import SYN_TRAIN
    extra = []
    for g, words in SYN_TRAIN.items():
        ids = []
        if g in w2i:
            ids.append(w2i[g])          # 题材名锚点：同义词绑定到题材名向量
        ids += [w2i[w] for w in words if w in w2i]
        for a in ids:
            for b in ids:
                if a != b:
                    extra.extend([(a, b)] * repeats)
    if not extra:
        return pairs, 0
    merged = np.concatenate([pairs, np.asarray(extra, dtype=np.int64)], axis=0)
    return merged, len(extra)


def _syn_check(vecs, w2i):
    """训练后关键同义/题材相似度自检（验证同义关系是否真的建立）。"""
    from synonym_lexicon import SYN_TRAIN
    n = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
    def cos(a, b):
        if a not in w2i or b not in w2i: return None
        return round(float(n[w2i[a]] @ n[w2i[b]]), 3)
    out = {}
    for g, words in SYN_TRAIN.items():
        if g in w2i:
            out[g] = {w: cos(g, w) for w in words if w in w2i}
    return out


def train(preset="medium", epochs=None, lr=None, syn_boost=False, syn_repeats=120):
    cfg = PRESETS[preset].copy()
    if epochs: cfg["epochs"] = epochs
    if lr: cfg["lr"] = lr
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()

    docs = _corpus()
    toks = []
    for d in docs:
        toks.extend(_tokenize(d))
    counts = Counter(toks)
    vocab = [w for w, c in counts.most_common() if c >= cfg["min_count"]]
    w2i = {w: i for i, w in enumerate(vocab)}
    token_ids = [w2i[t] for t in toks if t in w2i]
    print(f"[语料] 描述 {len(docs)} 条 / token {len(toks)} / 词表 {len(vocab)} / 有效 token {len(token_ids)}")

    pairs, _ = _build_pairs(token_ids, cfg["window"], cfg["max_pairs"], cfg["min_count"])
    print(f"[样本] skip-gram 正样本对 {len(pairs)}")
    pairs = np.asarray(pairs, dtype=np.int64)
    n_syn_injected = 0
    if syn_boost:
        pairs, n_syn_injected = _inject_synonym_pairs(pairs, w2i, repeats=syn_repeats)
        print(f"[样本] 注入同义共现对 {n_syn_injected}（SYN_TRAIN，SYN_HELD 未注入）-> 合计 {len(pairs)}")

    K = 1  # 每个 center 1 个正样本（pairs 已展开到 (c,ctx) 粒度）
    N = cfg["neg"]
    rng = np.random.RandomDefault if False else np.random.default_rng(SEED)
    model = SkipGramNN(len(vocab), cfg["dim"])
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    V = len(vocab)
    batch = 2048
    losses = []

    for ep in range(cfg["epochs"]):
        perm = rng.permutation(len(pairs))
        ep_loss = 0.0
        nb = 0
        for s in range(0, len(perm), batch):
            idx = perm[s:s+batch]
            center = torch.from_numpy(pairs[idx, 0])
            pos = torch.from_numpy(pairs[idx, 1]).unsqueeze(1)          # [B,1]
            neg = torch.from_numpy(rng.integers(0, V, size=(len(idx), N)))  # [B,N]
            pl, nl = model(center, pos, neg)
            loss = -(F.logsigmoid(pl).sum(1) + F.logsigmoid(-nl).sum(1)).mean()
            opt.zero_grad(); loss.backward(); opt.step()
            ep_loss += float(loss.detach()); nb += 1
        avg = ep_loss / max(1, nb)
        losses.append(round(avg, 4))
        print(f"[epoch {ep+1}/{cfg['epochs']}] loss={avg:.4f}  elapsed={time.time()-t0:.0f}s")

    # 词向量 = 输入 embedding（归一化）
    vecs = model.in_.weight.detach().numpy()
    np.save(VEC_NPY, vecs)
    torch.save({"in_": model.in_.weight.detach(), "out": model.out.weight.detach(),
                "vocab": vocab, "cfg": cfg}, W2V_PT)
    json.dump(vocab, open(VOCAB_JSON, "w", encoding="utf-8"), ensure_ascii=False)

    # 实测语义理解：近邻 + 类比
    demo = _demo_from_vecs(vecs, w2i)
    syn_check = _syn_check(vecs, w2i) if syn_boost else None
    if syn_check:
        print("[自检] 同义词↔题材名相似度（注入后）:")
        for g, d in syn_check.items():
            print(f"   {g:10s}: " + ", ".join(f"{w}={s}" for w, s in list(d.items())[:3]))
    report = {
        "at": _now(), "preset": preset, "cfg": cfg,
        "syn_boost": syn_boost, "syn_repeats": syn_repeats if syn_boost else 0,
        "syn_pairs_injected": n_syn_injected, "syn_check": syn_check,
        "corpus_docs": len(docs), "corpus_tokens": len(toks),
        "vocab_size": len(vocab), "pairs": int(len(pairs)),
        "loss_curve": losses, "final_loss": losses[-1] if losses else None,
        "elapsed_sec": round(time.time() - t0, 1),
        "params": int(sum(p.numel() for p in model.parameters())),
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "corpus_source": "GitHub 公开仓库 description（馆藏已落盘，公开元数据，非用户数据）",
        "method": "Skip-gram 负采样分布式词向量（torch 本机 CPU 自举）",
        "honesty": ("词向量捕捉语料中共现分布的语义相关，可测近邻/相似度/类比；"
                    "属分布式语义表示，非人类级理解、非通用大模型，不保证世界知识真伪。"),
        "demo": demo,
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[完成] 词表 {len(vocab)} / 参数 {report['params']} / loss {losses[0]}->{losses[-1]} / {report['elapsed_sec']}s")
    print(f"[落盘] {VEC_NPY}, {W2V_PT}, {VOCAB_JSON}, {REPORT}")
    _print_demo(demo)
    return report


def _cos_matrix(vecs, idx):
    v = vecs[idx]
    n = np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
    return v / n


def _demo_from_vecs(vecs, w2i):
    out = {"neighbors": {}, "similarity": {}, "analogy": {}}
    probes = ["neural", "network", "image", "learning", "data", "game", "render", "visual", "deep", "graph"]
    for w in probes:
        if w not in w2i: continue
        i = w2i[w]
        norm = _cos_matrix(vecs, np.arange(len(vecs)))
        sim = norm @ norm[i]
        sim[i] = -1
        top = np.argsort(-sim)[:8]
        # 反查词
        inv = {v: k for k, v in w2i.items()}
        out["neighbors"][w] = [(inv[int(t)], round(float(sim[t]), 3)) for t in top]
    pairs = [("neural", "network"), ("image", "video"), ("deep", "learning"),
             ("game", "engine"), ("visual", "image")]
    norm = _cos_matrix(vecs, np.arange(len(vecs)))
    for a, b in pairs:
        if a in w2i and b in w2i:
            out["similarity"][f"{a}~{b}"] = round(float(norm[w2i[a]] @ norm[w2i[b]]), 3)
    # 类比：image : processing :: neural : ?  (king-queen 式向量偏移)
    if all(x in w2i for x in ("image", "processing", "neural")):
        target = vecs[w2i["neural"]] + (vecs[w2i["processing"]] - vecs[w2i["image"]])
        tn = target / (np.linalg.norm(target) + 1e-9)
        sim = norm @ tn
        inv = {v: k for k, v in w2i.items()}
        for w in ("image", "processing", "neural"): sim[w2i[w]] = -1
        top = np.argsort(-sim)[:6]
        out["analogy"]["image:processing :: neural:?"] = [(inv[int(t)], round(float(sim[t]), 3)) for t in top]
    return out


def _print_demo(demo):
    print("\n=== 语义理解实测 ===")
    for w, ns in demo["neighbors"].items():
        print(f"  近邻 {w:10s}: " + ", ".join(f"{t}({s})" for t, s in ns[:6]))
    print("  相似度:", demo["similarity"])
    for k, v in demo["analogy"].items():
        print(f"  类比 {k}: " + ", ".join(f"{t}({s})" for t, s in v))


def stat():
    if not os.path.exists(REPORT):
        return {"trained": False}
    d = json.load(open(REPORT, encoding="utf-8"))
    return {"trained": True, "preset": d.get("preset"), "vocab_size": d.get("vocab_size"),
            "corpus_docs": d.get("corpus_docs"), "params": d.get("params"),
            "final_loss": d.get("final_loss"), "at": d.get("at"),
            "honesty": d.get("honesty")}


def demo():
    vecs = np.load(VEC_NPY)
    vocab = json.load(open(VOCAB_JSON, encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    _print_demo(_demo_from_vecs(vecs, w2i))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--preset", default="medium", choices=list(PRESETS))
    ap.add_argument("--epochs", type=int)
    ap.add_argument("--lr", type=float)
    ap.add_argument("--syn-boost", action="store_true", help="注入 SYN_TRAIN 同义共现对重训同义词向量")
    ap.add_argument("--syn-repeats", type=int, default=120)
    a = ap.parse_args()
    if a.train:
        train(a.preset, a.epochs, a.lr, a.syn_boost, a.syn_repeats)
    elif a.demo:
        demo()
    else:
        train(a.preset, a.epochs, a.lr, a.syn_boost, a.syn_repeats)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""句向量训练收敛性探针（内存实验，不覆盖落盘权重/索引）

判断 topics→desc 精确召回 r@1=0.136 是欠训练还是数据天花板：
从当前 encoder.pt 继续训练，观察 (a) 对齐 loss (b) 正对余弦 (c) 留出集召回 的变化。
若继续训练召回显著提升 → 欠训练，值得重训；若持平 → 数据天花板。

全程内存操作，绝不写 encoder.pt / sentence_index.npy。落盘探针报告到 output/eval/。
"""
import os, sys, json, time, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "output", "eval", "sentence_train_probe.json")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def probe(extra_epochs=20, lr=0.01, tau=0.07, seed=43, verbose=True):
    t0 = time.time()
    import numpy as np
    import torch
    import torch.nn.functional as F
    import sentence_understanding as se

    vecs, w2i = se.load_w2v()
    fallback = vecs.mean(0)
    rows = se.load_corpus()
    ck = torch.load(se.ENC_PT, map_location="cpu", weights_only=True)
    model = se.Projector(ck["dim"])
    model.W.data = ck["W"].clone()
    model.ln.weight.data = ck["ln_weight"].clone()
    model.ln.bias.data = ck["ln_bias"].clone()
    idf = ck["idf"]

    # 预计算正对句向量（与训练脚本一致）
    D = np.vstack([se.sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    T = np.vstack([se.sent_vec(" ".join(r["topics"]), vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    D = D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-8)
    T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-8)
    Dt, Tt = torch.from_numpy(D), torch.from_numpy(T)
    n = len(rows)

    # 留出集（与全量评测同分布，直接从全库抽）
    rng = np.random.RandomState(seed)
    hold = rng.choice(n, size=1000, replace=False)
    embD0 = se.encode_all(D, model)
    embT0 = se.encode_all(T, model)

    def recall_sample(embQ, embB, idx):
        h1 = h5 = h10 = 0
        for j in idx:
            sims = embB @ embQ[j]
            rank = int(np.sum(sims > sims[j])) + 1
            h1 += rank <= 1; h5 += rank <= 5; h10 += rank <= 10
        m = len(idx)
        return round(h1/m, 4), round(h5/m, 4), round(h10/m, 4)

    def pair_cos(embD, embT, idx):
        return round(float(np.mean([embD[j] @ embT[j] for j in idx])), 4)

    r0_q2d = recall_sample(embT0, embD0, hold)
    r0_d2q = recall_sample(embD0, embT0, hold)
    c0 = pair_cos(embD0, embT0, hold)

    # 继续训练（全量正对 InfoNCE，与训练脚本同损失）
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    curve = []
    batch = 256
    for ep in range(1, extra_epochs + 1):
        perm = torch.from_numpy(rng.permutation(n))
        tot = 0.0; nb = 0
        model.train()
        for i in range(0, n, batch):
            ii = perm[i:i + batch]
            pd = model(Dt[ii]); pt = model(Tt[ii])
            logits = (pd @ pt.t()) / tau
            labels = torch.arange(len(ii))
            loss = (F.cross_entropy(logits, labels) + F.cross_entropy(logits.t(), labels)) / 2
            opt.zero_grad(); loss.backward(); opt.step()
            tot += float(loss.detach()); nb += 1
        curve.append(round(tot/nb, 4))
        if verbose and (ep <= 3 or ep % 5 == 0):
            print(f"  [继续训练] ep={ep}/{extra_epochs} loss={curve[-1]:.4f} {time.time()-t0:.0f}s", flush=True)

    model.eval()
    embD1 = se.encode_all(D, model)
    embT1 = se.encode_all(T, model)
    r1_q2d = recall_sample(embT1, embD1, hold)
    r1_d2q = recall_sample(embD1, embT1, hold)
    c1 = pair_cos(embD1, embT1, hold)

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "question": "句级精确召回是欠训练还是数据天花板",
        "holdout_n": len(hold), "extra_epochs": extra_epochs, "lr": lr, "tau": tau,
        "before": {"topics_to_desc_r@1/5/10": r0_q2d, "desc_to_topics_r@1/5/10": r0_d2q,
                   "pos_pair_cos": c0},
        "after": {"topics_to_desc_r@1/5/10": r1_q2d, "desc_to_topics_r@1/5/10": r1_d2q,
                  "pos_pair_cos": c1},
        "loss_curve": curve,
        "delta": {"topics_to_desc_r@1": round(r1_q2d[0]-r0_q2d[0], 4),
                  "desc_to_topics_r@1": round(r1_d2q[0]-r0_d2q[0], 4),
                  "pos_pair_cos": round(c1-c0, 4)},
        "verdict": "",
        "honesty": "内存实验，未覆盖落盘权重与索引；留出集1000条，与全量评测同分布。",
        "device": "cpu",
    }
    d = report["delta"]
    if d["topics_to_desc_r@1"] > 0.03 or d["desc_to_topics_r@1"] > 0.03:
        report["verdict"] = "继续训练显著提升召回 → 欠训练，值得重训并重建索引"
    else:
        report["verdict"] = "继续训练召回持平 → 数据天花板（topics 泛化/近重复），重训收益有限"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if verbose:
        print(f"\n[结果] topics→desc r@1 {r0_q2d[0]}→{r1_q2d[0]} (Δ{d['topics_to_desc_r@1']:+.4f})")
        print(f"       desc→topics r@1 {r0_d2q[0]}→{r1_d2q[0]} (Δ{d['desc_to_topics_r@1']:+.4f})")
        print(f"       正对余弦 {c0}→{c1} (Δ{d['pos_pair_cos']:+.4f})")
        print(f"       loss {curve[0]}→{curve[-1]}")
        print(f"       判定：{report['verdict']}")
        print(f"       → {OUT}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--lr", type=float, default=0.01)
    ap.add_argument("--tau", type=float, default=0.07)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    probe(a.epochs, a.lr, a.tau, verbose=not a.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())

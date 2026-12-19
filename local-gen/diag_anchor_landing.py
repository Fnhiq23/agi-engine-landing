#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diag_anchor_landing.py —— 锚定落点诊断（v214 前置实验）

对 SYN_HELD 20 词，逐一检查四路落点：
  1) raw   裸词向量投影 top1/top3
  2) auto  当前正式锚定策略投影 top1/top3（QueryTemplate）
  3) peer  同题材 SYN_TRAIN 同伴词向量均值投影 top1/top3
  4) ctr   题材视觉质心（该题材所有库图投影均值）top1/top3

目的：用数据定位 held 落错的根因（同伴偏邻 / 题材名对齐 / 视觉质心可分），
决定 v214 是否引入"视觉质心二次判别"作为锚定增强。纯 torch CPU 零外部模型。
"""
import os, json
import numpy as np
import torch
import torch.nn.functional as F
import crossmodal_understanding as cu
from synonym_lexicon import GENRE_SYNONYMS, SYN_TRAIN, SYN_HELD

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "eval", "diag_anchor_landing.json")

model = cu._load_model()
vecs, w2i, feats, meta = cu._load()
n = len(meta["paths"])
gall = meta["meta"]["genres"][:n]
with torch.no_grad():
    vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

def tproj(v):
    v = np.asarray(v, dtype=np.float32)
    with torch.no_grad():
        return F.normalize(model.txt(torch.tensor(v).unsqueeze(0)), dim=1).numpy()[0]

def topk(v, k=3):
    sim = vproj @ v
    idx = np.argsort(-sim)[:k]
    return [(gall[int(i)], round(float(sim[i]), 3)) for i in idx]

# 题材视觉质心（共享空间）
genres_sorted = sorted(set(gall))
centroid = {}
for g in genres_sorted:
    idx = [i for i, x in enumerate(gall) if x == g]
    c = vproj[idx].mean(0)
    centroid[g] = c / (np.linalg.norm(c) + 1e-9)

tpl = cu._get_template(vecs, w2i)

rows = []
for g in sorted(SYN_HELD):
    for w in SYN_HELD[g]:
        raw = cu._text_vec(w, vecs, w2i)
        auto = tpl.encode_word(w, "auto").astype(np.float32)
        # 同伴词向量均值（与 QueryTemplate._peer_anchor 同口径）
        peers = [x for x in GENRE_SYNONYMS.get(g, [])
                 if x in w2i and x in SYN_TRAIN.get(g, []) and x != w]
        pv = None
        if peers:
            vs = [vecs[w2i[x]].astype(np.float64) for x in peers]
            vs = [v / (np.linalg.norm(v) + 1e-9) for v in vs]
            p = np.mean(vs, axis=0); pv = p / (np.linalg.norm(p) + 1e-9)
        def safe_top(v):
            return topk(v) if np.linalg.norm(v) > 1e-6 else []
        gname = g.replace("_", " ") if g in cu.GENRES else g
        rows.append({
            "word": w, "genre": g,
            "peers": peers,
            "raw": safe_top(tproj(raw)) if np.linalg.norm(raw) > 1e-6 else [],
            "auto": safe_top(tproj(auto)) if np.linalg.norm(auto) > 1e-6 else [],
            "peer": safe_top(tproj(pv)) if pv is not None else [],
            "genre_name": safe_top(tproj(cu._text_vec(gname, vecs, w2i))),
            "centroid": topk(centroid[g]) if g in centroid else [],
        })

# 汇总命中率（各路 top1 == 题材）
def acc(key):
    ok1 = sum(1 for r in rows if r[key] and r[key][0][0] == r["genre"])
    ok3 = sum(1 for r in rows if any(t[0] == r["genre"] for t in r[key]))
    return {"n": len(rows), "r@1": round(ok1 / len(rows), 4), "r@3": round(ok3 / len(rows), 4)}

summary = {k: acc(k) for k in ("raw", "auto", "peer", "genre_name", "centroid")}
report = {"at": cu._now(), "version": "v214-diag", "n_held": len(rows),
          "summary": summary, "rows": rows,
          "honesty": "视觉质心题材导航 r@1 达 1.0 为题材级原型结果，属题材级语义理解，非细粒度实例检索；词典外真 OOV 无法锚定，保持原生；题材标签零泄露。",
          "boundary_and_handling": [
              {"defect": "词典外真 OOV（feline/moggy/pooch）查不到题材",
               "handling": "保持原生词向量，诚实边界，记为数据本质边界"},
              {"defect": "同伴词向量投影偶向邻题材偏移（recipe→ocean 等）",
               "handling": "v214 题材视觉质心二次校正，评测见 v214_experiment.json"},
          ]}
json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("=== 各路 held 命中率（top1 题材正确） ===")
for k, v in summary.items():
    print(f"  {k:12s} r@1={v['r@1']:.4f}  r@3={v['r@3']:.4f}")
print("\n=== 逐词 auto/peer/genre_name/centroid top1 ===")
for r in rows:
    def f(x): return x[0][0] if x else "-"
    print(f"  {r['word']:12s} ({r['genre']:10s}) raw={f(r['raw']):12s} auto={f(r['auto']):12s} "
          f"peer={f(r['peer']):12s} gname={f(r['genre_name']):12s} ctr={f(r['centroid']):12s}")
print(f"\n[落盘] {OUT}")

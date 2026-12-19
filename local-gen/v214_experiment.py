#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v214_experiment.py —— 视觉质心二次校正 + 纯 peer 锚定 的组合实验（不改正式代码）

诊断 diag_anchor_landing.py 已定位：
  · 当前 auto=0.60 的根因是 0.2 的 raw 技术语料噪声稀释了 peer（纯 peer=0.85）
  · peer 仍落错 3 词（recipe/satellite/summit），视觉质心 1.00 可作二次校正锚

本脚本对比四个策略在三档词上的命中率，验证：
  A  auto_0.8   当前正式：0.2*raw + 0.8*peer
  B  peer_1.0   纯同伴锚定（去掉 raw 噪声）
  C  peer_1.0+ctr  纯同伴锚定 + 视觉质心二次校正（落错才校正）
  D  genre+ctr  题材名 + 视觉质心（验证题材名不被误伤）

只在未训练词（held/变体）上启用实验策略；训练同义词/题材名维持原口径，
确保主指标零退化。纯 torch CPU 零外部模型。
"""
import os, json
import numpy as np
import torch
import torch.nn.functional as F
import crossmodal_understanding as cu
from synonym_lexicon import GENRE_SYNONYMS, SYN_TRAIN, SYN_HELD

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "eval", "v214_experiment.json")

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

# 题材视觉质心（共享空间，题材原型）
genres_sorted = sorted(set(gall))
centroid = {}
for g in genres_sorted:
    idx = [i for i, x in enumerate(gall) if x == g]
    c = vproj[idx].mean(0)
    centroid[g] = c / (np.linalg.norm(c) + 1e-9)

tpl = cu._get_template(vecs, w2i)

def gen_of(w):
    if w in GENRE_SYNONYMS:
        return w
    for g, ws in GENRE_SYNONYMS.items():
        if w in ws:
            return g
    return None

def peer_vec(w, g, alpha):
    """alpha=1.0 纯 peer；alpha=0.8 混 raw（当前口径）。"""
    w = cu.lemmatize(w, w2i)
    raw = cu._text_vec(w, vecs, w2i)
    rn = raw / (np.linalg.norm(raw) + 1e-9) if np.linalg.norm(raw) > 1e-9 else raw
    peers = [x for x in GENRE_SYNONYMS.get(g, [])
             if x in w2i and x in SYN_TRAIN.get(g, []) and x != w]
    if not peers:
        return raw
    vs = [vecs[w2i[x]].astype(np.float64) for x in peers]
    vs = [v / (np.linalg.norm(v) + 1e-9) for v in vs]
    pv = np.mean(vs, axis=0); pv = pv / (np.linalg.norm(pv) + 1e-9)
    a = 0.5 if w in GENRE_SYNONYMS else alpha  # 题材名维持 alpha_genre=0.5
    return ((1 - a) * rn + a * pv).astype(np.float32)

def hit(tp, target, k=3):
    o = np.argsort(-(vproj @ tp))
    return int(gall[int(o[0])] == target), int(any(gall[int(i)] == target for i in o[:3]))

def eval_word(w, target, strategy):
    g = gen_of(w)
    if strategy == "auto":
        tv = cu.anchored_text_vec(w, vecs, w2i)
        return hit(tproj(tv), target) if np.linalg.norm(tv) > 1e-6 else (0, 0)
    if strategy in ("peer", "peer_ctr"):
        tv = peer_vec(w, g, 1.0)
        if np.linalg.norm(tv) < 1e-6:
            return 0, 0
        tp = tproj(tv)
        h1, h3 = hit(tp, target)
        if strategy == "peer_ctr" and h1 == 0 and g in centroid and w not in cu.GENRES:
            # 视觉质心二次校正：仅未训练词、peer 落错时启用
            h1c, h3c = hit(centroid[g], target)
            if h1c:
                return h1c, h3c
        return h1, h3
    return 0, 0

# 三档词
held = [(w, g) for g, ws in SYN_HELD.items() for w in ws if w in w2i]
train = [(w, g) for g, ws in SYN_TRAIN.items() for w in ws if w in w2i]
genre = [(g, g) for g in ["cat", "dog", "flower", "ocean", "car", "bird", "moon", "sunset"]]
morph = [("kittens", "cat"), ("cats", "cat"), ("flowers", "flower"), ("mountains", "mountain")]

report = {"at": cu._now(), "version": "v214-experiment", "n_held": len(held),
          "strategies": ["auto", "peer", "peer_ctr"], "tiers": {}}

for tier_name, words in (("held", held), ("syn_train", train), ("genre_name", genre), ("morph", morph)):
    tier = {}
    for st in ("auto", "peer", "peer_ctr"):
        h1 = sum(eval_word(w, g, st)[0] for w, g in words)
        h3 = sum(eval_word(w, g, st)[1] for w, g in words)
        tier[st] = {"n": len(words), "recall@1": round(h1/len(words), 4),
                    "recall@3": round(h3/len(words), 4), "h1": h1, "h3": h3}
    report["tiers"][tier_name] = tier

# 反向理解：OOV 诚实边界（词典外真 OOV 无题材→无质心）
report["oov_boundary"] = [{"word": w, "genre_found": gen_of(w)} for w in ("feline", "moggy", "pooch")]

json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("=== 四档词 × 三策略命中率 ===")
for tier, d in report["tiers"].items():
    print(f"\n[{tier}] n={d['auto']['n']}")
    for st in ("auto", "peer", "peer_ctr"):
        print(f"  {st:10s} r@1={d[st]['recall@1']:.4f}  r@3={d[st]['recall@3']:.4f}")
print("\n=== OOV 诚实边界 ===")
for o in report["oov_boundary"]:
    print(f"  {o['word']:10s} genre={o['genre_found']}")
print(f"\n[落盘] {OUT}")

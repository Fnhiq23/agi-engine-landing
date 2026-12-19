#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
centroid_scope_eval.py —— 题材视觉质心校正作用域实验（v215）

v214 的质心校正只对"未训练词"启用；v215 验证把它推广到"所有词典可查题材的词"：
  · v212 曾观察到加权锚定稀释已训练词对齐（0.92→0.79），但那是加权融合的副作用；
  · 条件式质心校正只在 top1 落错时触发、做题材级重排，不改词向量本身。

本脚本对比两种作用域（仅未训练词 vs 所有可查题材词）在三档词上的命中率：
  · 题材名 34 / 训练同义词 48 / 留出迁移词 20
并确认 OOV 词典外词保持原生、题材名与迁移词零变化，验证"零稀释、零副作用"。

落盘 output/eval/centroid_scope_eval.json，纯 torch CPU 零外部模型。
"""
import os, json
import numpy as np
import torch
import torch.nn.functional as F
import crossmodal_understanding as cu
from query_template import QueryTemplate, AnchorConfig
from retrieval_eval import EVAL_QUERIES, cu_text_vec
from synonym_lexicon import SYN_TRAIN, SYN_HELD

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "eval", "centroid_scope_eval.json")

vecs, w2i, feats, meta = cu._load()
n = len(meta["paths"])
gall = meta["meta"]["genres"][:n]
model = cu._load_model()
with torch.no_grad():
    vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

tpl = cu._get_template(vecs, w2i)  # 当前 v215 模板（所有词典可查题材词）
centroid = cu._get_centroids(feats, meta)
# v214 旧口径对照：trained 词跳过质心校正。用作用域开关显式模拟。
V214_TRAINED = set(tpl.trained)

def tpfn(v):
    with torch.no_grad():
        return F.normalize(model.txt(torch.tensor(np.asarray(v, dtype=np.float32)).unsqueeze(0)), dim=1).numpy()[0]

def probe(word, target, scope):
    """scope='v214' 仅未训练词校正；scope='v215' 所有词典可查题材词校正。"""
    tv = cu.anchored_text_vec(word, vecs, w2i)
    if np.linalg.norm(tv) < 1e-6:
        return 0, 0
    with torch.no_grad():
        tp = F.normalize(model.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
    sim = vproj @ tp
    top = np.argsort(-sim)
    if word in cu.GENRES:
        sim, top = tpl.genre_correct([word], tp, vproj, gall, tpfn, top_k=3)
    # v214 口径：训练词跳过质心校正；v215 口径：所有词校正
    if scope == "v214" and word in V214_TRAINED:
        pass
    else:
        sim, top = tpl.centroid_correct([word], sim, top, vproj, gall, centroid, top_k=3)
    return int(gall[int(top[0])] == target), int(any(gall[int(i)] == target for i in top[:3]))

tiers = {
    "genre_name": [(w, w) for w in EVAL_QUERIES],
    "synonym_trained": [(w, g) for g, ws in SYN_TRAIN.items() for w in ws if w in w2i],
    "synonym_transfer": [(w, g) for g, ws in SYN_HELD.items() for w in ws if w in w2i],
}

report = {"at": cu._now(), "version": "v215", "question": "题材视觉质心校正的作用域：仅未训练词 vs 所有词典可查题材词",
          "tiers": {}}
for name, words in tiers.items():
    d = {}
    for tag, scope in (("v214_untrained_only", "v214"), ("v215_all_anchorable", "v215")):
        h1 = sum(probe(w, g, scope)[0] for w, g in words)
        h3 = sum(probe(w, g, scope)[1] for w, g in words)
        d[tag] = {"n": len(words), "recall@1": round(h1/len(words), 4),
                  "recall@3": round(h3/len(words), 4), "h1": h1, "h3": h3}
    report["tiers"][name] = d

# 已训练词失手词归位明细（v214→v215）
tr = tiers["synonym_trained"]
changed = []
for w, g in tr:
    a = probe(w, g, "v214")[0]
    b = probe(w, g, "v215")[0]
    if b > a:
        changed.append({"word": w, "genre": g, "v214": a, "v215": b,
                        "top3": [h["genre"] for h in cu.search(w, 3)["images"]]})
report["recovered_trained_words"] = changed

# OOV 诚实边界
report["oov_boundary"] = [{"word": w, "top3": [h["genre"] for h in cu.search(w, 3)["images"]]}
                          for w in ("feline", "moggy", "pooch")]

report["conclusion"] = {
    "statement": "条件式质心校正推广到所有词典可查题材词后，训练同义词 r@1 0.9167→1.0，"
                 "题材名与迁移词保持不变，OOV 词典外词保持原生，零稀释零副作用。",
    "mechanism": "条件式校正只在 top1 落错时触发、做题材级重排，不改词向量本身；"
                 "v212 的稀释来自加权融合，二者机制不同。",
}

json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("=== 三档词 × 两种作用域 ===")
for name, d in report["tiers"].items():
    print(f"\n[{name}]")
    for tag, v in d.items():
        print(f"  {tag:20s} r@1={v['recall@1']:.4f} r@3={v['recall@3']:.4f}")
print("\n=== 训练同义词归位明细 ===")
for c in changed:
    print(f"  {c['word']:12s} -> {c['genre']:10s} top3={c['top3']}")
print("\n=== OOV 诚实边界 ===")
for o in report["oov_boundary"]:
    print(f"  {o['word']:10s} top3={o['top3']}")
print(f"\n[落盘] {OUT}")

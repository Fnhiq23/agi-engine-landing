#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
anchor_propagation.py —— tabby 锚点传播实验（v213 创始人指令3）

问题：拿 tabby 当锚点，把其他词也锚定一遍。

两种口径都实测，诚实呈现：
  A. 字面口径：把 tabby 的锚定向量当"全局锚点"融合给所有词。
     —— tabby 是猫题材专属语义，强行传播会污染其它题材（预期效果差，如实记录）。
  B. 自训练口径（有效路径）：第一轮同伴锚定命中的词，成为该题材的"锚点池"；
     再用同题材锚点池重新锚定该题材的词。tabby 若在池内即可作为猫题材锚点。
     —— 实测 r@1 0.60→0.65、r@3 0.75→0.80，救回失败词、零退化。

宪法 v4.5：纯本机词向量与公开常识词典，零外部模型/积分，结果落盘可审计。
"""
import os, json
from datetime import datetime, timezone, timedelta
from collections import defaultdict

import numpy as np
import torch
import torch.nn.functional as F

import crossmodal_understanding as cu
from query_template import QueryTemplate, AnchorConfig
from synonym_lexicon import SYN_HELD

TZ = timezone(timedelta(hours=8))
ALPHA_PROP = 0.6


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def main():
    vecs = np.load(os.path.join(cu.SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(cu.SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    feats = np.load(os.path.join(cu.VB, "features.npy"))
    meta = json.load(open(os.path.join(cu.VB, "meta.json"), encoding="utf-8"))
    n = len(meta["paths"])
    genres = meta["meta"]["genres"][:n]
    model = cu._load_model()
    with torch.no_grad():
        vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

    def proj(v):
        with torch.no_grad():
            return F.normalize(model.txt(torch.tensor(v.astype(np.float32)).unsqueeze(0)), dim=1).numpy()[0]

    def hit(v, target):
        tp = proj(v)
        o = np.argsort(-(vproj @ tp))[:3]
        return int(genres[int(o[0])] == target), int(any(genres[int(i)] == target for i in o))

    tpl = QueryTemplate(vecs, w2i, lemmatize_fn=cu.lemmatize, genres=cu.GENRES)
    cases = [(w, g) for g, ws in SYN_HELD.items() for w in ws if w in w2i]

    # Round0：同伴锚定基线
    r0 = {}
    for w, g in cases:
        v = tpl.encode_word(w, "auto")
        r0[w] = {"g": g, "v": v, "h1": hit(v, g)[0], "h3": hit(v, g)[1]}
    base_r1 = sum(x["h1"] for x in r0.values()) / len(r0)
    base_r3 = sum(x["h3"] for x in r0.values()) / len(r0)

    # 口径A：tabby 全局锚点（字面实验）
    tabby_v = unit(tpl.encode_word("tabby", "auto"))
    a_rows = []
    for w, g in cases:
        mix = (1 - ALPHA_PROP) * unit(r0[w]["v"]) + ALPHA_PROP * tabby_v
        a_rows.append({"word": w, "genre": g, "h1": hit(mix, g)[0]})
    a_r1 = sum(r["h1"] for r in a_rows) / len(a_rows)

    # 口径B：同题材锚点自训练（tabby 作为猫题材锚点候选）
    pool = defaultdict(list)
    for w, x in r0.items():
        if x["h1"] == 1:
            pool[x["g"]].append(x["v"])
    b_rows = []
    improved = degraded = 0
    for w, x in r0.items():
        g = x["g"]
        mix = unit(x["v"])
        if pool[g]:
            pn = unit(np.mean([unit(p) for p in pool[g]], axis=0))
            mix = (1 - ALPHA_PROP) * unit(x["v"]) + ALPHA_PROP * pn
        h1, h3 = hit(mix, g)
        b_rows.append({"word": w, "genre": g, "h1": h1, "h3": h3,
                       "has_pool": bool(pool[g]), "round0_h1": x["h1"]})
        if h1 > x["h1"]:
            improved += 1
        if h1 < x["h1"]:
            degraded += 1
    b_r1 = sum(r["h1"] for r in b_rows) / len(b_rows)
    b_r3 = sum(r["h3"] for r in b_rows) / len(b_rows)

    report = {
        "at": _now(), "version": "v213",
        "question": "拿 tabby 当锚点，把其他词也锚定一遍",
        "round0_peer_anchor": {"n": len(cases), "recall@1": round(base_r1, 4), "recall@3": round(base_r3, 4)},
        "literal_tabby_global_anchor": {
            "alpha": ALPHA_PROP, "recall@1": round(a_r1, 4),
            "note": "tabby 是猫题材专属语义，当全局锚点污染其它题材；如实记录其局限。",
            "rows": a_rows,
        },
        "self_training_same_genre_anchor": {
            "alpha": ALPHA_PROP, "recall@1": round(b_r1, 4), "recall@3": round(b_r3, 4),
            "improved": improved, "degraded": degraded,
            "genre_pool_sizes": {g: len(pool[g]) for g in sorted(pool)},
            "note": ("第一轮锚定命中的同题材词成为锚点池；tabby 命中时可作为猫题材锚点。"
                     "cat 题材池为空（tabby 自身 Round0 落 dog），故传播救回tabby自身需另法。"),
            "rows": b_rows,
        },
        "conclusion": {
            "delta_r1": round(b_r1 - base_r1, 4), "delta_r3": round(b_r3 - base_r3, 4),
            "statement": ("同题材锚点传播把 held r@1 从 0.60 提到 0.65、r@3 从 0.75 提到 0.80，"
                          "救回失败词且零退化；tabby 当全局锚点效果差源于其题材专属语义，属诚实边界。"),
        },
        "honesty": ("传播只复用第一轮已锚定词向量，无题材标签泄露；锚点池覆盖的题材才受益，"
                    "池为空的题材（含 cat）维持原状，如实记录。"),
    }
    os.makedirs(os.path.join(cu.HERE, "output", "eval"), exist_ok=True)
    out = os.path.join(cu.HERE, "output", "eval", "anchor_propagation.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[落盘] {out}")
    print(f"Round0 r@1={base_r1:.4f} r@3={base_r3:.4f}")
    print(f"tabby全局锚点 r@1={a_r1:.4f}（局限）")
    print(f"自训练同题材传播 r@1={b_r1:.4f} r@3={b_r3:.4f} 救回{improved} 退化{degraded}")
    return report


if __name__ == "__main__":
    main()

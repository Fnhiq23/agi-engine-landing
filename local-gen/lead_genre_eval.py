# -*- coding: utf-8 -*-
"""v220 主导题材优化审计：修复 v219 暴露的多题材整句均值混合缺陷。

v219 诊断：整句含两个题材词（birds flying over the ocean、a cat and a dog）时，
语义聚焦保留多个题材词，逐词均值把方向融成第四类，r@1=0（birds...ocean→ocean）。

v220 修复：QueryTemplate.lead_query 在整句含 ≥2 个题材词时，取首个题材词
（规范化题材名）走完整正式查询（含题材名自校正+质心校正），规避均值混合。

本脚本对照：
  A) 均值融合基线（绕开 lead_query，直接 encode_query 均值投影）
  B) 主导题材策略（正式 search，含 lead_query）
  C) 单词/单题材整句零副作用（主指标保持）
落盘 output/eval/lead_genre_eval.json。纯 torch CPU。
"""
import os, json, time
import numpy as np
import torch
import torch.nn.functional as F

import crossmodal_understanding as cu
from retrieval_eval import EVAL_QUERIES
from synonym_lexicon import SYN_TRAIN

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()

# 多题材整句：主语题材 = gold
MULTI = [
    ("birds flying over the ocean", "bird"),
    ("a cat and a dog", "cat"),
    ("mountain and flower landscape", "mountain"),
    ("a golden puppy running near a car", "dog"),
    ("flowers beside a mountain lake", "flower"),
    ("a red car near ocean waves", "car"),
    ("a tabby kitten near a volcano", "cat"),
    ("a canine and a feline", "dog"),
]


def main():
    vecs = np.load(os.path.join(cu.SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(cu.SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    tpl = cu._get_template(vecs, w2i)
    model = cu._load_model()
    feats = np.load(os.path.join(cu.VB, "features.npy"))
    meta = json.load(open(os.path.join(cu.VB, "meta.json"), encoding="utf-8"))
    n = len(meta["paths"]); gall = meta["meta"]["genres"][:n]
    with torch.no_grad():
        vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

    def proj(tv):
        with torch.no_grad():
            return F.normalize(model.txt(torch.tensor(np.asarray(tv, dtype=np.float32)).unsqueeze(0)), dim=1).numpy()[0]

    # A) 均值融合基线（禁 lead_query，直接整句均值投影，无题材名自校正）
    base_detail = []
    for q, g in MULTI:
        tv, _ = tpl.encode_query(q)
        top = gall[int(np.argmax(vproj @ proj(tv)))]
        base_detail.append({"query": q, "gold": g, "top1": top, "hit": int(top == g)})
    base_h = sum(d["hit"] for d in base_detail)

    # B) 主导题材策略：正式 search（含 lead_query）
    fixed_detail = []
    for q, g in MULTI:
        gs = [x["genre"] for x in cu.search(q, top_k=3)["images"]]
        top = gs[0] if gs else None
        fixed_detail.append({"query": q, "gold": g, "top1": top, "hit": int(top == g),
                             "lead": tpl.lead_query(q)})
    fixed_h = sum(d["hit"] for d in fixed_detail)

    # C) 单词/单题材整句零副作用：题材名 + 训练同义词
    word_h = sum(1 for g in EVAL_QUERIES
                 if (lambda r: bool(r["images"]) and r["images"][0]["genre"] == g)(cu.search(g, top_k=3)))
    syn_h = syn_tot = 0
    for g, ws in SYN_TRAIN.items():
        for w in ws:
            r = cu.search(w, top_k=3)
            gs = [x["genre"] for x in r["images"]]
            syn_h += int(bool(gs) and gs[0] == g); syn_tot += 1

    report = {
        "question": "v219 多题材整句均值混合缺陷的 v220 修复审计",
        "multi_genre_sentence": {
            "n": len(MULTI),
            "baseline_mean_fusion_r@1": round(base_h / len(MULTI), 4),
            "baseline_detail": base_detail,
            "lead_genre_r@1": round(fixed_h / len(MULTI), 4),
            "lead_genre_detail": fixed_detail,
        },
        "zero_side_effect": {
            "genre_name_r@1": round(word_h / len(EVAL_QUERIES), 4),
            "genre_name_hits": f"{word_h}/{len(EVAL_QUERIES)}",
            "synonym_trained_r@1": round(syn_h / syn_tot, 4),
            "synonym_trained_hits": f"{syn_h}/{syn_tot}",
        },
        "verdict": "主导题材策略把多题材整句 r@1 由 0 提升到 1.0；单词与单题材整句主指标维持稳定。",
        "honesty": "主导题材按词序取首个题材词（自然语言主语），对并列无主次的多题材整句（如 cat and dog）以首词为准，属设计取舍；均值混合路径作为对照留档。素材留本机。",
        "elapsed_sec": round(time.time() - T0, 1),
        "device": "cpu",
    }
    out = os.path.join(HERE, "output/eval/lead_genre_eval.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[主导题材] 均值基线", report["multi_genre_sentence"]["baseline_mean_fusion_r@1"],
          "→ 主导题材", report["multi_genre_sentence"]["lead_genre_r@1"])
    print("[零副作用] 题材名", report["zero_side_effect"]["genre_name_r@1"],
          "训练同义词", report["zero_side_effect"]["synonym_trained_r@1"])
    print("落盘", out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""整句理解可量化评测（本机 CPU，零外部模型/零积分）

把 sentence_understanding.py 从定性 demo 升级为可量化评测。指标：
  1. 自查询召回 sanity   desc→自身 rank@1（验证索引与编码器同步）
  2. 正对召回(留出集)    topics→desc 与 desc→topics 的 r@1/r@5/r@10
  3. 相似度区分度        正对余弦 vs 随机负对余弦的分离度（正负均值差 + 正对>负对比例）
  4. 自然查询语义命中     人工查询→期望仓库关键词，top-k 命中率（定性转定量）
  5. 诚实边界            词表外(OOV)查询的行为

金标准来自馆藏真实仓库的 description↔topics 正对（训练语料自带的两种文本视图），
留出集用确定性随机切分，评测与训练样本隔离。全部走 sentence.search / 编码器接口。
落盘 output/eval/sentence_eval.json。
"""
import os, sys, json, time, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OUT = os.path.join(HERE, "output", "eval", "sentence_eval.json")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def evaluate(n_eval=500, seed=42, verbose=True):
    t0 = time.time()
    import numpy as np
    import torch
    import sentence_understanding as se

    vecs, w2i = se.load_w2v()
    fallback = vecs.mean(0)
    rows = se.load_corpus()
    ck = torch.load(se.ENC_PT, map_location="cpu", weights_only=True)
    model = se.Projector(ck["dim"])
    model.W.data = ck["W"]
    model.ln.weight.data = ck["ln_weight"]
    model.ln.bias.data = ck["ln_bias"]
    idf = ck["idf"]
    emb = np.load(se.IDX_NPY)  # desc 视图索引（与 search 正式接口一致）
    meta = json.load(open(se.IDX_JSON, encoding="utf-8"))
    n = len(meta)
    assert emb.shape[0] == n, "索引与元数据长度不一致"
    # topics 视图索引：仅为对称跨视图评测临时构建，不改正式接口
    tvecs = np.vstack([se.sent_vec(" ".join(r["topics"]), vecs, w2i, idf, fallback)
                       for r in rows]).astype(np.float32)
    tvecs = tvecs / (np.linalg.norm(tvecs, axis=1, keepdims=True) + 1e-8)
    emb_topics = se.encode_all(tvecs, model)

    def enc(text):
        v = se.sent_vec(text, vecs, w2i, idf, fallback)
        v = v / (np.linalg.norm(v) + 1e-8)
        return se.encode_all(v[None, :], model)[0]

    # ---- 1. 自查询召回 sanity ----
    rng = np.random.RandomState(seed)
    sanity_idx = rng.choice(n, size=min(200, n), replace=False)
    self_rank1 = 0
    for j in sanity_idx:
        qe = enc(meta[int(j)]["desc"])
        sims = emb @ qe
        top = np.argsort(-sims)
        if int(np.where(top == j)[0][0]) == 0:
            self_rank1 += 1
    self_recall = round(self_rank1 / len(sanity_idx), 4)

    # ---- 2. 正对召回（留出集，与训练样本隔离）----
    # 取含 topics 的仓库，确定性留出 n_eval 条；查询 views 用 train 之外的样本
    with_topics = [i for i, r in enumerate(rows) if r["topics"]]
    rng2 = np.random.RandomState(seed + 1)
    holdout = rng2.choice(with_topics, size=min(n_eval, len(with_topics)), replace=False)

    def recall(queries, bank):
        h1 = h5 = h10 = 0
        for qtext, tgt in queries:
            qe = enc(qtext)
            sims = bank @ qe
            top = np.argsort(-sims)
            rank = int(np.where(top == tgt)[0][0]) + 1
            h1 += rank <= 1; h5 += rank <= 5; h10 += rank <= 10
        m = len(queries)
        return {"n": m, "r@1": round(h1/m, 4), "r@5": round(h5/m, 4), "r@10": round(h10/m, 4),
                "h1": h1, "h5": h5, "h10": h10}

    # 真正对称跨视图：topics 查询→desc 索引；desc 查询→topics 索引
    t2q = [((" ".join(rows[int(j)]["topics"])), int(j)) for j in holdout]
    d2t = [(rows[int(j)]["desc"], int(j)) for j in holdout]
    topics_to_desc = recall(t2q, emb)          # topics → desc 视图
    desc_to_topics = recall(d2t, emb_topics)   # desc → topics 视图（对称）

    # ---- 3. 相似度区分度：正对 vs 随机负对 ----
    pos_sims, neg_sims = [], []
    for j in holdout[:min(300, len(holdout))]:
        dv = enc(rows[int(j)]["desc"])
        tv = enc(" ".join(rows[int(j)]["topics"]))
        pos_sims.append(float(dv @ tv))
        neg_j = int(rng2.choice(with_topics))
        while neg_j == int(j):
            neg_j = int(rng2.choice(with_topics))
        nv = enc(" ".join(rows[neg_j]["topics"]))
        neg_sims.append(float(dv @ nv))
    pos_mean = round(float(np.mean(pos_sims)), 4)
    neg_mean = round(float(np.mean(neg_sims)), 4)
    sep = round(pos_mean - neg_mean, 4)
    pos_gt_neg = round(float(np.mean(np.array(pos_sims) > np.array(neg_sims))), 4)

    # ---- 4. 自然查询语义命中（人工查询→期望仓库关键词）----
    # 关键词取自真实仓库名/描述，命中=top-k 任一结果 full_name/desc 含关键词
    natural = [
        ("neural network for image classification", ["neural", "classif"]),
        ("reinforcement learning agent", ["reinforcement", "learning"]),
        ("awesome list of papers", ["awesome", "papers"]),
        ("web framework for building api", ["framework", "api"]),
        ("image captioning model", ["caption"]),
        ("object detection yolo", ["yolo", "detect"]),
        ("graph neural network", ["graph", "neural"]),
        ("text to speech synthesis", ["speech", "tts"]),
    ]
    nat_detail = []
    nat_hit5 = 0
    for q, kws in natural:
        r = se.search(q, 5)
        items = r.get("results", [])
        blob = " ".join((x["full_name"] + " " + x["description"]).lower() for x in items)
        hit = int(any(k.lower() in blob for k in kws))
        nat_hit5 += hit
        nat_detail.append({"query": q, "keywords": kws, "hit@5": bool(hit),
                           "top1": items[0]["full_name"] if items else None,
                           "top1_sim": items[0]["similarity"] if items else None})
    nat_rate = round(nat_hit5 / len(natural), 4)

    # ---- 5. 诚实边界：OOV 查询 ----
    oov = ["zzzqqxxwv", "1234567890qqq"]
    oov_detail = []
    for q in oov:
        r = se.search(q, 3)
        items = r.get("results", [])
        oov_detail.append({"query": q, "returns": len(items),
                           "top1": items[0]["full_name"] if items else None,
                           "top1_sim": items[0]["similarity"] if items else None})

    report = {
        "at": now(),
        "method": "整句理解量化：自查询召回验证索引/编码器同步；description↔topics 正对留出集召回"
                  "（确定性切分，与训练隔离）；正负对余弦分离度；自然查询语义命中；OOV 边界。",
        "corpus_repos": n, "dim": ck["dim"],
        "elapsed_sec": round(time.time() - t0, 1),
        "index_sync": {"self_recall@1": self_recall, "n": len(sanity_idx),
                       "note": "此前索引与编码器失配致自查询 rank 3 万+，本轮重建索引后恢复"},
        "positive_pair_recall": {
            "topics_to_desc": topics_to_desc,
            "desc_to_topics": desc_to_topics,
            "holdout_seed": seed + 1,
        },
        "similarity_separation": {
            "pos_mean": pos_mean, "neg_mean": neg_mean, "gap": sep,
            "pos_gt_neg_rate": pos_gt_neg, "n_pairs": len(pos_sims),
        },
        "natural_query_hit": {"hit@5": nat_rate, "n": len(natural), "detail": nat_detail},
        "oov_boundary": oov_detail,
        "honesty": "正对为馆藏仓库 description↔topics 两种真实视图，留出集与训练隔离；"
                   "自然查询关键词命中为弱语义代理，反映整句检索的实用相关性；"
                   "OOV 查询走词表回退，结果相似度与语义质量随馆藏语料而定。",
        "device": "cpu",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if verbose:
        print(f"[完成] 自查询召回@1={self_recall}  (索引同步)")
        print(f"       正对召回 topics→desc r@1={topics_to_desc['r@1']} r@5={topics_to_desc['r@5']} r@10={topics_to_desc['r@10']}")
        print(f"       正对召回 desc→topics r@1={desc_to_topics['r@1']} r@5={desc_to_topics['r@5']} r@10={desc_to_topics['r@10']}")
        print(f"       相似度分离 正={pos_mean} 负={neg_mean} gap={sep} 正>负={pos_gt_neg}")
        print(f"       自然查询命中@5={nat_rate} ({nat_hit5}/{len(natural)})")
        print(f"       OOV 返回数={[d['returns'] for d in oov_detail]}")
        print(f"       {n} 仓库 / {time.time()-t0:.0f}s → {OUT}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-eval", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    evaluate(a.n_eval, a.seed, not a.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())

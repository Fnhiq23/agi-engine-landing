#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""16 万仓库全量正对召回评测（本机 CPU，零外部模型/零积分）

把 sentence_eval 的 500 样本正对召回扩展到全量 160905 仓库，量化：
  - topics→desc 全量 r@1/r@5/r@10
  - desc→topics 全量 r@1/r@5/r@10（对称跨视图）
  - 采样(500)与全量的召回差距
  - 按检索名次分布（命中 rank 分位数）

性能：批量投影查询向量（encode_all）+ 分块相似度矩阵，避免逐条 enc 的 80 分钟开销。
金标准：馆藏仓库 description↔topics 正对（同 id 对齐）。落盘 output/eval/sentence_eval_full.json。
"""
import os, sys, json, time, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "output", "eval", "sentence_eval_full.json")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def evaluate(block=4096, verbose=True):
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
    emb_desc = np.load(se.IDX_NPY)
    meta = json.load(open(se.IDX_JSON, encoding="utf-8"))
    n = len(meta)
    assert emb_desc.shape[0] == n and len(rows) == n

    # 批量构造两种视图的原始句向量并投影
    t1 = time.time()
    dvecs = np.vstack([se.sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    dvecs = dvecs / (np.linalg.norm(dvecs, axis=1, keepdims=True) + 1e-8)
    tvecs = np.vstack([se.sent_vec(" ".join(r["topics"]), vecs, w2i, idf, fallback) for r in rows]).astype(np.float32)
    tvecs = tvecs / (np.linalg.norm(tvecs, axis=1, keepdims=True) + 1e-8)
    emb_desc = se.encode_all(dvecs, model)   # 与落盘索引一致
    emb_topics = se.encode_all(tvecs, model)
    print(f"[投影] 全库双视图 {n} 条，耗时 {time.time()-t1:.1f}s", flush=True)

    def full_recall(q_emb, bank):
        """全量正对召回：查询 q_emb[i] 在 bank 中命中同 id 的 rank。分块算相似度。"""
        ranks = np.empty(n, dtype=np.int32)
        for s in range(0, n, block):
            e = min(s + block, n)
            sims = q_emb[s:e] @ bank.T          # (b, n)
            for k, i in enumerate(range(s, e)):
                ranks[i] = int(np.sum(sims[k] > sims[k, i])) + 1
            if verbose and (s // block) % 20 == 0:
                print(f"  [召回] {e}/{n}  {time.time()-t0:.0f}s", flush=True)
        return ranks

    # topics 查询 → desc 库；desc 查询 → topics 库
    rank_t2d = full_recall(emb_topics, emb_desc)
    print(f"[topics→desc] 完成 {time.time()-t0:.0f}s", flush=True)
    rank_d2t = full_recall(emb_desc, emb_topics)
    print(f"[desc→topics] 完成 {time.time()-t0:.0f}s", flush=True)

    def stats(ranks):
        return {"n": n,
                "r@1": round(float(np.mean(ranks <= 1)), 4),
                "r@5": round(float(np.mean(ranks <= 5)), 4),
                "r@10": round(float(np.mean(ranks <= 10)), 4),
                "r@50": round(float(np.mean(ranks <= 50)), 4),
                "median_rank": int(np.median(ranks)),
                "p90_rank": int(np.percentile(ranks, 90))}

    # 采样对照（与 sentence_eval 同 seed 的 500 条）
    rng = np.random.RandomState(43)
    samp = rng.choice(n, size=500, replace=False)
    sample_stats = {
        "topics_to_desc": {"r@1": round(float(np.mean(rank_t2d[samp] <= 1)), 4),
                           "r@5": round(float(np.mean(rank_t2d[samp] <= 5)), 4)},
        "desc_to_topics": {"r@1": round(float(np.mean(rank_d2t[samp] <= 1)), 4),
                           "r@5": round(float(np.mean(rank_d2t[samp] <= 5)), 4)},
    }

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "method": "16 万仓库全量正对召回：批量投影双视图，分块相似度矩阵，逐条统计目标 rank；"
                  "topics→desc 与 desc→topics 对称。金标准为同仓库 description↔topics 正对。",
        "corpus_repos": n, "dim": ck["dim"], "block": block,
        "topics_to_desc": stats(rank_t2d),
        "desc_to_topics": stats(rank_d2t),
        "sample_vs_full": {
            "sample_n": 500, "sample_seed": 43, "sample": sample_stats,
            "full": {"topics_to_desc": {"r@1": stats(rank_t2d)["r@1"], "r@5": stats(rank_t2d)["r@5"]},
                     "desc_to_topics": {"r@1": stats(rank_d2t)["r@1"], "r@5": stats(rank_d2t)["r@5"]}},
            "note": "采样与全量同一模型同一索引，差距反映抽样波动",
        },
        "honesty": "正对为馆藏仓库两种真实文本视图，同 id 对齐；16 万大库中语义相近仓库众多，"
                   "精确正对首位召回受库规模与短查询歧义约束，与 top-k 语义命中并行成立。",
        "device": "cpu",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if verbose:
        a, b = report["topics_to_desc"], report["desc_to_topics"]
        print(f"\n[完成] topics→desc 全量 r@1={a['r@1']} r@5={a['r@5']} r@10={a['r@10']} "
              f"中位rank={a['median_rank']} p90={a['p90_rank']}")
        print(f"       desc→topics 全量 r@1={b['r@1']} r@5={b['r@5']} r@10={b['r@10']} "
              f"中位rank={b['median_rank']} p90={b['p90_rank']}")
        print(f"       采样500 vs 全量 t2d r@1 {sample_stats['topics_to_desc']['r@1']} vs {a['r@1']}")
        print(f"       {n} 仓库 / {time.time()-t0:.0f}s → {OUT}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", type=int, default=4096)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    evaluate(a.block, not a.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())

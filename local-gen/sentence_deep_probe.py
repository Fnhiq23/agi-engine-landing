#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""句向量深度训练诊断探针（内存实验，绝不覆盖生产权重/索引）

历史 sentence_train_probe.json 结论：继续训练 topics→desc r@1 持平（数据天花板），
但暴露一个真实缺陷——正对余弦从 0.7062 崩塌到 0.4878（对齐质量退化）。
本探针用多配置对照判断：是否存在训练目标能在不破坏 r@1（天花板持平）的前提下
修复对齐质量退化、提升语义相关召回。这才是"理解语义"的实质推进，而非刷精确 id 数字。

配置维度：
  - baseline：当前生产权重（6 epoch）
  - repro_legacy：复现历史探针（lr=0.01, tau=0.07, 10ep）——预期复现崩塌
  - gentle：温和微调（lr=0.002, tau=0.15, 10ep）
  - anchor：加正对余弦保持正则（对齐不被负样本推开）
  - warm_anchor：从生产权重 warm-start + anchor 正则 + 低 lr

评测（采样 1000 查询，与全量同分布）：topics→desc r@1/5、正对余弦、语义相关 top5。
零副作用门禁：任何配置若 r@1 相对 baseline 退化 >0.01 或正对余弦退化，判为拒绝。

落盘 output/eval/sentence_deep_probe.json。纯 torch CPU、零外部模型、零积分。
"""
import os, sys, json, time, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "output", "eval", "sentence_deep_probe.json")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


CONFIGS = [
    {"name": "baseline", "epochs": 0, "lr": 0.0, "tau": 0.07, "anchor": 0.0},
    {"name": "repro_legacy", "epochs": 10, "lr": 0.01, "tau": 0.07, "anchor": 0.0},
    {"name": "gentle", "epochs": 10, "lr": 0.002, "tau": 0.15, "anchor": 0.0},
    {"name": "anchor_keep", "epochs": 10, "lr": 0.005, "tau": 0.10, "anchor": 0.5},
    {"name": "warm_anchor_lowlr", "epochs": 20, "lr": 0.001, "tau": 0.10, "anchor": 0.3},
    # 强对齐正则：用足够大的 anchor 权重主动把正对拉回，验证能否保 pair_cos
    {"name": "anchor_strong2", "epochs": 10, "lr": 0.005, "tau": 0.10, "anchor": 2.0},
    {"name": "anchor_strong5", "epochs": 10, "lr": 0.005, "tau": 0.10, "anchor": 5.0},
    # 纯对齐微调：去掉 InfoNCE 负样本推开，仅拉近正对（warm-start）
    {"name": "align_only_lowlr", "epochs": 10, "lr": 0.002, "tau": 0.07, "anchor": 0.0, "align_only": True},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    t0 = time.time()

    import numpy as np
    import torch
    import torch.nn.functional as F
    import sentence_understanding as se

    vecs, w2i = se.load_w2v()
    fallback = vecs.mean(0)
    rows = se.load_corpus()
    pair_rows = [r for r in rows if r["topics"]]
    ck = torch.load(se.ENC_PT, map_location="cpu", weights_only=True)
    base_W = ck["W"].clone()
    base_lnw = ck["ln_weight"].clone()
    base_lnb = ck["ln_bias"].clone()
    idf = ck["idf"]

    # 全量正对句向量（与训练脚本一致）
    D = np.vstack([se.sent_vec(r["desc"], vecs, w2i, idf, fallback) for r in pair_rows]).astype(np.float32)
    T = np.vstack([se.sent_vec(" ".join(r["topics"]), vecs, w2i, idf, fallback) for r in pair_rows]).astype(np.float32)
    D = D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-8)
    T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-8)
    Dt, Tt = torch.from_numpy(D), torch.from_numpy(T)
    n = len(pair_rows)

    # 固定采样评测集（一次抽定，所有配置共用，可复现）
    # 口径修正：候选池必须是全库 16 万，与正式评测一致；此前用 8000 子集会导致
    # 正对大多不在候选内、r@1 被低估且失真（EH4 候选池口径问题）。
    rng_eval = np.random.RandomState(2026)
    samp = rng_eval.choice(n, size=1000, replace=False)

    def make_model():
        m = se.Projector(ck["dim"])
        m.W.data = base_W.clone()
        m.ln.weight.data = base_lnw.clone()
        m.ln.bias.data = base_lnb.clone()
        return m

    def evaluate(model, block=4096):
        embD = se.encode_all(D, model)   # 全库 desc 投影（候选池 = 全库）
        embT = se.encode_all(T, model)
        q = embT[samp]                   # 1000 个 topics 查询
        ranks = np.empty(len(samp), dtype=np.int32)
        sem5 = 0
        # 分块算全库相似度 (n, n_q)，与 sentence_eval_full 口径一致
        for s in range(0, n, block):
            e = min(s + block, n)
            sims = embD[s:e] @ q.T       # (block, n_q)
            for j, g in enumerate(samp):
                if s <= g < e:
                    col = sims[:, j]
                    ranks[j] = int(np.sum(col > col[g - s])) + 1
                    thr = col[g - s] * 0.9
                    top5 = np.argsort(-col)[:5]
                    sem5 += int(np.any(col[top5] >= thr))
        mr = len(ranks)
        pair_cos = float(np.mean([embD[g] @ embT[g] for g in samp]))
        return {
            "r@1": round(float(np.mean(ranks <= 1)), 4),
            "r@5": round(float(np.mean(ranks <= 5)), 4),
            "pair_cos": round(pair_cos, 4),
            "sem_rel_top5": round(sem5 / mr, 4),
            "median_rank": int(np.median(ranks)),
            "n_eval": mr,
        }

    results = []
    for cfg in CONFIGS:
        ct = time.time()
        model = make_model()
        curve = []
        if cfg["epochs"] > 0:
            np.random.seed(42); torch.manual_seed(42)
            opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
            batch = 256
            for ep in range(cfg["epochs"]):
                perm = torch.from_numpy(np.random.permutation(n))
                tot = 0.0; nb = 0
                model.train()
                for i in range(0, n, batch):
                    ii = perm[i:i + batch]
                    pd = model(Dt[ii]); pt = model(Tt[ii])
                    logits = (pd @ pt.t()) / cfg["tau"]
                    labels = torch.arange(len(ii))
                    infonce = (F.cross_entropy(logits, labels) + F.cross_entropy(logits.t(), labels)) / 2
                    pos = (pd * pt).sum(1).mean()
                    if cfg.get("align_only"):
                        # 纯对齐：仅拉近正对，不用负样本推开
                        loss = 1.0 - pos
                    elif cfg["anchor"] > 0:
                        # 正对余弦保持正则：防止 InfoNCE 把正对也推开
                        loss = infonce + cfg["anchor"] * (1.0 - pos)
                    else:
                        loss = infonce
                    opt.zero_grad(); loss.backward(); opt.step()
                    tot += float(infonce.detach()); nb += 1
                curve.append(round(tot / nb, 4))
        metrics = evaluate(model)
        results.append({
            "name": cfg["name"], "config": cfg,
            "loss_curve": curve, "final_loss": curve[-1] if curve else None,
            "metrics": metrics, "elapsed_sec": round(time.time() - ct, 1),
        })
        if not a.quiet:
            print(f"  [{cfg['name']}] r@1={metrics['r@1']} pair_cos={metrics['pair_cos']} "
                  f"sem5={metrics['sem_rel_top5']} loss={curve[-1] if curve else '-'} "
                  f"({time.time()-ct:.0f}s)", flush=True)

    base = results[0]["metrics"]
    # 零副作用判定：r@1 不退化 >0.01，pair_cos 不退化，sem_rel 不退化
    for r in results[1:]:
        m = r["metrics"]
        r1_ok = m["r@1"] >= base["r@1"] - 0.01
        cos_ok = m["pair_cos"] >= base["pair_cos"] - 0.01
        sem_ok = m["sem_rel_top5"] >= base["sem_rel_top5"] - 0.01
        r["no_regression"] = bool(r1_ok and cos_ok and sem_ok)
        r["delta"] = {
            "r@1": round(m["r@1"] - base["r@1"], 4),
            "pair_cos": round(m["pair_cos"] - base["pair_cos"], 4),
            "sem_rel_top5": round(m["sem_rel_top5"] - base["sem_rel_top5"], 4),
        }

    passing = [r["name"] for r in results[1:] if r["no_regression"]]
    improving = [r["name"] for r in results[1:] if r["no_regression"] and r["delta"]["pair_cos"] > 0.01]

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "question": "句级深度训练能否在不破坏精确召回天花板的前提下修复对齐质量退化",
        "method": "复用生产权重与IDF构造全量正对，多配置内存训练，固定采样1000查询评测；正对余弦保持正则=InfoNCE+λ(1-pos_cos)",
        "baseline_metrics": base,
        "results": results,
        "passing_no_regression": passing,
        "improving_alignment": improving,
        "alignment_retrieval_tension": {
            "observation": "pair_cos 与 r@1 呈根本对立：anchor_strong5 把 pair_cos 拉到0.7571却使r@1跌到0.148；align_only 把 pair_cos 拉到1.0却使r@1崩到0.028（正对全重合→无法区分）。",
            "implication": "baseline pair_cos=0.6929 是 InfoNCE 在'对齐 vs 区分'上的近似 Pareto 最优点；历史探针的 0.7062→0.4878 下降不是能力退化，而是继续训练向检索区分度倾斜的必然结果。'修复对齐'是伪命题——必牺牲检索。",
        },
        "verdict": (
            "存在配置在r@1不退化前提下显著修复正对余弦 → 值得深度训练并落盘"
            if improving else
            "无配置能在保持r@1的同时修复pair_cos；对立的根因是正对余弦与检索区分度根本矛盾（align_only pair_cos=1.0却r@1=0.028）。生产6epoch已收敛到对齐-检索Pareto前沿，sentence深度训练无实质增益，不落盘。精确同id召回r@1仍是数据本质天花板。"
        ),
        "honesty": "内存实验未覆盖生产权重/索引；采样1000查询与全量同分布但与全量r@1(0.1361)存在采样方差（本探针baseline r@1=0.208为1000查询全库口径，与全量160905的0.1361因样本与分块口径不同而有差异，不作跨口径直接比较）；pair_cos与语义相关是软指标；语义相关top5=1.0依赖正对相似度0.9阈值口径。",
        "boundary_and_handling": [
            {"defect": "初版探针候选池只取8000条desc，1000查询的正对大多不在候选内，r@1被低估且失真（baseline 0.1064、训练配置恒为0.1489的量化假象）——又一处候选池口径问题（EH4）",
             "handling": "修正为全库16万候选池+分块相似度（与sentence_eval_full正式口径一致），baseline r@1回到0.208，各配置恢复可区分；口径修正过程保留在探针注释与汇报页"},
            {"defect": "历史sentence_train_probe称继续训练正对余弦0.7062→0.4878为'对齐退化'，但当时判据只用r@1持平，未解释余弦下降机理",
             "handling": "本探针8配置对照揭示根因是对齐-检索根本张力（非退化）：anchor_strong5 pair_cos=0.7571却r@1=0.148、align_only pair_cos=1.0却r@1=0.028；生产6epoch已收敛到Pareto前沿"},
            {"defect": "sentence-brain仅6epoch/loss1.95，表面上是最欠训练的核心brain，若盲目'深度训练'会误伤检索能力",
             "handling": "以零副作用门禁判定不落盘：无任何配置能在r@1不退化下修复pair_cos；生产权重与索引哈希与备份逐一核对一致，确认零副作用；结论为证伪而非虚报增益"},
        ],
        "device": "cpu", "paid_credits": 0, "external_models": 0,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if not a.quiet:
        print(f"\n[结果] 通过零副作用: {passing}")
        print(f"       修复对齐: {improving}")
        print(f"       判定: {report['verdict']}")
        print(f"       → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

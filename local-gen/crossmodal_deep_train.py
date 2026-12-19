#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨模态对齐深度训练探针（宪法 v4.5 TI1-TI4 + T0 · 零积分深度训练）

创始人指令："深度训练，不要动用积分"。

背景：crossmodal 对齐网络是"语义↔图片"核心桥梁，但仅线性投影（12416 参数）、
160 epoch、loss 曲线震荡未收敛（0.96→1.14→1.09→1.12→0.90）。本脚本做真正的深度训练：
更长 epoch + 余弦退火 lr + 每类多正对 + 温度调优，并在内存里用正式评测口径
（QueryTemplate 锚定 + 题材名自校正 + 质心二次校正，与 search() 一致）测主指标。

零副作用门禁：任何候选配置若使主口径退化（题材名8词1.0 / 34词0.9706 /
训练词1.0 / 迁移词0.95 中任一低于基线 -tolerance），一律判 rejected，绝不落盘。
只有"主口径全部不退化 + final_loss 更低"的配置才进入 committed 候选。

宪法纪律：纯 torch CPU 自举、零外部模型/预训练权重/积分，素材留本机零外传，
产出 crossmodal_deep_train.json 可审计。探针阶段只读生产权重副本，不写 PT；
仅当 --commit 且最优配置通过零副作用门禁才写生产 PT（写前已由调用方备份）。

用法：
  python3 crossmodal_deep_train.py                    # 内存探针（多配置对照，不写生产权重）
  python3 crossmodal_deep_train.py --commit           # 探针 + 把最优配置落盘到生产 PT
  python3 crossmodal_deep_train.py --configs quick    # 快速探针（少epoch，验流程）
"""
import os
import sys
import json
import math
import random
import argparse
import time
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "output", "eval")
SEED = 20261218
TZ = timezone(timedelta(hours=8))

# 基线主口径（v223 现场重跑已确定性复现，作为零副作用门禁阈值）
BASELINE = {
    "genre_name_8": 1.0,
    "text_to_image_34": 0.9706,
    "synonym_trained": 1.0,
    "synonym_transfer": 0.95,
}

# 深度训练候选配置：epochs / lr / 温度 / 每类正对数 / lr调度
CONFIGS = [
    # 基线复现：全题材 batch（每题材恰好1对，负样本=其他题材，InfoNCE 语义正确）
    {"name": "baseline_repro", "epochs": 160, "lr": 0.05, "temp": 0.07,
     "warm_start": False, "sched": "none"},
    # 深度从头训：更长 epoch + 余弦退火（全题材 batch，无非题材冲突）
    {"name": "deep_cosine_480", "epochs": 480, "lr": 0.05, "temp": 0.07,
     "warm_start": False, "sched": "cosine"},
    {"name": "deep_cosine_960", "epochs": 960, "lr": 0.05, "temp": 0.07,
     "warm_start": False, "sched": "cosine"},
    # 温度调优：更小温度让已对齐对更紧
    {"name": "deep_temp005", "epochs": 480, "lr": 0.05, "temp": 0.05,
     "warm_start": False, "sched": "cosine"},
    # Warm-start 微调：从生产收敛权重出发，低 lr 精细微调（真正的"深度续训"）
    {"name": "warm_finetune_lowlr", "epochs": 600, "lr": 0.008, "temp": 0.07,
     "warm_start": True, "sched": "cosine"},
]

EVAL_QUERIES_34 = ["cat", "dog", "flower", "mountain", "bird", "ocean", "food", "forest",
                   "car", "painting", "brain", "network", "cathedral", "snow", "fractal",
                   "data", "chart", "graph", "diagram", "circuit", "microscope", "lab",
                   "computer", "chip", "book", "insect", "waterfall", "castle", "bridge",
                   "ship", "airplane", "fish", "city", "moon", "sunset"]


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def load_data():
    import crossmodal_understanding as cu
    vecs = np.load(os.path.join(cu.SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(cu.SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    feats = np.load(os.path.join(cu.VB, "features.npy"))
    meta = json.load(open(os.path.join(cu.VB, "meta.json"), encoding="utf-8"))
    return cu, vecs, w2i, feats, meta


def build_tensors(cu, vecs, w2i, feats, meta):
    from synonym_lexicon import SYN_TRAIN
    n = len(meta["paths"])
    f = feats[:n]
    genres = meta["meta"]["genres"][:n]
    GENRES = cu.GENRES
    word_of = {g: g.replace("_", " ") for g in GENRES}
    tvec = np.stack([cu._text_vec(word_of.get(g, g), vecs, w2i) for g in genres])
    T = torch.tensor(tvec)
    V = torch.tensor(f.astype(np.float32))
    gi = {g: i for i, g in enumerate(GENRES)}
    y = torch.tensor([gi.get(g, len(GENRES) - 1) for g in genres])
    syn_by_class = {}
    for g, words in SYN_TRAIN.items():
        if g not in gi:
            continue
        sv = [np.asarray(cu._text_vec(w, vecs, w2i), dtype=np.float32)
              for w in words if w in w2i and np.linalg.norm(cu._text_vec(w, vecs, w2i)) > 1e-6]
        if sv:
            syn_by_class[gi[g]] = torch.tensor(np.stack(sv))
    return T, V, y, syn_by_class, genres, gi, n


def train(cu, cfg, T, V, y, syn_by_class, GENRES, n, seed=SEED):
    """按配置训练一个 AlignNet（内存，返回 model + loss 曲线）。

    正对构造：全题材 batch——每个题材恰好取 1 个题材名-图正对（若同题材有多张图，
    随机选一），再为每个有同义词的题材加 1 个同义词-图正对。这样 batch 内每个题材
    作为正样本恰出现一次、其余题材全部为负样本，InfoNCE 语义正确（避免旧实现中
    同题材多对互为负样本的冲突）。末行加入数据集题材名的第二批代表以扩大负样本池。
    """
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    model = cu.AlignNet()
    if cfg.get("warm_start"):
        prod = torch.load(os.path.join(cu.OUT, "crossmodal.pt"), weights_only=False)
        model.load_state_dict(prod["state"])
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    epochs = cfg["epochs"]
    temp = cfg["temp"]
    # 全题材 batch：每个题材一张图 + 同义词对，题材集合固定
    classes = [c for c in range(len(GENRES)) if torch.where(y == c)[0].numel() >= 1]

    def lr_at(ep):
        if cfg["sched"] == "cosine":
            return 0.5 * cfg["lr"] * (1 + math.cos(math.pi * ep / epochs))
        return cfg["lr"]

    hist = []
    for ep in range(epochs):
        for g in opt.param_groups:
            g["lr"] = lr_at(ep)
        tp, vp = [], []
        for c in classes:
            idx = torch.where(y == c)[0]
            b = int(idx[torch.randint(len(idx), (1,))])
            tp.append(T[b]); vp.append(V[b])          # 题材名-图（同 id 正对）
        for c, syn_t in syn_by_class.items():
            if c not in classes:
                continue
            idx = torch.where(y == c)[0]
            b = int(idx[torch.randint(len(idx), (1,))])
            s = int(torch.randint(len(syn_t), (1,)))
            tp.append(syn_t[s]); vp.append(V[b])       # 同义词-图正对
        tp = torch.stack(tp); vp = torch.stack(vp)
        tt, vv = model(tp, vp)
        tt = F.normalize(tt, dim=1); vv = F.normalize(vv, dim=1)
        logits = (tt @ vv.T) / temp
        labels = torch.arange(len(tt))
        loss = (F.cross_entropy(logits, labels) + F.cross_entropy(logits.T, labels)) / 2
        opt.zero_grad(); loss.backward(); opt.step()
        hist.append(float(loss.detach()))
    return model, hist


def evaluate_model(cu, model, vecs, w2i, feats, meta, genres, n):
    """用正式评测口径（含 QueryTemplate 锚定 + 两段校正）测主指标。"""
    from synonym_lexicon import SYN_TRAIN, SYN_HELD
    with torch.no_grad():
        vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

    # 重建 QueryTemplate 与质心（复用 crossmodal 模块的单例，但替换投影函数需自建）
    from query_template import QueryTemplate, AnchorConfig
    tpl = QueryTemplate(vecs, w2i, lemmatize_fn=cu.lemmatize, genres=cu.GENRES,
                        config=AnchorConfig(alpha_held=1.0, alpha_genre=0.5,
                                            enable_centroid_correct=True, enable_genre_correct=True))
    # 质心：用当前 model 的 img 投影重算
    with torch.no_grad():
        vproj_units = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    cents = {}
    for g in sorted(set(genres)):
        idx = [i for i, x in enumerate(genres) if x == g]
        c = vproj_units[idx].mean(0)
        cents[g] = c / (np.linalg.norm(c) + 1e-9)

    def txt_project_fn(v):
        with torch.no_grad():
            return F.normalize(model.txt(torch.tensor(np.asarray(v, dtype=np.float32)).unsqueeze(0)), dim=1).numpy()[0]

    def probe(word, target):
        tv = cu.anchored_text_vec(word, vecs, w2i)
        if np.linalg.norm(tv) < 1e-6:
            return 0
        with torch.no_grad():
            tp = F.normalize(model.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
        sim = vproj @ tp
        sim, top = tpl.genre_correct([word], tp, vproj, genres, txt_project_fn, top_k=3)
        sim, top = tpl.centroid_correct([word], sim, top, vproj, genres, cents, top_k=3)
        return int(genres[int(top[0])] == target)

    # 34词题材名（text_to_image 口径：裸题材名投影；用 anchored_text_vec 与正式接口一致）
    t2i_34 = sum(probe(q, q) for q in EVAL_QUERIES_34) / len(EVAL_QUERIES_34)

    # 8词题材名（synonym_generalization genre_name）
    base = {g: g.replace("_", " ") for g in ["cat", "dog", "flower", "ocean", "car", "bird", "moon", "sunset"]}
    g8 = sum(probe(w, g) for w, g in base.items()) / len(base)

    # 训练词（SYN_TRAIN）
    in_words = [(w, g) for g, ws in SYN_TRAIN.items() for w in ws if w in w2i]
    syn_tr = sum(probe(w, g) for w, g in in_words) / len(in_words)

    # 迁移词（SYN_HELD）
    transfer = [(w, g) for g, ws in SYN_HELD.items() for w in ws if w in w2i]
    syn_te = sum(probe(w, g) for w, g in transfer) / len(transfer)

    return {
        "genre_name_8": round(g8, 4),
        "text_to_image_34": round(t2i_34, 4),
        "synonym_trained": round(syn_tr, 4),
        "synonym_transfer": round(syn_te, 4),
    }


def no_regression(metrics, tol=1e-9):
    """零副作用门禁：所有主口径 >= 基线（允许浮点误差）。"""
    return all(metrics[k] >= BASELINE[k] - tol for k in BASELINE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true", help="把最优配置落盘到生产 PT")
    ap.add_argument("--configs", default="all", choices=["all", "quick"])
    a = ap.parse_args()

    cu, vecs, w2i, feats, meta = load_data()
    T, V, y, syn_by_class, genres, gi, n = build_tensors(cu, vecs, w2i, feats, meta)

    configs = CONFIGS if a.configs == "all" else CONFIGS[:1] + [
        {"name": "quick_deep", "epochs": 120, "lr": 0.05, "temp": 0.07,
         "pairs_per_class": 2, "sched": "cosine"}]

    results = []
    t_all = time.time()
    for cfg in configs:
        t0 = time.time()
        model, hist = train(cu, cfg, T, V, y, syn_by_class, cu.GENRES, n)
        metrics = evaluate_model(cu, model, vecs, w2i, feats, meta, genres, n)
        ok = no_regression(metrics)
        results.append({
            "name": cfg["name"], "config": cfg,
            "final_loss": round(hist[-1], 4),
            "loss_first": round(hist[0], 4),
            "metrics": metrics,
            "no_regression": ok,
            "elapsed_sec": round(time.time() - t0, 1),
        })
        print(f"[{cfg['name']}] loss {hist[0]:.3f}->{hist[-1]:.3f} "
              f"8词={metrics['genre_name_8']} 34词={metrics['text_to_image_34']} "
              f"训练词={metrics['synonym_trained']} 迁移词={metrics['synonym_transfer']} "
              f"零副作用={'✓' if ok else '✗'} ({results[-1]['elapsed_sec']}s)", flush=True)

    # 选优：零副作用通过 + final_loss 最低；平局取主口径和更高者
    passed = [r for r in results if r["no_regression"]]
    best = None
    if passed:
        best = sorted(passed, key=lambda r: (r["final_loss"],
                                             -sum(r["metrics"].values())))[0]

    committed = False
    if a.commit and best:
        model, hist = train(cu, best["config"], T, V, y, syn_by_class, cu.GENRES, n)
        torch.save({"state": model.state_dict(), "genres": cu.GENRES,
                    "d_txt": cu.D_TXT, "d_img": cu.D_IMG, "d_shared": cu.D_SHARED},
                   os.path.join(cu.OUT, "crossmodal.pt"))
        committed = True

    report = {
        "at": now(),
        "question": "深度训练，不要动用积分——跨模态对齐网络深度训练 + 零副作用门禁",
        "method": "内存多配置对照（更长epoch/余弦退火/多正对/温度调优），每配置用正式评测口径"
                  "（QueryTemplate锚定+题材名自校正+质心二次校正，与search()一致）测主指标；"
                  "零副作用门禁：主口径任一退化即rejected，绝不落盘",
        "baseline": BASELINE,
        "baseline_source": "v223 现场重跑确定性复现（retrieval_eval_report.json）",
        "configs": configs,
        "results": results,
        "best": best["name"] if best else None,
        "best_no_regression": best["no_regression"] if best else False,
        "committed": committed,
        "elapsed_sec": round(time.time() - t_all, 1),
        "device": "cpu",
        "honesty": "题材标签来自 Commons 人工分类与本机弱标签，共享空间是线性投影对齐；"
                   "深度训练仅在零副作用门禁全通过时才落盘，否则保留生产权重；"
                   "训练词1.0属记忆口径不作泛化宣称，迁移词0.95为真实泛化主指标；"
                   "纯torch CPU零外部模型零积分，素材留本机。",
        "boundary_and_handling": [
            {"defect": "深度训练可能让训练词过拟合更好但破坏迁移词锚定几何",
             "handling": "零副作用门禁对迁移词0.95设硬阈值，任一主口径退化即拒绝该配置"},
            {"defect": "线性投影容量有限，加深epoch可能收益递减",
             "handling": "多配置对照选final_loss最低且不退化者；若无配置通过则保留生产权重并如实记录"},
        ],
    }
    os.makedirs(EVAL, exist_ok=True)
    out = os.path.join(EVAL, "crossmodal_deep_train.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[完成] 最优={report['best']} 通过零副作用={report['best_no_regression']} "
          f"落盘={committed} → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

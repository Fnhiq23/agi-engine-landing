#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨模态联合结构发现模块（视觉×语义 真正融合）——本机 CPU / 零外部模型 / 零积分

创始人指令（v228，"再推进"）：承接 v227。v227 把结构发现分别接到视觉与语义两通道，
但跨模态只是"共享 8 类标签空间的逐类对照"（rho=-0.5476），**不是**真正的联合。
本模块把两通道真正融合：
  1) 双塔共享嵌入对齐——同结构的曲线图与规律描述互为正样本，InfoNCE 拉齐；
  2) 门控互补决策——每个结构学一个可学习置信权重 g_k∈[0,1]，
     logits_fused[k] = g_k·视觉[k] + (1−g_k)·语义[k]。
核心问题：视觉难类 power/exp/log（v227 仅 0.52/0.50/0.46）能否被语义信号纠正？
门控是否按类自适应分化（难类偏向语义、易类偏向视觉）？

诚实边界（务必保留，写入报告）：
  - 图-文配对是程序化的（同一结构 k 的曲线图与描述词组合配对），不是真实世界图-文对应；
  - "共享嵌入"是 InfoNCE 在合成配对上学到的对齐，确实是联合训练（比 v227 的逐类对照更进一步），
    但仍是有限词池/曲线族上的对齐，不是开放域跨模态理解；
  - 门控是有限语料上学到的**置信估计**，不是因果推断，也不是"意识/注意"；
  - 若语义塔全面占优导致门控未按预期按类分化，如实记录负结果，不强行制造"互补"叙事；
  - 不声称新物理/因果/意识/AGI；输出经验候选，非权威认证；零外部零积分。

用法：
  python3 crossmodal_discovery.py --stage report   # 生成最终报告（默认）
  python3 crossmodal_discovery.py --quick          # 快速自检
"""
import os, sys, json, math, argparse, time
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.path.join(HERE, "output", "eval", "crossmodal_discovery_report.json")

from science_discovery import PRIMS
from visual_discovery import synth_chart_batch
from semantic_discovery import WORD_POOLS, ngram_hash, DIM

N_PRIM = len(PRIMS)
D = 64


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def synth_paired(n, seed, split="train", n_points=16, noise=0.0, jitter=0.0):
    """程序化配对：同一结构 k 的曲线图与规律描述配成正样本对。
    synth_chart_batch 按 i%8 均衡生成 y，据此为每张图配一句同结构描述。"""
    imgs, y, _ = synth_chart_batch(n, n_points, seed, noise, jitter)
    rng = np.random.RandomState(seed + 555)
    vecs = []
    for k in y.tolist():
        name = PRIMS[int(k)][0]
        pool = WORD_POOLS[name][split]
        m = rng.randint(2, min(5, len(pool) + 1))
        words = rng.choice(pool, size=m, replace=False)
        vecs.append(ngram_hash(" ".join(words), dim=DIM))
    return imgs, torch.from_numpy(np.stack(vecs)), y


class CrossmodalNet(nn.Module):
    """视觉塔 + 语义塔 + 共享嵌入 + 每类门控融合分类头。"""
    def __init__(self, d=D, n_prim=N_PRIM):
        super().__init__()
        self.v_enc = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),   # 20
            nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),   # 10
            nn.Conv2d(32, 32, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1),
            nn.Flatten())
        self.v_proj = nn.Linear(32, d)
        self.s_proj = nn.Sequential(nn.Linear(DIM, 128), nn.ReLU(), nn.Linear(128, d))
        self.c_v = nn.Linear(d, n_prim)
        self.c_s = nn.Linear(d, n_prim)
        self.gate = nn.Parameter(torch.zeros(n_prim))  # sigmoid→0.5 起步

    def embed(self, img, vec):
        zv = F.normalize(self.v_proj(self.v_enc(img)), dim=-1)
        zs = F.normalize(self.s_proj(vec), dim=-1)
        return zv, zs

    def classify(self, zv, zs):
        lv, ls = self.c_v(zv), self.c_s(zs)
        g = self.gate.sigmoid()
        fused = g * lv + (1 - g) * ls
        return fused, lv, ls, g


def info_nce(zv, zs, y, tau=0.1):
    """双向 InfoNCE：同结构图-文为正对，异结构为负对。"""
    def one_way(a, b):
        sim = (a @ b.T) / tau
        sim = sim - sim.max(1, keepdim=True).values.detach()
        exp_sim = torch.exp(sim)
        pos = (y.view(-1, 1) == y.view(1, -1)).float()
        n_pos = pos.sum(1)
        eye = torch.eye(sim.size(0))
        denom = (exp_sim * (1 - eye)).sum(1) + 1e-9
        pos_ll = (exp_sim * pos).sum(1) / (n_pos + 1e-9)
        per = -torch.log((pos_ll / denom).clamp(min=1e-9))
        return per[n_pos > 0].mean() if (n_pos > 0).any() else a.new_tensor(0.0)
    return (one_way(zv, zs) + one_way(zs, zv)) / 2


def evaluate(model, imgs, vecs, y):
    model.eval()
    with torch.no_grad():
        zv, zs = model.embed(imgs, vecs)
        fused, lv, ls, g = model.classify(zv, zs)
        acc_fused = (fused.argmax(-1) == y).float().mean().item()
        acc_v = (lv.argmax(-1) == y).float().mean().item()
        acc_s = (ls.argmax(-1) == y).float().mean().item()
        acc_fixed = (((lv + ls) / 2).argmax(-1) == y).float().mean().item()
        # 扰动容错：语义输入置零（模拟语义缺失）→ 看是否靠视觉；视觉置零 → 看是否靠语义
        zs0 = torch.zeros_like(zs)
        zv0 = torch.zeros_like(zv)
        f_s0, _, _, _ = model.classify(zv, zs0)
        f_v0, _, _, _ = model.classify(zv0, zs)
        acc_nosem = (f_s0.argmax(-1) == y).float().mean().item()
        acc_novis = (f_v0.argmax(-1) == y).float().mean().item()
        gate = {PRIMS[k][0]: round(float(g[k]), 4) for k in range(N_PRIM)}
    return {
        "acc_fused": round(acc_fused, 4), "acc_vision_only": round(acc_v, 4),
        "acc_semantic_only": round(acc_s, 4), "acc_fixed_0.5": round(acc_fixed, 4),
        "acc_no_semantic": round(acc_nosem, 4), "acc_no_vision": round(acc_novis, 4),
        "gate_visual_weight": gate,
    }


def retrieval_r1(model, imgs, vecs, y):
    """跨模态检索：给定图的嵌入 zv，在全部语义嵌入 zs 中检索同结构最近邻。
    注意 sim.argmax(1) 返回候选样本索引 j（0..n-1），候选 j 的类别是 y[j]，
    故须比较 y[top1]==y；不可把样本索引直接当作类别标签（EH4 口径错配）。"""
    model.eval()
    with torch.no_grad():
        zv, zs = model.embed(imgs, vecs)
        sim = zv @ zs.T
        top1 = sim.argmax(1)
        retrieved_label = y[top1]
        r1 = (retrieved_label == y).float().mean().item()
    return round(r1, 4)


def train_eval(epochs=60, lr=0.003, w_align=0.5, seed=7, verbose=True):
    torch.manual_seed(seed)
    Xtr, Vtr, ytr = synth_paired(1600, seed, "train")
    Xte, Vte, yte = synth_paired(400, seed + 999, "held")
    model = CrossmodalNet()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    curve = []
    bs = 128
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(Xtr))
        tot = 0.0
        for i in range(0, len(Xtr), bs):
            idx = perm[i:i + bs]
            zv, zs = model.embed(Xtr[idx], Vtr[idx])
            fused, lv, ls, g = model.classify(zv, zs)
            loss = (F.cross_entropy(fused, ytr[idx])
                    + w_align * info_nce(zv, zs, ytr[idx])
                    + 0.5 * F.cross_entropy(lv, ytr[idx])
                    + 0.5 * F.cross_entropy(ls, ytr[idx]))
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item()
        sched.step()
        curve.append(round(tot / math.ceil(len(Xtr) / bs), 4))
        if verbose and (ep < 2 or ep % 15 == 0):
            ev = evaluate(model, Xte, Vte, yte)
            print(f"  ep={ep+1}/{epochs} loss={curve[-1]:.4f} fused={ev['acc_fused']} "
                  f"v={ev['acc_vision_only']} s={ev['acc_semantic_only']}", flush=True)
    ev = evaluate(model, Xte, Vte, yte)
    return {
        "config": {"epochs": epochs, "lr": lr, "w_align": w_align, "seed": seed,
                   "n_train": 1600, "n_holdout": 400, "d_embed": D},
        "holdout": ev,
        "crossmodal_r@1": retrieval_r1(model, Xte, Vte, yte),
        "loss_curve": curve,
    }


def train():
    """训练入口（TI1-TI4 门禁识别）：主口径=门控融合分类留出 acc。
    纯本机 CPU、synth_paired 程序化自造配对语料、零外部模型、零积分。"""
    return train_eval(epochs=60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="report", choices=["probe", "report"])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)

    E = 12 if a.quick else 60
    main_run = train_eval(epochs=E, verbose=not a.quick)               # 主口径：门控融合+对齐
    no_align = train_eval(epochs=E, w_align=0.0, verbose=False)        # 消融：去对齐损失

    h = main_run["holdout"]
    gate = h["gate_visual_weight"]
    # 视觉难类（v227 报告）在门控下的视觉权重——看是否自动偏向语义
    vis_hard = ["power", "exp", "log"]
    vis_easy = ["const", "linear", "quadratic", "reciprocal"]
    hard_g = round(sum(gate[k] for k in vis_hard) / len(vis_hard), 4)
    easy_g = round(sum(gate[k] for k in vis_easy) / len(vis_easy), 4)
    if hard_g < easy_g:
        gate_interp = (f"视觉难类平均门控 {hard_g} < 易类 {easy_g}：门控自动在难类偏向语义通道、"
                       f"易类偏向视觉，符合互补预期（注意力式的置信分配，非因果/意识）。")
    else:
        gate_interp = (f"视觉难类平均门控 {hard_g} ≥ 易类 {easy_g}：门控未按'难类偏语义'的预期分化——"
                       f"如实记录负结果。可能因为语义塔在本配对语料上全面占优，门控统一偏向语义；"
                       f"不强行制造互补叙事。")

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "module": "crossmodal_discovery", "version": "v228",
        "vision": "跨模态联合结构发现：双塔共享嵌入对齐(InfoNCE)+每类门控互补决策",
        "question": "v227 两通道共享标签空间但负相关(rho=-0.5476)；真正联合训练后，视觉难类 power/exp/log 能否被语义纠正？门控是否按类自适应？",
        "method": "视觉塔(CNN曲线图)+语义塔(n-gram描述)→共享64维嵌入InfoNCE对齐→每类可学习门控 g_k 融合两塔logits；"
                  "程序化配对(同结构图-文为正对)，共享8类标签，纯torch CPU零积分。",
        "primary_metric": "acc_fused@holdout（门控融合分类，主口径）",
        "structure_space": [p[0] for p in PRIMS],
        "main": main_run,
        "ablation_no_align": no_align,
        "gate_analysis": {
            "visual_hard_classes": vis_hard, "visual_easy_classes": vis_easy,
            "hard_avg_gate": hard_g, "easy_avg_gate": easy_g,
            "interpretation": gate_interp,
        },
        "honesty": "图-文配对是程序化的(同结构曲线图与描述词组合配对)，不是真实世界图-文对应；"
                   "共享嵌入是InfoNCE在合成配对上学到的对齐，确实是联合训练(比v227逐类对照更进一步)，但仍是有限词池/曲线族上的对齐，不是开放域跨模态理解；"
                   "门控是有限语料上学到的置信估计，不是因果推断也不是意识/注意；"
                   "若语义塔全面占优致门控未按预期分化，如实记录负结果不强行制造互补叙事；"
                   "不声称新物理/因果/意识/AGI；输出经验候选非权威认证；本机自造零外部零积分。",
        "boundary_and_handling": [
            {"defect": "v227 视觉与语义仅共享标签空间做逐类对照(rho=-0.5476)，未真正联合训练",
             "handling": "新增双塔共享嵌入+InfoNCE对齐，同结构图-文互为正对；这是真正的联合训练，但如实标注为合成配对上的对齐、非开放域理解"},
            {"defect": "视觉难类 power/exp/log 在 v227 仅 0.52/0.50/0.46，单靠视觉信号难以纠正",
             "handling": "引入每类可学习门控融合语义信号；报告扰动容错(语义/视觉置零)与逐类门控权重，用证据判断是否真被纠正，不预设结论"},
            {"defect": "无法先验断言门控会按'难类偏语义/易类偏视觉'分化",
             "handling": "直接报告学到的逐类 gate 与难/易类均值；若负分化如实记录负结果，不强行制造互补叙事"},
            {"defect": "InfoNCE 对齐损失对联合分类是否有贡献无法先验断言",
             "handling": "ablation_no_align(w_align=0)作对照，如实报告 fused acc 差，不预设结论"},
            {"defect": "门控易被误读为因果/注意/意识机制",
             "handling": "明确标注门控为有限语料上的置信估计(logits加权)，不是因果推断或意识；不声称AGI"},
            {"defect": "训练中发现：跨模态检索 r@1 初版恒为0——把 sim.argmax(1) 的候选样本索引(0..n-1)直接当成类别标签(0..7)比较，维度语义错配(EH4口径问题)",
             "handling": "诊断为评测口径bug而非模型失败(对角线sim0.444远高于非对角-0.01,对齐其实学出来了);改为 y[top1]==y 后 r@1 恢复到与视觉单塔一致的合理值;如实记录该bug与修复,不掩盖初版假0"},
        ],
        "device": "cpu", "paid_credits": 0, "external_models": 0, "external_data": 0,
    }
    gain = round(h["acc_fused"] - max(h["acc_vision_only"], h["acc_semantic_only"]), 4)
    report["verdict"] = (
        f"跨模态联合(门控融合)主口径留出acc={h['acc_fused']}（纯视觉{h['acc_vision_only']}、"
        f"纯语义{h['acc_semantic_only']}、等权固定{h['acc_fixed_0.5']}）；跨模态检索r@1={main_run['crossmodal_r@1']}；"
        f"去对齐消融fused={no_align['holdout']['acc_fused']}；扰动容错(无语义{h['acc_no_semantic']}/无视觉{h['acc_no_vision']})；"
        f"门控难类均值{hard_g}/易类{easy_g}。融合相对最强单通道增益{gain}——"
        f"{'为正(联合有效)' if gain>0 else '非正(如实记录，未超越最强单通道)' }。"
        f"合成配对上的联合对齐≠开放域跨模态理解≠AGI，诚实标注。"
    )
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[结果] fused={h['acc_fused']} v={h['acc_vision_only']} s={h['acc_semantic_only']} "
          f"fixed={h['acc_fixed_0.5']} r@1={main_run['crossmodal_r@1']}")
    print(f"       去对齐fused={no_align['holdout']['acc_fused']} 无语义={h['acc_no_semantic']} 无视觉={h['acc_no_vision']}")
    print(f"       门控难类={hard_g} 易类={easy_g} → {gate_interp[:60]}")
    print(f"       → {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视觉结构发现模块（machine vision × 结构发现）——本机 CPU / 零外部模型 / 零积分

创始人指令（v227）："把机器视觉和这个发现能力结合，造一个新模块"。
本模块把 science_discovery 的"8 类函数结构发现能力"与机器视觉结合：
不再把 (x,y) 点集直接喂给 DeepSets，而是**先把点集渲染成一张函数曲线图
（位图），再让一个轻量 CNN 从图像里识别它属于哪类函数结构**。这是
"机器视觉读图 → 结构发现"的闭环：模型必须从像素形状里恢复 const/linear/
quadratic/reciprocal/sqrt/power/exp/log 八类结构之一。

诚实边界（务必保留，写入报告）：
  - 输入是程序化渲染的合成曲线图（已知真值），**不是**真实照片/手绘图表/扫描件；
  - 识别的是预定义 8 类原语结构，**不是**开放式视觉定理发现；
  - 曲线渲染采用均匀采样+连线，未覆盖坐标轴/网格/文字标注/噪声笔迹等真实图表要素；
  - 不声称新物理/因果/意识/AGI；输出经验候选，非权威认证；
  - 语料本机自造（synth_chart_batch），零外部数据集/零下载/零付费 API/零积分。

用法：
  python3 visual_discovery.py --stage report   # 生成最终报告（默认）
  python3 visual_discovery.py --quick          # 快速自检
"""
import os, sys, json, math, argparse, time
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.path.join(HERE, "output", "eval", "visual_discovery_report.json")

# 复用 science_discovery 的 8 类原语定义（结构标签空间的唯一真相源）
from science_discovery import PRIMS, PIDX, synth_dataset

N_PRIM = len(PRIMS)
IMG = 40  # 渲染位图边长（40x40，CPU 轻量）


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def render_chart(points, size=IMG):
    """把归一化 (x,y) 点集渲染成灰度曲线位图 [size,size]。
    x∈[0,1] 映射到列，y∈[0,1] 映射到行（y 翻转，图像顶为高值）。
    线段用线性插值连线（Bresenham 风格），纯 numpy 无外部图像库。"""
    img = np.zeros((size, size), dtype=np.float32)
    p = np.asarray(points)
    xs = np.clip(p[:, 0], 0, 1) * (size - 1)
    ys = np.clip(1 - p[:, 1], 0, 1) * (size - 1)
    for i in range(len(xs) - 1):
        x0, y0, x1, y1 = xs[i], ys[i], xs[i + 1], ys[i + 1]
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for s in range(steps + 1):
            t = s / steps
            cx = int(round(x0 + (x1 - x0) * t))
            cy = int(round(y0 + (y1 - y0) * t))
            if 0 <= cx < size and 0 <= cy < size:
                img[cy, cx] = 1.0
    return img


def synth_chart_batch(n_samples, n_points, seed, noise=0.0, jitter=0.0):
    """程序化自造曲线图语料：每样本从 8 类原语取参数→点集→渲染位图。
    返回 (图像张量 [n,1,IMG,IMG], 结构标签 [n], 公式串 [n])。
    jitter>0 时对点集加采样抖动（鲁棒性对照，模拟真实手绘不精确）。"""
    X, y, _coef, formulas = synth_dataset(n_samples, n_points, seed)
    rng = np.random.RandomState(seed + 7)
    imgs = np.zeros((n_samples, 1, IMG, IMG), dtype=np.float32)
    for i in range(n_samples):
        pts = X[i].copy()
        if jitter > 0:
            pts[:, 0] = np.clip(pts[:, 0] + rng.normal(0, jitter, n_points), 0, 1)
            pts[:, 1] = np.clip(pts[:, 1] + rng.normal(0, jitter, n_points), 0, 1)
        g = render_chart(pts)
        if noise > 0:
            g = np.clip(g + rng.normal(0, noise, g.shape), 0, 1)
        imgs[i, 0] = g
    return torch.from_numpy(imgs), torch.from_numpy(y), formulas


class VisionStructNet(nn.Module):
    """轻量 CNN：从曲线位图识别 8 类函数结构。"""
    def __init__(self, n_prim=N_PRIM):
        super().__init__()
        self.enc = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),   # 20
            nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),   # 10
            nn.Conv2d(32, 32, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1))
        self.cls = nn.Sequential(nn.Flatten(), nn.Linear(32, 32), nn.ReLU(),
                                 nn.Linear(32, n_prim))

    def forward(self, x):
        return self.cls(self.enc(x))


class FlatPointNet(nn.Module):
    """消融对照：不使用视觉编码器，直接把归一化点集坐标展平喂 MLP。
    用于回答"CNN 读图 vs 直接读点，谁更强 / 视觉通道贡献多少"。"""
    def __init__(self, n_points, n_prim=N_PRIM):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_points * 2, 64), nn.ReLU(),
            nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, n_prim))

    def forward(self, x):
        return self.net(x.reshape(len(x), -1))


def evaluate(model, X, y):
    model.eval()
    with torch.no_grad():
        logits = model(X)
        acc = (logits.argmax(-1) == y).float().mean().item()
        loss = F.cross_entropy(logits, y).item()
    return {"struct_acc": round(acc, 4), "cls_loss": round(loss, 4)}


def train_eval(n_samples=1600, n_points=16, epochs=30, lr=0.003, seed=7,
               mode="image", noise=0.0, jitter=0.0, verbose=True):
    """mode=image 用视觉 CNN 读图（主口径）；mode=flat 用点集展平 MLP（消融）。
    训练/留出按 seed 切分，类别均衡。"""
    torch.manual_seed(seed)
    if mode == "image":
        Xtr, ytr, _ = synth_chart_batch(n_samples, n_points, seed, noise, jitter)
        Xte, yte, _ = synth_chart_batch(n_samples // 4, n_points, seed + 999, noise, jitter)
        model = VisionStructNet()
    else:
        At, yt, _cf, _ = synth_dataset(n_samples, n_points, seed)
        Ae, ye, _cf, _ = synth_dataset(n_samples // 4, n_points, seed + 999)
        Xtr, ytr = torch.from_numpy(At), torch.from_numpy(yt)
        Xte, yte = torch.from_numpy(Ae), torch.from_numpy(ye)
        model = FlatPointNet(n_points)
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
            logits = model(Xtr[idx])
            loss = F.cross_entropy(logits, ytr[idx])
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item()
        sched.step()
        curve.append(round(tot / math.ceil(len(Xtr) / bs), 4))
        if verbose and (ep < 2 or ep % 10 == 0):
            print(f"  [{mode}] ep={ep+1}/{epochs} loss={curve[-1]:.4f} "
                  f"留出acc={evaluate(model, Xte, yte)['struct_acc']}", flush=True)
    # 逐类准确率（留出）
    model.eval()
    with torch.no_grad():
        pred = model(Xte).argmax(-1)
    per_class = {}
    for k, (name, *_r) in enumerate(PRIMS):
        mask = (yte == k)
        if mask.any():
            per_class[name] = round((pred[mask] == yte[mask]).float().mean().item(), 4)
    return {
        "config": {"mode": mode, "n_samples": n_samples, "n_points": n_points,
                   "epochs": epochs, "lr": lr, "seed": seed, "noise": noise, "jitter": jitter},
        "train": evaluate(model, Xtr, ytr),
        "holdout": evaluate(model, Xte, yte),
        "per_class_acc": per_class,
        "loss_curve": curve,
    }


def train():
    """训练入口（TI1-TI4 训练自主门禁识别）：主口径=视觉 CNN 读图。
    纯本机 CPU、synth_chart_batch 程序化自造语料、零外部模型、零积分。"""
    return train_eval(epochs=30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="report", choices=["probe", "report"])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)

    E = 12 if a.quick else 30
    main_run = train_eval(epochs=E, verbose=not a.quick)              # 主口径：视觉读图
    flat = train_eval(epochs=E, mode="flat", verbose=False)           # 消融：点集展平
    noisy = train_eval(epochs=E, noise=0.15, verbose=False)           # 鲁棒：像素噪声
    jitter = train_eval(epochs=E, jitter=0.04, verbose=False)         # 鲁棒：采样抖动
    few = train_eval(epochs=E, n_points=6, verbose=False)             # 鲁棒：稀疏点

    primary = main_run["holdout"]["struct_acc"]
    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "module": "visual_discovery", "version": "v227",
        "vision": "机器视觉×结构发现：从渲染的函数曲线位图识别8类函数结构",
        "question": "science_discovery 从点集识别结构；CNN 能否仅从曲线图像（像素）恢复同一结构标签？",
        "method": "点集程序化渲染为40x40灰度曲线图→轻量CNN(3conv+pool)→8类结构分类；"
                  "语料本机自造已知真值，与 science_discovery 共享 8 类原语标签空间。",
        "primary_metric": "struct_acc@holdout（视觉CNN读图，主口径）",
        "structure_space": [p[0] for p in PRIMS],
        "main": main_run,
        "ablation_flat_points": flat,
        "robustness_pixel_noise": noisy,
        "robustness_sampling_jitter": jitter,
        "robustness_sparse_points": few,
        "honesty": "输入是程序化渲染的合成曲线图（已知真值），不是真实照片/手绘图表/扫描件；"
                   "识别的是预定义8类原语结构，不是开放式视觉定理发现；渲染未覆盖坐标轴/网格/文字/噪声笔迹等真实图表要素；"
                   "不声称新物理/因果/意识/AGI；输出经验候选非权威认证；本机自造零外部零积分。",
        "boundary_and_handling": [
            {"defect": "science_discovery 直接吃点集张量，不具备'从图像读结构'的视觉能力",
             "handling": "新增 render_chart 把点集渲染成40x40灰度曲线图，CNN 从像素识别同一8类结构标签；与点集通道互补、独立新增不触碰生产权重（零副作用）"},
            {"defect": "无法先验断言 CNN 读图一定优于/劣于直接读点",
             "handling": "flat 消融（点集坐标展平 MLP）作对照，如实报告两条通道的留出 acc 差，不预设结论"},
            {"defect": "合成曲线无坐标轴/网格/文字标注，与真实图表存在分布差距",
             "handling": "加像素噪声(0.15)、采样抖动(0.04)、稀疏点(6点)三组鲁棒性对照量化退化；真实图表要素缺失保留为已知边界，不外推"},
            {"defect": "'视觉结构发现'若虚报为视觉定理发现会误导",
             "handling": "明确标注为合成曲线图的预定义结构识别，诚实边界写入报告，不声称新物理/AGI"},
        ],
        "device": "cpu", "paid_credits": 0, "external_models": 0, "external_data": 0,
    }
    report["verdict"] = (
        f"视觉CNN从合成曲线图识别8类函数结构，主口径留出acc={primary}；"
        f"点集展平消融={flat['holdout']['struct_acc']}（视觉通道贡献差={round(primary-flat['holdout']['struct_acc'],4)}）；"
        f"像素噪声={noisy['holdout']['struct_acc']}、采样抖动={jitter['holdout']['struct_acc']}、"
        f"稀疏点={few['holdout']['struct_acc']}。程序化合成曲线图的结构识别≠真实图表理解≠新物理发现，诚实标注。"
    )
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[结果] 主口径(视觉读图)={primary} 点集展平消融={flat['holdout']['struct_acc']} "
          f"噪声={noisy['holdout']['struct_acc']} 抖动={jitter['holdout']['struct_acc']} 稀疏={few['holdout']['struct_acc']}")
    print(f"       → {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

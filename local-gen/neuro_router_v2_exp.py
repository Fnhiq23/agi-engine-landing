#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经路由器 v2 特征方案实验——用项目真实标注语料，对比多种特征表示在严格留出集上的泛化。

第一性原理：v233 神经路由器泛化仅 52% 的根因不是网络容量，而是
  ①训练词表每类仅 2 个词（拟合/fit），项目真实积累的 74 条主集从未用于训练；
  ②输入特征 c%16 仅 16 桶，严重哈希碰撞，字形相近词无共享信号。
本实验用项目真实 MAIN_SET(74) 训练，HOLDOUT(40)+PARAPHRASE(40) 严格留出评测，
对比多种特征方案，用数据决定 v2 架构。零外部数据/零下载/零积分。
"""
import os, json, math, random
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
SETS = json.load(open(os.path.join(HERE, "neuro_router_eval_sets.json"), encoding="utf-8"))
ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]
N_ACT = len(ACTIONS)

# ── 语料：项目真实标注 ─────────────────────────────────────────────
def flatten(d):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out[k] = list(v.get("t", [])) + list(v.get("n", [])) + list(v.get("c", []))
        else:
            out[k] = list(v)
    return out

MAIN = flatten(SETS["MAIN_SET"])
HOLD = flatten(SETS["HOLDOUT_SET"])
PARA = flatten(SETS["PARAPHRASE_SET"])

# 数据增强：填充词组合（不改变意图，增加表层多样性）——仅用于训练
FILLERS = ["请", "帮我", "一下", "这个", "这些", "的", "任务", "现在", "这个东西", ""]

def augment(text, rng, n=6):
    """围绕真实同义表达做表层增强：加填充词前后缀。标签不变。"""
    out = {text}
    for _ in range(n):
        f1 = FILLERS[rng.randrange(len(FILLERS))]
        f2 = FILLERS[rng.randrange(len(FILLERS))]
        out.add(f1 + text + f2)
    return list(out)

# ── 特征提取方案 ────────────────────────────────────────────────────
def feat_charhash(text, n=16):
    """v233 基线：unigram+bigram 哈希 n 桶，L1 归一。"""
    v = np.zeros(n, dtype=np.float64)
    ch = list(str(text))
    for i, c in enumerate(ch):
        c = ord(c)
        v[c % n] += 1.0
        if i + 1 < len(ch):
            v[(c * 31 + ord(ch[i+1])) % n] += 1.0
    s = v.sum()
    return v / s if s > 0 else v

def feat_multihash(text, n=64):
    """v2：unigram+bigram+trigram 多哈希 + 两个独立盐，n 桶。字符信号更密集、碰撞更少。"""
    v = np.zeros(n, dtype=np.float64)
    ch = [ord(c) for c in str(text)]
    for i, c in enumerate(ch):
        v[c % n] += 1.0
        v[(c * 2654435761) % n] += 0.5           # 独立盐，打散碰撞
        if i + 1 < len(ch):
            d = ch[i+1]
            v[(c * 31 + d) % n] += 1.0
            v[(c * 131 + d * 7) % n] += 0.5
        if i + 2 < len(ch):
            e = ch[i+2]
            v[(c * 31 * 31 + ch[i+1] * 31 + e) % n] += 0.7
    s = v.sum()
    return v / s if s > 0 else v

def feat_multihash_bytes(text, n=64):
    """v2b：在 multihash 基础上加 UTF-8 字节 unigram（捕捉中英字符底层形态）。"""
    v = feat_multihash(text, n).copy() * 0.8
    b = np.zeros(n, dtype=np.float64)
    for x in str(text).encode("utf-8"):
        b[x % n] += 1.0
    s = b.sum()
    if s > 0:
        v += 0.2 * (b / s)
    s = v.sum()
    return v / s if s > 0 else v

FEATS = {
    "baseline_hash16": lambda t: feat_charhash(t, 16),
    "multihash64": lambda t: feat_multihash(t, 64),
    "multihash_bytes64": lambda t: feat_multihash_bytes(t, 64),
}

# ── 数据与网络 ─────────────────────────────────────────────────────
def build_ds(feat, seed=7, aug=6):
    rng = random.Random(seed)
    X, y = [], []
    for k, act in enumerate(ACTIONS):
        for text in MAIN[act]:
            for t in augment(text, rng, aug):
                X.append(feat(t)); y.append(k)
    return torch.tensor(np.array(X), dtype=torch.float32), torch.tensor(y, dtype=torch.long)

def eval_set(model, feat, d):
    X = torch.tensor(np.array([feat(t) for act in ACTIONS for t in d[act]]), dtype=torch.float32)
    y = torch.tensor([k for k, act in enumerate(ACTIONS) for _ in d[act]], dtype=torch.long)
    model.eval()
    with torch.no_grad():
        acc = (model(X).argmax(-1) == y).float().mean().item()
    return acc

class Net(nn.Module):
    def __init__(self, n_in, dim=48):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, dim), nn.ReLU(), nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, N_ACT))
    def forward(self, x): return self.net(x)

def train(X, y, n_in, epochs=180, seed=7):
    torch.manual_seed(seed)
    m = Net(n_in)
    opt = torch.optim.Adam(m.parameters(), lr=0.004)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    for ep in range(epochs):
        m.train(); perm = torch.randperm(len(X))
        for i in range(0, len(X), 32):
            idx = perm[i:i+32]
            loss = F.cross_entropy(m(X[idx]), y[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sch.step()
    return m

def main():
    print("语料: MAIN(训练)=%d  HOLDOUT(留出)=%d  PARAPHRASE(留出)=%d" %
          (sum(len(v) for v in MAIN.values()), sum(len(v) for v in HOLD.values()), sum(len(v) for v in PARA.values())))
    print("随机基线 = %.1f%%\n" % (100.0 / N_ACT))
    results = {}
    for name, feat in FEATS.items():
        n_in = len(feat("测试"))
        X, y = build_ds(feat)
        # 多种子取均值，避免单次随机性误导
        accs = []
        for sd in [7, 13, 21]:
            m = train(X, y, n_in, seed=sd)
            accs.append((eval_set(m, feat, HOLD), eval_set(m, feat, PARA)))
        hold = sum(a[0] for a in accs) / len(accs)
        para = sum(a[1] for a in accs) / len(accs)
        results[name] = {"n_in": n_in, "holdout": round(hold, 4), "paraphrase": round(para, 4)}
        print("%-20s dim=%3d  HOLDOUT=%5.1f%%  PARAPHRASE=%5.1f%%" % (name, n_in, hold*100, para*100))
    out = os.path.join(HERE, "output", "eval", "neuro_router_v2_exp.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(results, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\n实验报告:", out)

if __name__ == "__main__":
    main()

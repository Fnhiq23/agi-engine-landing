#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经路由器 v2 实验2——词级语义特征（第一性原理：字符哈希破坏语义单元）。

诊断结论：v233 及 exp1 在多哈希特征下 train=100% / holdout=35-42% = 过拟合。
字符哈希把"拟合"拆成单字再哈希到16桶，同义表达缺乏共享语义信号。
本实验用【词级特征】：中文按词/bigram、英文按 word token 提取语义单元，
从训练语料(MAIN_SET)自动构建词表，OOV 用哈希兜底。严格留出 HOLDOUT+PARAPHRASE 不参与训练。
"""
import os, json, re, random
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
SETS = json.load(open(os.path.join(HERE, "neuro_router_eval_sets.json"), encoding="utf-8"))
ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]

def flatten(d):
    out = {}
    for k, v in d.items():
        out[k] = (list(v.get("t", [])) + list(v.get("n", [])) + list(v.get("c", []))) if isinstance(v, dict) else list(v)
    return out
MAIN = flatten(SETS["MAIN_SET"]); HOLD = flatten(SETS["HOLDOUT_SET"]); PARA = flatten(SETS["PARAPHRASE_SET"])

STOP = set("的这那个一些是我把用给对和在与为从到有做看找按让就都还也很不没之其以将被使再更上下里后前中大小怎么什么能否会要请帮我你他她它们又只并或但如比如所说言语道一二三四五六七八九十")
def tokens(text):
    """词级语义单元：中文单字(去停用)+相邻bigram + 英文/数字word。"""
    s = str(text).lower()
    toks = []
    # 英文/数字词
    for w in re.findall(r"[a-z]{2,}|\d+", s):
        toks.append("w:" + w)
    # 中文字符（去停用）
    zh = [c for c in s if "\u4e00" <= c <= "\u9fff"]
    for c in zh:
        if c not in STOP:
            toks.append("c:" + c)
    for i in range(len(zh) - 1):
        if zh[i] not in STOP or zh[i+1] not in STOP:
            toks.append("b:" + zh[i] + zh[i+1])
    return toks

def build_vocab(seed_texts, min_df=1):
    from collections import Counter
    df = Counter()
    for t in seed_texts:
        for x in set(tokens(t)):
            df[x] += 1
    vocab = {x: i for i, x in enumerate(sorted(k for k, v in df.items() if v >= min_df))}
    return vocab

def feat_word(text, vocab, n_hash=32):
    """词级 one-hot（词表内）+ 词哈希兜底（OOV），L2 归一。"""
    d = len(vocab)
    v = np.zeros(d + n_hash, dtype=np.float64)
    for x in tokens(text):
        if x in vocab:
            v[vocab[x]] += 1.0
        else:
            h = 0
            for c in x:
                h = (h * 131 + ord(c)) & 0xffffffff
            v[d + (h % n_hash)] += 0.5
    n = np.linalg.norm(v)
    return v / n if n > 0 else v

FILLERS = ["请", "帮我", "一下", "这个", "这些", "任务", "现在", ""]
def augment(text, rng, n=8):
    out = {text}
    for _ in range(n):
        out.add(rng.choice(FILLERS) + text + rng.choice(FILLERS))
    return list(out)

class Net(nn.Module):
    def __init__(self, n_in, dim=64):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, dim), nn.ReLU(), nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, len(ACTIONS)))
    def forward(self, x): return self.net(x)

def build_ds(feat, seed=7, aug=8):
    rng = random.Random(seed); X, y = [], []
    for k, act in enumerate(ACTIONS):
        for text in MAIN[act]:
            for t in augment(text, rng, aug):
                X.append(feat(t)); y.append(k)
    return torch.tensor(np.array(X), dtype=torch.float32), torch.tensor(y, dtype=torch.long)

def ev(model, feat, d):
    X = torch.tensor(np.array([feat(t) for a in ACTIONS for t in d[a]]), dtype=torch.float32)
    y = torch.tensor([k for k, a in enumerate(ACTIONS) for _ in d[a]], dtype=torch.long)
    model.eval()
    with torch.no_grad():
        return (model(X).argmax(-1) == y).float().mean().item()

def train(X, y, n_in, epochs=200, seed=7):
    torch.manual_seed(seed)
    m = Net(n_in); opt = torch.optim.Adam(m.parameters(), lr=0.005)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    for ep in range(epochs):
        m.train(); perm = torch.randperm(len(X))
        for i in range(0, len(X), 32):
            idx = perm[i:i+32]; loss = F.cross_entropy(m(X[idx]), y[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sch.step()
    return m

def main():
    seed_texts = [t for a in ACTIONS for t in MAIN[a]]
    vocab = build_vocab(seed_texts)
    print("词表规模:", len(vocab), " 训练主集:", len(seed_texts), " 留出 HOLD:", sum(len(v) for v in HOLD.values()), " PARA:", sum(len(v) for v in PARA.values()))
    print("随机基线 = 12.5%\n")
    feat = lambda t: feat_word(t, vocab)
    n_in = len(feat("测试"))
    X, y = build_ds(feat)
    print("增强后训练样本:", len(X), " 特征维度:", n_in)
    rec = []
    for sd in [7, 13, 21, 42]:
        m = train(X, y, n_in, seed=sd)
        m.eval()
        with torch.no_grad():
            tr = (m(X).argmax(-1) == y).float().mean().item()
        h, p = ev(m, feat, HOLD), ev(m, feat, PARA)
        rec.append((tr, h, p))
        print(f"  seed={sd}: train={tr*100:.1f}% HOLDOUT={h*100:.1f}% PARAPHRASE={p*100:.1f}%")
    avg = [sum(r[i] for r in rec)/len(rec) for i in range(3)]
    print("\n均值: train=%.1f%% HOLDOUT=%.1f%% PARAPHRASE=%.1f%%" % tuple(x*100 for x in avg))
    out = os.path.join(HERE, "output", "eval", "neuro_router_v2_exp2.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"vocab_size": len(vocab), "n_in": n_in, "train": round(avg[0],4),
               "holdout": round(avg[1],4), "paraphrase": round(avg[2],4)}, open(out,"w"), indent=2)
    # 保存词表供 v2 正式版复用
    json.dump({"vocab": vocab, "actions": ACTIONS}, open(os.path.join(HERE,"neuro_router_v2_vocab.json"),"w"), ensure_ascii=False)
    print("报告:", out)

if __name__ == "__main__":
    main()

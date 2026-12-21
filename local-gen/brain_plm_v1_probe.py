#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4.13 破宪实验：用开源预训练句向量(bge-small-zh)作语义底座，本体分类头快速训练。
方向验证：严格留出 HOLDOUT/PARAPHRASE/OOD，看能否突破 v3 的 72.5% 天花板。
诚实边界：底座=公开预训练模型(本地运行/零付费API/零用户数据外传)；分类头=本体训练。
"""
import json, os, numpy as np
import torch
from transformers import AutoTokenizer, AutoModel

MODEL = "/root/.cache/hf/bge-small-zh-v1.5"
SETS = "/workspace/agi-engine-landing/local-gen/neuro_router_eval_sets.json"

tok = AutoTokenizer.from_pretrained(MODEL)
mdl = AutoModel.from_pretrained(MODEL)
mdl.eval()
ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]


def encode(texts, batch=32, instruction=""):
    """mean-pooling + L2 normalize（bge 标准句向量）。"""
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            chunk = [instruction + t for t in texts[i:i+batch]]
            enc = tok(chunk, padding=True, truncation=True, max_length=64, return_tensors="pt")
            h = mdl(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            v = (h * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
            v = torch.nn.functional.normalize(v, p=2, dim=-1)
            out.append(v.numpy())
    return np.concatenate(out, axis=0)


def flat_main(d):
    """MAIN_SET 每类 t/n/c 全部展平为训练样本。"""
    xs, ys = [], []
    for a in ACTIONS:
        grp = d["MAIN_SET"][a]
        for key in ("t", "n", "c"):
            for t in grp.get(key, []):
                xs.append(t); ys.append(a)
    return xs, ys


def flatten_dict(d):
    xs, ys = [], []
    for a in ACTIONS:
        for t in d[a]:
            xs.append(t); ys.append(a)
    return xs, ys


def acc_centroid(Xtr, ytr, Xte, yte):
    """零样本质心最近邻（cosine）。"""
    cent = []
    for a in ACTIONS:
        v = Xtr[np.array(ytr) == a].mean(0)
        cent.append(v / (np.linalg.norm(v) + 1e-9))
    cent = np.array(cent)
    sim = Xte @ cent.T
    pred = [ACTIONS[i] for i in sim.argmax(1)]
    return sum(p == g for p, g in zip(pred, yte)) / len(yte), pred


def acc_logistic(Xtr, ytr, Xte, yte, C=1.0):
    from sklearn.linear_model import LogisticRegression
    clf = LogisticRegression(C=C, max_iter=2000)
    clf.fit(Xtr, ytr)
    pred = clf.predict(Xte)
    return sum(p == g for p, g in zip(pred, yte)) / len(yte), pred


def acc_mlp(Xtr, ytr, Xte, yte, epochs=300, seed=7):
    """本体轻量 MLP：Linear(512,64)->ReLU->Linear(64,8)。"""
    torch.manual_seed(seed)
    Xt = torch.tensor(Xtr, dtype=torch.float32)
    yt = torch.tensor([ACTIONS.index(a) for a in ytr], dtype=torch.long)
    Xe = torch.tensor(Xte, dtype=torch.float32)
    net = torch.nn.Sequential(torch.nn.Linear(512, 64), torch.nn.ReLU(), torch.nn.Linear(64, 8))
    opt = torch.optim.Adam(net.parameters(), lr=0.01, weight_decay=1e-4)
    lossf = torch.nn.CrossEntropyLoss()
    net.train()
    for _ in range(epochs):
        opt.zero_grad(); loss = lossf(net(Xt), yt); loss.backward(); opt.step()
    net.eval()
    with torch.no_grad():
        pred = net(Xe).argmax(1).numpy()
    py = [ACTIONS[i] for i in pred]
    return sum(p == g for p, g in zip(py, yte)) / len(yte), py, loss.item()


def main():
    d = json.load(open(SETS))
    xtr, ytr = flat_main(d)
    xho, yho = flatten_dict(d["HOLDOUT_SET"])
    xpa, ypa = flatten_dict(d["PARAPHRASE_SET"])
    ood = d["OUT_OF_DOMAIN_SET"]
    print(f"train={len(xtr)} holdout={len(xho)} para={len(xpa)} ood={len(ood)}")
    print("encoding all sets ...")
    Xtr = encode(xtr); Xho = encode(xho); Xpa = encode(xpa); Xood = encode(ood)
    sets = [("HOLDOUT", Xho, yho), ("PARAPHRASE", Xpa, ypa)]
    for name, fn in [("centroid", acc_centroid), ("logistic", acc_logistic), ("mlp", acc_mlp)]:
        print(f"\n=== {name} ===")
        for sname, X, y in sets:
            r = fn(Xtr, ytr, X, y)
            print(f"  {sname}: {r[0]*100:.1f}%")
        # OOD 误命中：质心/分类器是否给 OOD 高置信（用最大概率/相似度）
        if name == "centroid":
            cent = np.array([Xtr[np.array(ytr)==a].mean(0)/(np.linalg.norm(Xtr[np.array(ytr)==a].mean(0))+1e-9) for a in ACTIONS])
            sim = (Xood @ cent.T).max(1)
            print(f"  OOD max-sim mean={sim.mean():.3f} (>0.7 视为潜在误命中)")
        if name == "mlp":
            torch.manual_seed(7)
            Xt = torch.tensor(Xtr, dtype=torch.float32); yt = torch.tensor([ACTIONS.index(a) for a in ytr], dtype=torch.long)
            net = torch.nn.Sequential(torch.nn.Linear(512,64), torch.nn.ReLU(), torch.nn.Linear(64,8))
            opt = torch.optim.Adam(net.parameters(), lr=0.01, weight_decay=1e-4); lf = torch.nn.CrossEntropyLoss()
            for _ in range(300):
                opt.zero_grad(); lf(net(Xt), yt).backward(); opt.step()
            net.eval()
            with torch.no_grad():
                p = torch.softmax(net(torch.tensor(Xood,dtype=torch.float32)),-1).max(1).values.numpy()
            print(f"  OOD max-conf mean={p.mean():.3f} (>0.8 视为潜在误命中)")


if __name__ == "__main__":
    main()

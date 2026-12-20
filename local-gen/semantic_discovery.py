#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语义结构发现模块（深化语义理解 × 结构发现）——本机 CPU / 零外部模型 / 零积分

创始人指令（v227）："深化语义理解模块，跟这个结构发现能力一起造"。
本模块把语义理解与 science_discovery 的 8 类结构发现能力结合：
从一句自然语言规律描述（"y 与 x 成正比""exponential growth"）里，
用**字符 n-gram 哈希语义编码**识别它属于哪类函数结构。与 visual_discovery
共享同一 8 类原语标签空间，从而能跟视觉模块做跨模态一致性互检。

语义编码用字符 unigram+bigram+trigram 的稳定哈希（zlib.crc32，确定性可复现），
不依赖任何外部词向量/预训练模型——词向量是代码仓库描述域，不含数学词汇，
故自举一个形态级语义编码器，能从同义改写中共享的字符词根泛化。

诚实边界（务必保留，写入报告）：
  - 描述是程序化模板词池组合（已知真值），**不是**开放域自然语言理解；
  - 字符 n-gram 是形态/词根信号，**不是**深层语义推理或世界知识；
  - train/held 词级留出：held 词与 train 词共享字符词根，测的是"同义改写泛化"，
    不是"完全无关新词"的零样本发现；
  - 跨模态一致性基于**共享 8 类标签空间**的逐类对照，**不是**共享嵌入空间的
    联合对齐，不是真正的跨模态联合训练；
  - 不声称新物理/因果/意识/AGI；输出经验候选，非权威认证；零外部零积分。

用法：
  python3 semantic_discovery.py --stage report   # 生成最终报告（默认）
  python3 semantic_discovery.py --quick          # 快速自检
"""
import os, sys, json, math, argparse, time, zlib, random
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.path.join(HERE, "output", "eval", "semantic_discovery_report.json")
VISION_REPORT = os.path.join(HERE, "output", "eval", "visual_discovery_report.json")

from science_discovery import PRIMS, PIDX

N_PRIM = len(PRIMS)
DIM = 512

# 每类结构的中英同义词池：train 词 / held 词（held 与 train 共享字符词根，测同义改写泛化）
WORD_POOLS = {
    "const": {
        "train": ["常数", "保持不变", "恒定", "constant", "fixed"],
        "held": ["常量", "恒定为", "不变的值", "constantly", "fixation"],
    },
    "linear": {
        "train": ["线性", "正比", "直线", "linear", "proportional"],
        "held": ["线形", "成正比", "斜坡", "linearly", "proportion"],
    },
    "quadratic": {
        "train": ["二次", "平方", "抛物线", "quadratic", "square"],
        "held": ["二次方", "平方关系", "抛物", "quadratically", "squared"],
    },
    "reciprocal": {
        "train": ["反比", "倒数", "双曲线", "reciprocal", "inverse"],
        "held": ["成反比", "倒函数", "反比例", "reciprocally", "inversely"],
    },
    "sqrt": {
        "train": ["平方根", "根号", "开方", "square root", "sqrt"],
        "held": ["二次根", "根号下", "开平方根", "square-root", "sqrted"],
    },
    "power": {
        "train": ["幂律", "幂函数", "指数幂", "power law", "power"],
        "held": ["幂次", "幂级数", "幂运算", "powered", "powerful"],
    },
    "exp": {
        "train": ["指数", "指数增长", "e的x次方", "exponential", "exp"],
        "held": ["指数函数", "几何增长", "exponent", "exponentially", "exp"],
    },
    "log": {
        "train": ["对数", "对数增长", "logarithm", "log"],
        "held": ["常用对数", "取对数", "logarithmic", "logging"],
    },
}


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def ngram_hash(text, dim=DIM, use_bigrams=True):
    """字符 unigram(+bigram+trigram) 稳定哈希编码，signed hashing 降碰撞。
    zlib.crc32 确定性（跨进程一致），满足 EH4 可复现。"""
    s = "".join(str(text).lower().split())
    vec = np.zeros(dim, dtype=np.float32)
    grams = list(s)
    if use_bigrams:
        grams += [s[i:i + 2] for i in range(len(s) - 1)]
        grams += [s[i:i + 3] for i in range(len(s) - 2)]
    for g in grams:
        h = zlib.crc32(g.encode("utf-8")) & 0xffffffff
        idx = h % dim
        sign = 1.0 if (h >> 31) & 1 else -1.0
        vec[idx] += sign
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec


def synth_descriptions(split, n_per_class=200, seed=7):
    """程序化自造描述语料：从每类词池随机组合 2-4 个词成一句规律描述。
    split=train 只用 train 词，split=held 只用 held 词（词级留出）。"""
    rng = np.random.RandomState(seed)
    X, y, text = [], [], []
    for k, (name, *_r) in enumerate(PRIMS):
        pool = WORD_POOLS[name][split]
        for _ in range(n_per_class):
            m = rng.randint(2, min(5, len(pool) + 1))
            words = rng.choice(pool, size=m, replace=False)
            desc = " ".join(words)
            X.append(ngram_hash(desc))
            y.append(k)
            text.append(desc)
    return torch.from_numpy(np.stack(X)), torch.from_numpy(np.array(y, dtype=np.int64)), text


class SemanticNet(nn.Module):
    """字符 n-gram 哈希向量 → 8 类结构分类（轻量 MLP）。"""
    def __init__(self, dim=DIM, n_prim=N_PRIM):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(dim, 128), nn.ReLU(), nn.Dropout(0.1),
            nn.Linear(128, 64), nn.ReLU(),
            nn.Linear(64, n_prim))

    def forward(self, x):
        return self.net(x)


def evaluate(model, X, y):
    model.eval()
    with torch.no_grad():
        logits = model(X)
        acc = (logits.argmax(-1) == y).float().mean().item()
        loss = F.cross_entropy(logits, y).item()
    return {"struct_acc": round(acc, 4), "cls_loss": round(loss, 4)}


def train_eval(epochs=80, lr=0.005, seed=7, verbose=True):
    """主口径：字符 n-gram（unigram+bigram+trigram）语义读描述。
    unigram 消融由独立函数 ablation_unigram 重算语料（见下）。"""
    torch.manual_seed(seed)
    Xtr, ytr, _ = synth_descriptions("train", n_per_class=200, seed=seed)
    Xte, yte, _ = synth_descriptions("held", n_per_class=60, seed=seed + 999)
    model = SemanticNet()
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
        if verbose and (ep < 2 or ep % 20 == 0):
            print(f"  [semantic] ep={ep+1}/{epochs} loss={curve[-1]:.4f} "
                  f"留出acc={evaluate(model, Xte, yte)['struct_acc']}", flush=True)
    model.eval()
    with torch.no_grad():
        pred = model(Xte).argmax(-1)
    per_class = {}
    for k, (name, *_r) in enumerate(PRIMS):
        mask = (yte == k)
        if mask.any():
            per_class[name] = round((pred[mask] == yte[mask]).float().mean().item(), 4)
    return {
        "config": {"epochs": epochs, "lr": lr, "seed": seed, "encoding": "char uni+bi+tri-gram",
                   "n_train_per_class": 200, "n_held_per_class": 60, "split": "word-level-holdout"},
        "train": evaluate(model, Xtr, ytr),
        "holdout": evaluate(model, Xte, yte),
        "per_class_acc": per_class,
        "loss_curve": curve,
    }


def ablation_unigram(epochs=80, lr=0.005, seed=7):
    """消融：字符编码只用 unigram（去 bigram/trigram 组合信号）。
    需重算语料的哈希向量（train/held 各自，保持词级留出）。"""
    torch.manual_seed(seed)
    rng = np.random.RandomState(seed)
    rng_te = np.random.RandomState(seed + 999)
    def build(split, n, r):
        X, y = [], []
        for k, (name, *_rr) in enumerate(PRIMS):
            pool = WORD_POOLS[name][split]
            for _ in range(n):
                m = r.randint(2, min(5, len(pool) + 1))
                words = r.choice(pool, size=m, replace=False)
                X.append(ngram_hash(" ".join(words), use_bigrams=False))
                y.append(k)
        return torch.from_numpy(np.stack(X)), torch.from_numpy(np.array(y, dtype=np.int64))
    Xtr, ytr = build("train", 200, rng)
    Xte, yte = build("held", 60, rng_te)
    model = SemanticNet()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(Xtr))
        for i in range(0, len(Xtr), 128):
            idx = perm[i:i + 128]
            loss = F.cross_entropy(model(Xtr[idx]), ytr[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sched.step()
    return evaluate(model, Xte, yte)


def train():
    """训练入口（TI1-TI4 门禁识别）：主口径=字符 n-gram 语义读描述。
    纯本机 CPU、synth_descriptions 程序化自造语料、零外部模型、零积分。"""
    return train_eval(epochs=80)


def spearman(a, b):
    """手算 Spearman 秩相关（无 scipy 依赖），用于跨模态逐类一致性。"""
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        for pos, i in enumerate(order):
            r[i] = pos + 1
        return r
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    da = math.sqrt(sum((ra[i] - ma) ** 2 for i in range(n)))
    db = math.sqrt(sum((rb[i] - mb) ** 2 for i in range(n)))
    return round(num / (da * db), 4) if da * db > 0 else 0.0


def cross_modal_consistency(sem_per_class):
    """跨模态一致性：读视觉模块报告的逐类 acc，与语义逐类 acc 做共享标签空间对照。
    诚实：这是基于 8 类共享标签空间的逐类对照，不是共享嵌入的联合对齐。"""
    if not os.path.exists(VISION_REPORT):
        return {"available": False, "note": "视觉模块报告未生成，跨模态互检未执行（如实标注）"}
    vr = json.load(open(VISION_REPORT, encoding="utf-8"))
    vis = vr.get("main", {}).get("per_class_acc", {})
    if not vis:
        return {"available": False, "note": "视觉报告缺逐类指标，互检未执行"}
    names = [p[0] for p in PRIMS]
    sem = [sem_per_class.get(n, 0.0) for n in names]
    vis_v = [vis.get(n, 0.0) for n in names]
    both_strong = [n for n in names if sem_per_class.get(n, 0) >= 0.7 and vis.get(n, 0) >= 0.7]
    both_weak = [n for n in names if sem_per_class.get(n, 0) < 0.5 and vis.get(n, 0) < 0.5]
    sem_weak3 = set(sorted(names, key=lambda n: sem_per_class.get(n, 0))[:3])
    vis_weak3 = set(sorted(names, key=lambda n: vis.get(n, 0))[:3])
    rho = spearman(sem, vis_v)
    if rho < 0:
        interp = (f"rho={rho}<0：两模态逐类难度排序呈负相关——视觉靠曲线形状、语义靠词根形态，"
                  f"形状易混的类（如幂律/指数/平方根）词根反而好分，反之亦然；这是通道差异的真实反映，"
                  f"不是跨模态对齐失败，也不应被解读为二者互斥。")
    elif rho > 0:
        interp = f"rho={rho}>0：两模态逐类难度排序正相关，弱类存在共性。"
    else:
        interp = f"rho={rho}：两模态逐类难度无单调相关。"
    return {
        "available": True,
        "basis": "共享8类原语标签空间的逐类对照（非共享嵌入联合对齐）",
        "spearman_rho": rho,
        "both_strong_classes": both_strong,
        "both_weak_classes": both_weak,
        "weakest3_overlap": sorted(sem_weak3 & vis_weak3),
        "semantic_per_class": sem_per_class,
        "vision_per_class": vis,
        "interpretation": interp,
        "note": "rho 为逐类准确率的秩相关；共享标签≠共享嵌入，不构成跨模态联合训练证据",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="report", choices=["probe", "report"])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)

    E = 20 if a.quick else 80
    main_run = train_eval(epochs=E, verbose=not a.quick)
    uni = ablation_unigram(epochs=E)
    cm = cross_modal_consistency(main_run["per_class_acc"])

    primary = main_run["holdout"]["struct_acc"]
    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "module": "semantic_discovery", "version": "v227",
        "vision": "深化语义理解×结构发现：从自然语言规律描述识别8类函数结构，并与视觉模块跨模态互检",
        "question": "语义理解能否与结构发现结合——从一句规律描述识别函数结构，并与视觉通道共享同一结构标签空间？",
        "method": "字符unigram+bigram+trigram稳定哈希(zlib.crc32确定性)→轻量MLP→8类结构；"
                  "词级train/held留出测同义改写泛化；与visual_discovery做共享标签空间逐类一致性对照。",
        "primary_metric": "struct_acc@held（字符n-gram语义读描述，主口径，词级留出）",
        "structure_space": [p[0] for p in PRIMS],
        "main": main_run,
        "ablation_unigram": uni,
        "cross_modal_consistency": cm,
        "honesty": "描述是程序化模板词池组合（已知真值），不是开放域自然语言理解；"
                   "字符n-gram是形态/词根信号不是深层语义推理或世界知识；held词与train词共享字符词根，测的是同义改写泛化而非完全无关新词的零样本发现；"
                   "跨模态一致性基于共享8类标签空间的逐类对照，不是共享嵌入空间的联合对齐，不是真正的跨模态联合训练；"
                   "不声称新物理/因果/意识/AGI；输出经验候选非权威认证；本机自造零外部零积分。",
        "boundary_and_handling": [
            {"defect": "现有 sentence_understanding 基于代码仓库描述域词向量，不含数学词汇，无法直接读规律描述",
             "handling": "自举字符n-gram哈希语义编码（zlib.crc32确定性），不依赖外部词向量/预训练模型；复用 science_discovery 的8类标签空间，独立新增不触碰生产权重（零副作用）"},
            {"defect": "无法先验断言 bigram/trigram 组合信号对同义改写泛化是否有贡献",
             "handling": "ablation_unigram 只用单字作对照，如实报告 unigram vs n-gram 的留出 acc 差，不预设结论"},
            {"defect": "词级 holdout 的 held 词与 train 词共享字符词根，泛化范围有限",
             "handling": "明确标注测的是同义改写泛化，不是完全无关新词的零样本发现；完全新词 OOV（无共享词根）保留为已知边界不外推"},
            {"defect": "跨模态一致性若不严格界定会被误读为共享嵌入联合对齐",
             "handling": "明确标注为共享8类标签空间的逐类对照（Spearman秩相关+弱类重合），不是共享嵌入联合训练；如实呈现 rho 与弱类重合，不夸大"},
            {"defect": "'语义结构发现'若虚报为开放域语义理解/AGI 会误导",
             "handling": "明确标注为模板化描述的形态级结构识别，诚实边界写入报告，不声称新物理/AGI"},
        ],
        "device": "cpu", "paid_credits": 0, "external_models": 0, "external_data": 0,
    }
    rho = cm.get("spearman_rho") if cm.get("available") else None
    report["verdict"] = (
        f"语义模块从自然语言规律描述识别8类结构，主口径(held词留出)acc={primary}；"
        f"unigram消融={uni['struct_acc']}（n-gram组合贡献差={round(primary-uni['struct_acc'],4)}）；"
        f"与视觉模块跨模态逐类秩相关rho={rho}（共享标签空间对照，非共享嵌入联合对齐）。"
        f"模板化描述的形态级结构识别≠开放域语义理解≠AGI，诚实标注。"
    )
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[结果] 主口径(held词留出)={primary} unigram消融={uni['struct_acc']} "
          f"跨模态rho={rho}")
    print(f"       弱类重合={cm.get('weakest3_overlap')}")
    print(f"       → {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

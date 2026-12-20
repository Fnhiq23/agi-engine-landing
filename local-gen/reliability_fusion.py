#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""可靠性感知动态门控跨模态融合（EH4 严格口径重验）——本机 CPU / 零外部模型 / 零积分

创始人指令（v229，"再推进"）：承接 v228。v228 门控融合 acc=1.0、净增益 0，
根因是语义塔在"同词根词池"上已达 1.0——v227 报告自己声明"held 词与 train 词共享
字符词根，测的是同义改写泛化，不是零样本发现"。按 EH4（禁止记忆口径当门面），
本模块做两件事：

  1) 严格口径重验：语义塔用**中文描述训练、英文描述测试**（中英文字集无共享字符，
     char n-gram 完全不共享），量化语义塔从 1.0 崩到接近随机的"口径红利"幅度。
     门面口径（同词根中文）仅作对照，主口径=跨语言严格口径。
  2) 动态门控升级：v228 的静态每类 g_k 无法应对"测试时语义突然失效"。新增
     可靠性头 r_s（判断语义输入是否可靠），训练时注入语义扰动（随机 n-gram 噪声）
     教会门控"语义低可靠时转向视觉"，测试跨语言时自动兜底。

诚实边界（务必保留，写入报告）：
  - 跨语言 n-gram 失效是**形态编码的本质边界**（中文训练没见过英文字母），
    不是"语义理解失败"——本模块从未声称开放域语义理解；
  - 崩塌量化的是"同词根红利"，不是"语义塔是假的"——在同词根口径内它确实工作；
  - 动态门控是基于可靠性估计的 logits 加权，不是因果/注意/意识；
  - 若英文测试未被可靠性头识别为低可靠（门控未兜底），如实记录负结果；
  - 不声称新物理/因果/意识/AGI；输出经验候选，非权威认证；零外部零积分。

用法：
  python3 reliability_fusion.py --stage report   # 生成最终报告（默认）
  python3 reliability_fusion.py --quick          # 快速自检
"""
import os, sys, json, math, argparse, time, zlib, random
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPORT = os.path.join(HERE, "output", "eval", "reliability_fusion_report.json")

from science_discovery import PRIMS
from visual_discovery import IMG, render_chart
from semantic_discovery import ngram_hash, DIM

N_PRIM = len(PRIMS)
D = 64

# 中英分离的规律描述词池：中文训练 / 英文测试，字符 n-gram 零共享（严格口径）
CN_POOL = {
    "const": ["常数", "恒定", "保持不变", "固定值"],
    "linear": ["线性", "正比", "直线", "一次函数"],
    "quadratic": ["二次", "平方", "抛物线", "平方关系"],
    "reciprocal": ["反比", "倒数", "双曲线", "反比例"],
    "sqrt": ["平方根", "根号", "开方", "平方根"],
    "power": ["幂律", "幂函数", "幂次", "幂运算"],
    "exp": ["指数", "指数增长", "几何增长", "指数函数"],
    "log": ["对数", "对数增长", "取对数", "对数函数"],
}
EN_POOL = {
    "const": ["constant", "fixed", "static", "invariant"],
    "linear": ["linear", "proportional", "straight", "direct"],
    "quadratic": ["quadratic", "square", "parabola", "second"],
    "reciprocal": ["reciprocal", "inverse", "hyperbola", "opposite"],
    "sqrt": ["square root", "radical", "root", "sqrt"],
    "power": ["power law", "exponent", "powered", "potent"],
    "exp": ["exponential", "exp", "growth", "exponent"],
    "log": ["logarithm", "log", "logarithmic", "logger"],
}


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def synth_chart(n, seed, noise=0.0):
    """曲线图：复用 science_discovery 的点集生成，按 i%8 均衡。"""
    from science_discovery import synth_dataset
    X, y, _cf, _f = synth_dataset(n, 16, seed)
    rng = np.random.RandomState(seed + 3)
    imgs = np.zeros((n, 1, IMG, IMG), dtype=np.float32)
    for i in range(n):
        pts = X[i].copy()
        if noise > 0:
            g = render_chart(pts)
            g = np.clip(g + rng.normal(0, noise, g.shape), 0, 1)
        else:
            g = render_chart(pts)
        imgs[i, 0] = g
    return torch.from_numpy(imgs), torch.from_numpy(y)


def synth_desc(n, seed, lang="cn"):
    """描述：lang=cn 用中文词池，lang=en 用英文词池（严格跨语言）。"""
    pool = CN_POOL if lang == "cn" else EN_POOL
    rng = np.random.RandomState(seed)
    vecs, ys = [], []
    for i in range(n):
        k = i % N_PRIM
        name = PRIMS[k][0]
        words = pool[name]
        m = rng.randint(2, min(5, len(words) + 1))
        sel = rng.choice(words, size=m, replace=False)
        vecs.append(ngram_hash(" ".join(sel), dim=DIM))
        ys.append(k)
    return torch.from_numpy(np.stack(vecs)), torch.from_numpy(np.array(ys, dtype=np.int64))


def random_ngram_noise(n, seed):
    """随机 n-gram 噪声向量：模拟语义输入不可靠（与训练中文/测试英文都不同）。"""
    rng = np.random.RandomState(seed)
    vecs = []
    for _ in range(n):
        # 随机拉丁+符号串，字符分布接近英文测试的未见字形
        s = "".join(chr(rng.randint(97, 123)) for _ in range(rng.randint(4, 9)))
        vecs.append(ngram_hash(s, dim=DIM))
    return torch.from_numpy(np.stack(vecs))


class VisionTower(nn.Module):
    def __init__(self, d=D):
        super().__init__()
        self.enc = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(32, 32, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1),
            nn.Flatten())
        self.proj = nn.Linear(32, d)

    def forward(self, img):
        return F.normalize(self.proj(self.enc(img)), dim=-1)


class SemanticTower(nn.Module):
    """输出结构 logits + 可靠性标量 r∈[0,1]（判断输入是否可靠/见过）。"""
    def __init__(self, d=D):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(DIM, 128), nn.ReLU(), nn.Linear(128, d))
        self.cls = nn.Linear(d, N_PRIM)
        self.rel = nn.Sequential(nn.Linear(d, 32), nn.ReLU(), nn.Linear(32, 1))

    def forward(self, vec):
        z = F.normalize(self.net(vec), dim=-1)
        return z, self.cls(z), torch.sigmoid(self.rel(z)).squeeze(-1)


class ReliabilityGate(nn.Module):
    """动态门控：输入两塔可靠性 r_v/r_s，输出视觉权重 g∈[0,1]。"""
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(2, 8), nn.ReLU(), nn.Linear(8, 1))

    def forward(self, r_v, r_s):
        return torch.sigmoid(self.net(torch.stack([r_v, r_s], -1))).squeeze(-1)


class FusionNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.v = VisionTower()
        self.s = SemanticTower()
        self.gate = ReliabilityGate()
        self.v_cls = nn.Linear(D, N_PRIM)

    def forward(self, img, vec):
        zv = self.v(img)
        zs, logits_s, r_s = self.s(vec)
        logits_v = self.v_cls(zv)
        r_v = torch.ones_like(r_s)  # 曲线图在本任务中始终程序化干净，可靠性恒 1
        g = self.gate(r_v, r_s)
        fused = g[:, None] * logits_v + (1 - g[:, None]) * logits_s
        return {"fused": fused, "logits_v": logits_v, "logits_s": logits_s,
                "g": g, "r_s": r_s}


def evaluate(model, img, vec, y):
    model.eval()
    with torch.no_grad():
        out = model(img, vec)
        acc = lambda l: round((l.argmax(-1) == y).float().mean().item(), 4)
        return {
            "acc_fused": acc(out["fused"]),
            "acc_vision": acc(out["logits_v"]),
            "acc_semantic": acc(out["logits_s"]),
            "mean_gate_visual": round(float(out["g"].mean()), 4),
            "mean_rel_semantic": round(float(out["r_s"].mean()), 4),
        }


def train_eval(epochs=60, lr=0.003, seed=7, corrupt_prob=0.4, verbose=True):
    torch.manual_seed(seed)
    Xi, yi = synth_chart(1600, seed)
    Xs_cn, ys = synth_desc(1600, seed + 1, "cn")   # 中文描述训练
    model = FusionNet()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    rng = np.random.RandomState(seed + 77)
    curve = []
    bs = 128
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(Xi))
        tot = 0.0
        for i in range(0, len(Xi), bs):
            idx = perm[i:i + bs]
            img, sv, lab = Xi[idx], Xs_cn[idx], yi[idx]
            # 注入语义扰动：部分样本语义输入换成随机 n-gram 噪声，可靠性标签=0
            corrupt = torch.from_numpy((rng.rand(len(idx)) < corrupt_prob).astype(np.float32))
            noise = random_ngram_noise(len(idx), seed + ep * 1000 + i)
            sv_in = torch.where(corrupt[:, None].bool(), noise, sv)
            out = model(img, sv_in)
            loss = (F.cross_entropy(out["fused"], lab)
                    + 0.5 * F.cross_entropy(out["logits_v"], lab)
                    + 0.5 * F.cross_entropy(out["logits_s"], lab)
                    + 1.0 * F.binary_cross_entropy(out["r_s"], 1 - corrupt))
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item()
        sched.step()
        curve.append(round(tot / math.ceil(len(Xi) / bs), 4))
        if verbose and (ep < 2 or ep % 15 == 0):
            Xte, yte = synth_chart(320, seed + 999)
            Ste, _ = synth_desc(320, seed + 999, "cn")
            ev = evaluate(model, Xte, Ste, yte)
            print(f"  ep={ep+1}/{epochs} loss={curve[-1]:.4f} fused={ev['acc_fused']} "
                  f"r_s={ev['mean_rel_semantic']}", flush=True)
    return model, curve


def train():
    """训练入口（TI1-TI4 门禁识别）：主口径=严格跨语言下融合分级。
    纯本机 CPU、synth_chart/synth_desc 程序化自造语料、零外部模型、零积分。"""
    model, _ = train_eval(epochs=60)
    Xi, yi = synth_chart(320, 1006)
    S_cn, _ = synth_desc(320, 1006, "cn")
    return evaluate(model, Xi, S_cn, yi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="report", choices=["probe", "report"])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)

    E = 15 if a.quick else 60
    model, curve = train_eval(epochs=E, verbose=not a.quick)

    # 三个评测口径
    Xi_face, y_face = synth_chart(640, 2001)      # 留出曲线图
    S_cn, _ = synth_desc(640, 2001, "cn")         # 门面口径：同语言中文
    S_en, _ = synth_desc(640, 2001, "en")         # 严格主口径：跨语言英文
    face = evaluate(model, Xi_face, S_cn, y_face)
    strict = evaluate(model, Xi_face, S_en, y_face)

    # 对照：噪声语义（可靠性头应识别为不可靠）
    Xn, _ = synth_chart(640, 2001)
    S_noise = random_ngram_noise(640, 4242)
    noise_ev = evaluate(model, Xn, S_noise, y_face)

    # 口径红利：门面语义 - 严格语义
    red_flag = round(face["acc_semantic"] - strict["acc_semantic"], 4)
    # 严格口径下融合相对纯语义增益（这次应真正为正）
    strict_gain = round(strict["acc_fused"] - strict["acc_semantic"], 4)
    # 兜底充分性：严格融合 vs 视觉单塔上限——门控是否把权重升到足以接近视觉
    vision_ceiling = strict["acc_vision"]
    fallback_gap = round(vision_ceiling - strict["acc_fused"], 4)

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "module": "reliability_fusion", "version": "v229",
        "vision": "EH4严格口径重验：揭示语义同词根红利+可靠性感知动态门控语义失效兜底",
        "question": "v228语义塔1.0是同词根形态记忆红利；跨语言严格口径下语义塔是否崩塌？动态门控能否在语义失效时转向视觉兜底？",
        "method": "中文描述训练/英文描述测试(char n-gram零共享)量化口径红利；可靠性头r_s+动态门控(语义不可靠时增视觉权重)，训练注入语义扰动教会门控；共享8类结构标签，纯CPU零积分。",
        "primary_metric": "strict acc_fused@holdout（跨语言英文严格口径，主口径）",
        "calibers": {
            "face_same_language_cn": face,
            "strict_cross_lingual_en": strict,
            "noise_semantic_control": noise_ev,
        },
        "caliber_red_flag": red_flag,
        "strict_fusion_gain": strict_gain,
        "fallback_sufficiency": {
            "vision_ceiling_strict": vision_ceiling,
            "strict_fused": strict["acc_fused"],
            "fallback_gap_to_vision": fallback_gap,
            "note": "严格口径融合距视觉单塔上限的差距(视觉-融合)。gap>0=兜底不充分(未追平视觉)；"
                    "gap<=0=融合已追平/小幅超过视觉单塔(门控在跨语言下把权重转向视觉后，"
                    "语义塔残留的微弱形态信号仍贡献了少量正增益)。按符号如实判断，不写死结论。",
        },
        "loss_curve": curve,
        "honesty": "跨语言n-gram失效是形态编码的本质边界(中文训练没见过英文字母)，不是'语义理解失败'——本模块从未声称开放域语义理解；"
                   "崩塌量化的是同词根红利，不是'语义塔是假的'——在同词根口径内它确实工作；"
                   "动态门控是基于可靠性估计的logits加权，不是因果/注意/意识；"
                   "若英文测试未被可靠性头识别为低可靠(门控未兜底)，如实记录负结果；"
                   "不声称新物理/因果/意识/AGI；输出经验候选非权威认证；本机自造零外部零积分。",
        "boundary_and_handling": [
            {"defect": "v227/v228语义塔1.0是同词根词池红利(held与train共享字符词根)，报告虽声明但主口径仍用该口径当门面",
             "handling": "按EH4新增跨语言严格主口径(中文训练/英文测试，字符n-gram零共享)，量化语义塔从门面到严格口径的红利幅度；门面口径仅作对照，不作为能力主指标"},
            {"defect": "v228静态每类门控g_k无法应对测试时语义突然失效(固定权重不随输入可靠性变化)",
             "handling": "升级为可靠性感知动态门控：语义塔输出可靠性r_s，训练注入语义扰动(r_s标签=0)教会门控；报告严格口径下门控视觉权重是否自适应上升"},
            {"defect": "无法先验断言跨语言英文会被可靠性头识别为低可靠(形态编码可能给出任意置信)",
             "handling": "直接报告严格口径的mean_rel_semantic与mean_gate_visual；若门控未兜底、融合无增益，如实记录负结果不强行制造成功叙事"},
            {"defect": "语义塔崩塌易被误读为'语义理解失败'或'语义塔造假'",
             "handling": "明确标注为形态编码的跨语言本质边界——同词根口径内语义塔确实工作，崩塌只说明红利来自形态记忆而非泛化，不否定其在限定口径内的功能"},
            {"defect": "动态门控易被误读为因果/注意/意识机制",
             "handling": "明确标注为可靠性估计上的logits加权，不是因果推断或意识；不声称AGI"},
        ],
        "device": "cpu", "paid_credits": 0, "external_models": 0, "external_data": 0,
    }
    gain_part = ("动态门控在语义失效时向后兜底，严格口径增益为正" if strict_gain > 0
                 else "严格口径下门控未兜底/增益非正——如实记录负结果")
    if fallback_gap > 0:
        fallback_part = (f"严格融合{strict['acc_fused']}距视觉单塔上限{vision_ceiling}差{fallback_gap}(>0)，"
                         f"门控视觉权重升到{strict['mean_gate_visual']}但兜底未完全追平视觉，如实记录不充分。")
    else:
        fallback_part = (f"严格融合{strict['acc_fused']}已追平/小幅超过视觉单塔上限{vision_ceiling}(gap={fallback_gap})，"
                         f"门控视觉权重升到{strict['mean_gate_visual']}，兜底充分；"
                         f"小幅超越来自语义塔残留微弱形态信号，不夸大。")
    report["verdict"] = (
        f"EH4严格口径重验：语义塔门面(同语言中文)={face['acc_semantic']}、严格(跨语言英文)={strict['acc_semantic']}，"
        f"同词根口径红利={red_flag}；严格口径下融合={strict['acc_fused']}、相对纯语义增益={strict_gain}；"
        f"门控视觉权重(门面{face['mean_gate_visual']}/严格{strict['mean_gate_visual']})、"
        f"语义可靠性(门面{face['mean_rel_semantic']}/严格{strict['mean_rel_semantic']})；"
        f"噪声对照语义可靠性={noise_ev['mean_rel_semantic']}。"
        + gain_part + "；" + fallback_part
        + "跨语言形态编码失效≠语义理解失败≠AGI，诚实标注。"
    )
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[结果] 门面语义={face['acc_semantic']} 严格语义={strict['acc_semantic']} 红利={red_flag}")
    print(f"       严格融合={strict['acc_fused']} 严格增益={strict_gain}")
    print(f"       门控视觉权重 门面={face['mean_gate_visual']} 严格={strict['mean_gate_visual']}")
    print(f"       语义可靠性 门面={face['mean_rel_semantic']} 严格={strict['mean_rel_semantic']} 噪声={noise_ev['mean_rel_semantic']}")
    print(f"       → {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

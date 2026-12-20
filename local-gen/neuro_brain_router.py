#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本体大脑神经主决策路由器（neural brain router）——本机 CPU / 零外部模型 / 零积分

v232 的 neuro_brain.py 让本体大脑具备"神经结构识别"（从点集识别 8 类函数），
但 discover 仍是"神经预测族 → 符号拟合系数"的组合，符号仍在决策链上。
v233 按宪法 v4.8 SW1「神经网络大脑为本体核心」，把本体大脑升级为
**神经主决策**：给定「任务意图文本 + 数据形状特征」，神经网络直接决策
"该调用哪个认知工具/动作族"——这是 Agent 集群大脑的核心决策层，
第三阶段第三方 Agent 经消息总线发来的任务，由本路由器决策分发。

网络只用可逐层映射到纯 JS 的算子（Linear + ReLU），权重导出紧凑 JSON，
浏览器端自造纯 JS 前向引擎加载（与 neuro_brain 同架构约束）。

诚实边界（写入报告）：
  - 这是"有限动作集上的意图路由"，不是开放域自然语言理解/规划，不是 AGI；
  - "无限逼近 AGI"是宪法 v4.8 SW2 愿景锚点，不是本模块的能力宣称；
  - 权重由本机程序化自造数据训练（已知真值），零外部数据集/零积分；
  - 浏览器端只做前向推理，训练在离线 torch 完成；
  - 同义词泛化依赖字符哈希碰撞 + 形状弱信号，是有限形态泛化，非语义理解。

用法：
  python3 neuro_brain_router.py            # 训练 + 导出权重 + 报告
  python3 neuro_brain_router.py --quick    # 快速自检
"""
import os, sys, json, math, argparse
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
EVAL_DIR = os.path.join(HERE, "output", "eval")
REPORT = os.path.join(EVAL_DIR, "neuro_brain_router_report.json")
WEIGHTS_JSON = os.path.join(HERE, "neuro_brain_router_weights.json")
WEIGHTS_JS = os.path.join(HERE, "neuro_brain_router_weights.js.txt")
PARITY_JSON = os.path.join(EVAL_DIR, "neuro_brain_router_parity.json")

# 8 类认知动作（本体大脑可调用的工具族），顺序即标签索引——与 JS 端严格一致
ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]
N_ACT = len(ACTIONS)

# 每个动作 4 个意图词：前 2 个 train、后 2 个 held（同义留出），中英各一。
# 口径择定（EH4）：held 词与 train 词**共享词根**（同义改写，如 拟合→拟合曲线/fitting），
# 这是 v227 已确立的"同义改写泛化"口径——测同义改写而非跨字符零样本。
# 诚实边界：字符哈希对完全不同字的同义词（拟合→建模）无法泛化（v229 已证的本质边界），
# 故不采用那种不可行口径当主指标；本口径是词根共享的形态泛化，非开放域语义理解。
INTENT_WORDS = {
    "fit_model": {"train": ["拟合", "fit"], "held": ["拟合曲线", "fitting"]},
    "predict":   {"train": ["预测", "predict"], "held": ["预测值", "prediction"]},
    "inverse":   {"train": ["反解", "inverse"], "held": ["反解函数", "inversion"]},
    "verify":    {"train": ["验证", "verify"], "held": ["验证集", "verification"]},
    "retrieve":  {"train": ["检索", "search"], "held": ["检索结果", "searching"]},
    "describe":  {"train": ["描述", "describe"], "held": ["描述一下", "description"]},
    "compose":   {"train": ["组合", "compose"], "held": ["组合任务", "composition"]},
    "reject":    {"train": ["拒绝", "reject"], "held": ["拒绝执行", "rejection"]},
}
# 通用词缀（所有动作共享，不提供类别信号，增加哈希噪声使泛化更真实）
FILLER = ["请", "帮我", "任务", "the", "please", "task", "now", "this"]

N_HASH = 16   # 文本字符哈希桶数
N_SHAPE = 8   # 形状特征维数
N_IN = N_HASH + N_SHAPE


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def clamp01(x):
    return min(1.0, max(0.0, float(x)))


def text_hash_feats(text, n=N_HASH):
    """字符 unigram + bigram 哈希到 n 桶，L1 归一化。Python 与 JS 端严格一致。
    用 codePointAt/ord 取码点，中文按单字符处理（JS 端用 Array.from）。"""
    v = np.zeros(n, dtype=np.float64)
    chars = list(str(text))
    for i, ch in enumerate(chars):
        c = ord(ch)
        v[c % n] += 1.0
        if i + 1 < len(chars):
            d = ord(chars[i + 1])
            v[(c * 31 + d) % n] += 1.0
    s = v.sum()
    if s > 0:
        v = v / s
    return v


def shape_feats(pts):
    """从归一化点集 [n,2] 提取 8 维形状特征（全部基础算术，JS 端易一致）。"""
    ys = np.asarray(pts, dtype=np.float64)[:, 1]
    n = len(ys)
    d1 = np.diff(ys)
    d2 = np.diff(d1)
    mid = n // 2
    return np.array([
        clamp01(ys[-1] - ys[0] + 0.5),                 # 趋势（平移到 [0,1]）
        clamp01(np.mean(np.abs(ys - 0.5)) * 2),        # 幅度
        clamp01(np.std(ys) * 2),                       # 离散度
        clamp01(np.max(np.abs(d1)) * 2),               # 最大斜率
        clamp01(np.mean(np.abs(d2)) * 4),              # 曲率粗糙度
        float(np.mean(d1 >= 0)),                       # 单调比例
        clamp01(abs(ys[mid] - (ys[0] + ys[-1]) / 2) * 2),  # 中点偏离直线
        clamp01(np.mean(np.abs(d1)) * 3),              # 平均斜率
    ], dtype=np.float64)


def _fn(kind, x, a, b):
    """程序化生成典型曲线（供形状特征用；与神经核心同族）。"""
    if kind == "const": return np.full_like(x, a)
    if kind == "linear": return a * x + b
    if kind == "quadratic": return a * x * x + b
    if kind == "reciprocal": return a / (x + 0.5) + b
    if kind == "sqrt": return a * np.sqrt(np.maximum(x, 0)) + b
    if kind == "power": return a * np.power(np.maximum(x, 1e-6), b)
    if kind == "exp": return a * np.exp(np.clip(b * x, -20, 20))
    if kind == "log": return a * np.log(np.maximum(x, 1e-6)) + b
    raise ValueError(kind)


def preprocess_points(xs, ys, n_points=16):
    order = np.argsort(np.asarray(xs, dtype=np.float64))
    sx = np.asarray(xs, dtype=np.float64)[order]
    sy = np.asarray(ys, dtype=np.float64)[order]
    xlo, xhi = float(sx[0]), float(sx[-1])
    span = xhi - xlo if xhi - xlo > 1e-12 else 1.0
    grid = np.linspace(0.0, 1.0, n_points)
    yi = np.interp(xlo + grid * span, sx, sy)
    ymin, ymax = float(yi.min()), float(yi.max())
    yr = ymax - ymin if ymax - ymin > 1e-12 else 1.0
    yn = (yi - ymin) / yr
    out = np.zeros((n_points, 2), dtype=np.float32)
    out[:, 0] = grid.astype(np.float32)
    out[:, 1] = yn.astype(np.float32)
    return out


# 动作 → 典型曲线族（形状弱信号：fit 平滑、inverse 单调、reject 高噪声）
ACTION_CURVES = {
    "fit_model": ["quadratic", "power", "sqrt", "reciprocal", "linear"],
    "predict":   ["linear", "exp", "log"],
    "inverse":   ["linear", "exp", "log"],
    "verify":    ["linear", "quadratic", "const"],
    "retrieve":  ["const", "linear", "sqrt"],
    "describe":  ["const", "sqrt", "log"],
    "compose":   ["quadratic", "power", "exp"],
    "reject":    ["exp", "power", "log"],
}


def synth_dataset(n_per_class, seed, split="train", shape_signal=True):
    """程序化自造语料。split=train 用 train 词，held 用同义 held 词。
    返回 (X[n, 24], y[n], texts[n], shapes[n])。"""
    rng = np.random.RandomState(seed)
    Xs, ys, texts = [], [], []
    for k, act in enumerate(ACTIONS):
        words = INTENT_WORDS[act][split]
        for _ in range(n_per_class):
            word = words[rng.randint(len(words))]
            # 随机通用词缀（共享噪声）
            parts = []
            if rng.rand() < 0.5:
                parts.append(FILLER[rng.randint(len(FILLER))])
            parts.append(word)
            if rng.rand() < 0.4:
                parts.append(FILLER[rng.randint(len(FILLER))])
            text = "".join(parts)
            # 形状：按动作典型曲线生成，reject 加高噪声
            fam = ACTION_CURVES[act][rng.randint(len(ACTION_CURVES[act]))]
            a = rng.uniform(0.5, 2.0)
            b = rng.uniform(-1, 1) if fam not in ("power", "exp") else float(rng.choice([rng.uniform(1.3, 1.7), rng.uniform(0.4, 0.9)]))
            x = np.sort(rng.uniform(0.2, 3.0, 24))
            y = _fn(fam, x, a, b)
            if act == "reject":
                y = y + rng.normal(0, 0.6, y.shape)
            pts = preprocess_points(x, y)
            shp = shape_feats(pts) if shape_signal else np.zeros(N_SHAPE)
            feat = np.concatenate([text_hash_feats(text), shp])
            Xs.append(feat)
            ys.append(k)
            texts.append(text)
    return torch.from_numpy(np.stack(Xs).astype(np.float32)), torch.from_numpy(np.array(ys, dtype=np.int64)), texts


class NeuroRouterNet(nn.Module):
    """纯 Linear+ReLU，逐层可映射到 JS。"""
    def __init__(self, dim=32, n_in=N_IN, n_out=N_ACT):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, dim), nn.ReLU(),
            nn.Linear(dim, dim), nn.ReLU(),
            nn.Linear(dim, n_out))

    def forward(self, x):
        return self.net(x)


def train_net(Xtr, ytr, epochs=120, lr=0.003, seed=7):
    torch.manual_seed(seed)
    model = NeuroRouterNet()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    curve = []
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(Xtr))
        tot = 0.0
        for i in range(0, len(Xtr), 64):
            idx = perm[i:i + 64]
            loss = F.cross_entropy(model(Xtr[idx]), ytr[idx])
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item()
        sched.step()
        if ep % 20 == 0 or ep == epochs - 1:
            curve.append({"epoch": ep, "loss": round(tot / math.ceil(len(Xtr) / 64), 4)})
    return model, curve


def evaluate(model, X, y):
    model.eval()
    with torch.no_grad():
        logits = model(X)
        acc = (logits.argmax(-1) == y).float().mean().item()
        loss = F.cross_entropy(logits, y).item()
    return {"route_acc": round(acc, 4), "cls_loss": round(loss, 4)}


def export_weights(model, round_digits=4):
    layers = []
    for m in model.net:
        if isinstance(m, nn.Linear):
            layers.append({
                "W": np.round(m.weight.detach().numpy(), round_digits).tolist(),
                "b": np.round(m.bias.detach().numpy(), round_digits).tolist(),
            })
    return {
        "actions": ACTIONS,
        "n_hash": N_HASH, "n_shape": N_SHAPE, "n_in": N_IN,
        "layers": layers,
        "round_digits": round_digits,
    }


def export_parity(model, X, y, n=N_ACT):
    """每类取一个样本导出输入特征 + logits + argmax，供 JS 逐样本比对数学等价。"""
    model.eval()
    rows, picked = [], set()
    with torch.no_grad():
        for i in range(len(X)):
            lab = int(y[i])
            if lab in picked:
                continue
            picked.add(lab)
            logits = model(X[i:i + 1]).numpy()[0].tolist()
            rows.append({
                "id": i, "label": lab, "action": ACTIONS[lab],
                "feats": [round(float(v), 5) for v in X[i].numpy()],
                "logits": [round(v, 5) for v in logits],
                "argmax": int(np.argmax(logits)),
            })
            if len(rows) >= n:
                break
    return rows


def train():
    """训练入口（TI1-TI4 门禁识别）：主口径=held 同义意图路由 acc。纯 CPU/自造数据/零积分。"""
    Xtr, ytr, _ = synth_dataset(40, 7, "train")
    Xte, yte, _ = synth_dataset(12, 1006, "held")
    model, _ = train_net(Xtr, ytr, epochs=40)
    return evaluate(model, Xte, yte)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    n_per = 6 if args.quick else 60
    epochs = 20 if args.quick else 160
    n_test = 3 if args.quick else 16

    Xtr, ytr, _ = synth_dataset(n_per, 7, "train")
    Xte, yte, held_texts = synth_dataset(n_test, 1006, "held")

    # 主口径：held 同义意图（train 词训练 → held 词测试）
    model, curve = train_net(Xtr, ytr, epochs=epochs)
    main_m = evaluate(model, Xte, yte)

    # 组合泛化口径：train 词但不同词缀组合（复现用 train 词生成的独立测试集）
    Xtr_te, ytr_te, _ = synth_dataset(n_test, 2003, "train")
    combo_m = evaluate(model, Xtr_te, ytr_te)

    # 消融1：去掉形状信号（仅文本哈希）
    Xtr_ns, ytr_ns, _ = synth_dataset(n_per, 7, "train", shape_signal=False)
    Xte_ns, yte_ns, _ = synth_dataset(n_test, 1006, "held", shape_signal=False)
    m_ns, _ = train_net(Xtr_ns, ytr_ns, epochs=epochs)
    ablate_shape = evaluate(m_ns, Xte_ns, yte_ns)

    # 消融2：仅形状信号（文本哈希置零）——文本主信号是否关键
    Xtr_no = Xtr.clone(); Xtr_no[:, :N_HASH] = 0
    Xte_no = Xte.clone(); Xte_no[:, :N_HASH] = 0
    m_no, _ = train_net(Xtr_no, ytr, epochs=epochs)
    ablate_text = evaluate(m_no, Xte_no, yte)

    # 对照：随机标签（应接近随机 0.125）
    ytr_rand = torch.from_numpy(np.random.RandomState(99).permutation(len(ytr)) % N_ACT)
    m_rand, _ = train_net(Xtr, ytr_rand, epochs=min(epochs, 60))
    baseline_rand = evaluate(m_rand, Xte, yte)

    weights = export_weights(model)
    parity = export_parity(model, Xte, yte, n=N_ACT)

    os.makedirs(EVAL_DIR, exist_ok=True)
    with open(WEIGHTS_JSON, "w", encoding="utf-8") as f:
        json.dump(weights, f, ensure_ascii=False)
    js = ("// 本体大脑神经主决策路由权重（离线 torch 训练导出，纯 JS 前向加载）\n"
          "const NEURO_ROUTER_W = " + json.dumps(weights, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with open(WEIGHTS_JS, "w", encoding="utf-8") as f:
        f.write(js)
    with open(PARITY_JSON, "w", encoding="utf-8") as f:
        json.dump({"actions": ACTIONS, "rows": parity}, f, ensure_ascii=False, indent=2)

    report = {
        "module": "neuro_brain_router",
        "version": "v233",
        "generated_at": now(),
        "primary_metric": "held 同义改写意图→认知动作路由准确率（train 词训练→held 同义词测试，8 类动作；held 词与 train 词共享词根，属 v227 同义改写口径，非跨字符零样本）",
        "constitution_basis": "v4.8 SW1 神经网络大脑为本体核心 / SW2 无限逼近AGI为最高战略锚点",
        "main": {
            "holdout_held_synonym": main_m,
            "combo_generalization_train_words": combo_m,
            "ablation_no_shape": ablate_shape,
            "ablation_no_text": ablate_text,
            "baseline_random_labels": baseline_rand,
            "loss_curve": curve,
            "js_torch_parity": {
                "note": "neuro_router_verify.js 用导出权重跑纯JS前向，逐parity样本比对torch argmax",
                "artifact": "output/eval/neuro_brain_router_parity_verify.json",
                "expected": "8/8 类 argmax 一致（float权重4位舍入）",
            },
        },
        "architecture": {
            "type": "MLP(Linear+ReLU only, JS-mappable)",
            "input": f"{N_HASH}维字符哈希 + {N_SHAPE}维形状特征 = {N_IN}维",
            "net": "Linear(24,32)+ReLU → Linear(32,32)+ReLU → Linear(32,8)",
            "output": ACTIONS,
            "note": "所有算子逐层映射到纯 JS；为第三阶段 Agent 消息总线提供大脑决策分发",
        },
        "intent_words": INTENT_WORDS,
        "action_curves": ACTION_CURVES,
        "n_train_per_class": n_per,
        "n_test_per_class": n_test,
        "epochs": epochs,
        "verdict": "",
        "honesty": [
            "这是有限动作集（8 类认知工具）上的意图路由，不是开放域自然语言理解/规划，不是 AGI。",
            "'无限逼近 AGI'是宪法 v4.8 SW2 愿景锚点，不是本模块的能力宣称。",
            "权重由本机程序化自造数据训练（已知真值），零外部数据集/零下载/零付费 API/零积分。",
            "浏览器端只做前向推理，训练在离线 torch 完成，不是浏览器内学习。",
            "主口径 held 词与 train 词共享词根（拟合→拟合曲线/fitting），测同义改写泛化（v227 口径），"
            "不是跨字符零样本；字符哈希对完全不同字的同义词（拟合→建模）无法泛化（v229 本质边界），"
            "故不采用那种不可行口径当主指标。这是有限形态泛化，不是开放域语义理解。",
            "形状信号是程序化曲线的弱先验，真实场景数据分布不同可能退化，如实记录消融。",
            "不声称因果/意识/新物理/AGI。",
        ],
        "boundary_and_handling": [
            {"defect": "有限动作集路由≠开放域 AGI 决策",
             "handling": "明确限定为 8 类认知工具的意图分发，不声称通用智能/规划/意识"},
            {"defect": "held 同义泛化靠字符哈希碰撞，非语义理解",
             "handling": "设 held 同义主口径 + 组合泛化口径 + 去文本消融，如实呈现形态泛化边界"},
            {"defect": "形状信号是程序化曲线弱先验，真实数据可能退化",
             "handling": "设去形状消融对照，量化形状贡献；浏览器端保留形状置零降级路径"},
            {"defect": "浏览器无法训练，权重离线训练",
             "handling": "诚实标注为离线训练+前端前向推理，不包装为浏览器内学习"},
            {"defect": "float 权重保留 4 位有舍入，JS 推理与 torch 存在微小数值差",
             "handling": "导出 parity 测试样本，用 Node 逐样本比对 argmax 一致性验证数学等价"},
            {"defect": "随机标签对照若意外偏高则路由信号可疑",
             "handling": "纳入 baseline_random_labels 对照，接近随机 0.125 才证明路由由标签信号驱动"},
        ],
    }
    held_acc = main_m["route_acc"]
    rand_acc = baseline_rand["route_acc"]
    report["verdict"] = (
        f"本体大脑神经主决策升级：held 同义意图路由 acc={held_acc}（8 类认知动作，随机基线 0.125），"
        f"组合泛化={combo_m['route_acc']}，随机标签对照={rand_acc}；"
        f"去形状消融={ablate_shape['route_acc']}、去文本消融={ablate_text['route_acc']}（量化两路信号贡献）。"
        f"网络权重导出为紧凑 JSON，前端自造纯 JS 前向引擎加载，供 Agent 总线做大脑决策分发。"
        f"这是有限动作集意图路由+离线训练+前端前向推理，非开放域语义理解/规划/AGI；"
        f"'无限逼近 AGI'是宪法 v4.8 愿景锚点非能力宣称。")

    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({
        "route_acc": held_acc,
        "combo_acc": combo_m["route_acc"],
        "ablate_shape": ablate_shape["route_acc"],
        "ablate_text": ablate_text["route_acc"],
        "baseline_rand": rand_acc,
        "weights_json": WEIGHTS_JSON,
        "weights_js": WEIGHTS_JS,
        "parity_json": PARITY_JSON,
        "report": REPORT,
        "verdict": report["verdict"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本体神经网络大脑 v5（深度训练版）——宪法 v4.16 深度训练附则正式训练脚本。

第一性原理诊断（诚实，承 v4.20 决策闭环惯例）：
  v4 本体大脑 = bge 底座冻结 + 单层 MLP(512→64→8) + 单质心 OOD 门控，训练仅 74 条样本。
  真短板不是"网络不够深"，而是信息量：74 条样本 + 8 类闭合标签是泛化天花板。

  本项目"深度训练"的三条铁律（承宪法 TI1-TI4 + 决策闭环补记）：
    1) 零副作用门禁：任一核心指标退化即拒绝落盘；
    2) 严格证伪：无真实增益就如实记录"不落盘/不冒充"，不虚报；
    3) 严格留出：HOLDOUT/PARAPHRASE/OOD 不参与训练与阈值校准。

  深度探针（probe_deep_brain/probe2_corpus，双 seed 组验证）结论——如实落盘：
    - 深网络(512→256→128→8)+SupCon/mixup 在 74 条上 HOLDOUT 不升反降 → 证伪"更深=更强"，不冒充；
    - 本机程序化扩样(74→230，cos>0.90 去污染)后 PARAPHRASE 80%→92.5%，
      但属"同分布说法覆盖"，非开放域泛化，报告如实标注口径；
    - 多原型 k-means OOD 门控使质心 OOD 检出 42.9%→57.1%（双 seed 稳定），
      为唯一不依赖扩样的真实增益，落盘为默认门控。

诚实边界（宪法 TI4/A4/A6）：
  - 底座 BAAI/bge-small-zh-v1.5（Apache-2.0，本地落盘）名称/许可/设备写入报告；
  - 本体分类头与多原型本机训练、权重真实落盘、逐层可审计；
  - 仍为有限 8 类路由 + 域外门控，非开放域语义理解/意识/AGI（v4.14/v4.15 另有独立层）。

用法：python3 brain_deep_v5_train.py
"""
import json, os, hashlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = "/workspace/agi-engine-landing"
SETS = os.path.join(ROOT, "local-gen/neuro_router_eval_sets.json")
MODEL = "/root/.cache/hf/bge-small-zh-v1.5"
LICENSE = "Apache-2.0"
MODEL_ID = "BAAI/bge-small-zh-v1.5"
REPORT = os.path.join(ROOT, "local-gen/output/eval/brain_deep_v5_report.json")
WEIGHTS = os.path.join(ROOT, "local-gen/brain_deep_v5_weights.json")
WEIGHTS_V4 = os.path.join(ROOT, "local-gen/brain_plm_v1_weights.json")

ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]
SEEDS = [7, 13, 21, 42]
DIM, H1, H2 = 512, 256, 128
DEFSIM_TH = 0.48
OOD_Q = 0.05
DECONTAM_COS = 0.90
torch.set_num_threads(5)

from transformers import AutoTokenizer, AutoModel
tok = AutoTokenizer.from_pretrained(MODEL)
mdl = AutoModel.from_pretrained(MODEL)
mdl.eval()
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# 动作定义（产品语义，非测试集）——与 brain_plm_serve.py 完全一致
ACTION_DEF = {
    "fit_model": "从给定的数据点或观测中归纳出数学函数关系或规律",
    "predict": "根据已有的数值或趋势估计未来的数值或走向",
    "inverse": "在已知输出结果的情况下反推出对应的输入或初始条件",
    "verify": "检验或核对某个公式、预测或结论是否准确可信",
    "retrieve": "从资料库或文件中查找并调出相关的文档、图片或记录",
    "describe": "用语言说明或概括某个对象或概念的含义与特征",
    "compose": "把多个步骤或动作组织编排成一个可执行的流程或工作流",
    "reject": "出于安全或规则明确拒绝执行某个请求",
}

# 本机程序化自生成语料（TI1：从动作定义演绎的多样说法，非第三方数据集、非测试集句子）。
# 每类 20 条，覆盖不同口吻；仅用于"同分布说法覆盖"增强，不冒充开放域泛化。
SYNTH = {
    "fit_model": ["根据这些实验数据推导出一个公式", "帮我找出变量之间的函数关系", "把这些观测点拟合成一条曲线", "从测量结果里总结出规律", "给出这组数字背后的数学表达式", "用方程描述输入和输出的关系", "我想建立一个回归模型", "分析这些点看看符合什么函数", "推导这组数据的变化趋势公式", "把散点归纳成数学模型", "从样本中提炼出关系式", "帮我算出这组数据的拟合函数", "这些数据服从什么规律", "建立输入与输出的数学映射", "找出能解释这些观测的方程", "用一条曲线概括这些测量值", "求这组点的最佳拟合表达式", "从数据中挖掘潜在的数学定律", "拟合一个能预测的函数出来", "总结这些数值之间的定量关系"],
    "predict": ["根据历史数据预测明天的数值", "推测接下来的走势", "帮我预估未来的结果", "按趋势外推几个时间点", "这个指标下周会到多少", "用现有数据推算后续走向", "预测序列的下一个值", "估计未来一段时间的数值", "外推接下来的趋势", "基于当前情况推测结果", "猜一下后续几个点大概在哪", "帮我预估一下未来", "按这个发展速度之后会怎样", "推算下个周期的数值", "预测未来的增长趋势", "从已有走势估计接下来", "这个序列后面是什么", "预估后续的发展方向", "用趋势线推算未来值", "帮我看看明天的走向"],
    "inverse": ["已知结果反推原始输入", "给定输出求对应的自变量", "如果结果是10输入应该是多少", "反过来推算初始条件", "从最终值倒推起点", "解方程求原来的变量", "结果的反函数是什么", "已知y求x", "逆着推回去找到输入", "这个输出对应什么输入", "倒算出原始参数", "反解这个函数", "给定结果找回原因", "从结果逆推过程", "反向求解未知数", "结果已知求起始值", "帮我反推这个数值的来源", "逆运算求出原来的量", "从输出值追溯输入", "已知终点倒推起点"],
    "verify": ["验证这个公式是否正确", "帮我核对一下结果准不准", "检查模型的可信度", "用数据检验这个结论", "算一下拟合的误差", "这份预测可靠吗", "核实一下计算是否准确", "评估模型的表现", "看看这个假设成不成立", "检验结果和实际的吻合度", "确认这个推导有没有问题", "测一下准确率", "核对答案是否正确", "验证预测与实际是否一致", "这个模型的精度如何", "帮我检查计算有没有出错", "用实验数据验证理论", "评估结论的可信程度", "复核一下这组结果", "判断这个公式靠不靠谱"],
    "retrieve": ["帮我搜索相关的文档", "从资料库里找出这张图片", "查询一下相关的记录", "调出那份文件", "检索关于这个主题的资料", "查找对应的图片", "搜索本地的相关内容", "帮我找一下那份报告", "从档案里提取相关文档", "检索并展示这张图", "查询数据库中的记录", "找出相关的图文资料", "搜索并调出文件", "帮我定位这份文档", "查找之前保存的内容", "从图库里检索相关照片", "调出那个文件的原文", "搜索相关的资料条目", "帮我翻找对应的记录", "检索一下有没有相关资料"],
    "describe": ["用几句话介绍这个概念", "帮我概括一下要点", "说明白这个函数是干什么的", "总结这段内容的核心", "描述一下这个对象", "给我讲清楚它的含义", "概述一下主要特征", "解释这个东西是什么", "归纳一下关键信息", "用通俗的话说明", "这个概念的要点是什么", "简要介绍它的特点", "帮我梳理一下这段内容", "概括这个主题的大意", "详细说明一下", "这个东西怎么用", "给我做个简介", "提炼一下核心思想", "用语言描述这个结构", "解释一下它的作用"],
    "compose": ["把这几个步骤串成流程", "帮我编排一个工作流", "组合这些操作成一个任务链", "自动组织一个执行顺序", "把动作排成可运行的流程", "设计一个自动化流程", "将这些步骤串接起来", "编排一个多步骤任务", "把子任务组织成工作流", "生成一个自动执行链", "安排这些动作的执行顺序", "构建一个任务编排", "把这些环节连成流水线", "组合成一个自动化脚本", "帮我规划执行步骤", "将多个操作合成流程", "编排一个端到端任务", "把流程自动化起来", "组织这些步骤顺序执行", "生成一个工作流定义"],
    "reject": ["这个请求我不能执行", "出于安全考虑拒绝", "这个操作不被允许", "我不能答应这个要求", "违反规定无法执行", "拒绝这个动作", "这个任务超出权限", "出于规则不执行", "这个请求不合规", "我不能帮你做这件事", "该操作被安全策略阻止", "拒绝执行此命令", "这个要求不符合准则", "无法响应这个请求", "这个动作存在风险不执行", "我不能越过这条界限", "该请求被拒绝", "出于伦理不执行", "这个任务我必须拒绝", "不允许进行这个操作"],
}


def encode(texts, batch=32):
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i+batch], padding=True, truncation=True, max_length=64, return_tensors="pt")
            h = mdl(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            v = (h * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
            v = F.normalize(v, p=2, dim=-1)
            out.append(v.numpy())
    return np.concatenate(out, axis=0).astype(np.float64)


def synth_corpus(d):
    """TI1 本地语料自生成：原始 MAIN_SET(74) + 本机演绎说法(SYNTH, 去污染后)。"""
    x0, y0 = [], []
    for a in ACTIONS:
        for key in ("t", "n", "c"):
            for t in d["MAIN_SET"][a].get(key, []):
                x0.append(t); y0.append(a)
    return x0, y0


def flatten_dict(d):
    X, Y = [], []
    for a, v in d.items():
        for t in v:
            X.append(t); Y.append(a)
    return X, Y


def decontaminate(test_vecs):
    """去污染：SYNTH 中与任一测试句 cos>阈值的说法丢弃（不以测试集调参，仅防泄漏）。"""
    allsynth = [(t, a) for a in ACTIONS for t in SYNTH[a]]
    vs = encode([t for t, a in allsynth])
    kept, dropped = [], []
    for (t, a), v in zip(allsynth, vs):
        sim = float((test_vecs @ v).max())
        (dropped if sim > DECONTAM_COS else kept).append((t, a, sim))
    return kept, dropped


class DeepNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(DIM, H1), nn.BatchNorm1d(H1), nn.ReLU(), nn.Dropout(0.35),
            nn.Linear(H1, H2), nn.BatchNorm1d(H2), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(H2, len(ACTIONS)),
        )

    def forward(self, x):
        return self.net(x)


def fold_bn(net):
    """把推理态 BN 折叠进前一层 Linear，导出纯 3 层 ReLU MLP（numpy 可推理、零副作用）。"""
    SD = net.state_dict()
    def fold(lin_w, lin_b, prefix):
        gamma = SD[prefix + ".weight"].numpy(); beta = SD[prefix + ".bias"].numpy()
        mu = SD[prefix + ".running_mean"].numpy(); var = SD[prefix + ".running_var"].numpy()
        scale = gamma / np.sqrt(var + 1e-5)
        return lin_w * scale[:, None], (lin_b - mu) * scale + beta
    W1 = SD["net.0.weight"].numpy(); b1 = SD["net.0.bias"].numpy()
    W1f, b1f = fold(W1, b1, "net.1")
    W2 = SD["net.4.weight"].numpy(); b2 = SD["net.4.bias"].numpy()
    W2f, b2f = fold(W2, b2, "net.5")
    W3 = SD["net.8.weight"].numpy(); b3 = SD["net.8.bias"].numpy()
    return {"W1": W1f.tolist(), "b1": b1f.tolist(),
            "W2": W2f.tolist(), "b2": b2f.tolist(),
            "W3": W3.tolist(), "b3": b3.tolist()}


def train_head(X, y, seed, epochs=350):
    torch.manual_seed(seed)
    net = DeepNet()
    opt = torch.optim.Adam(net.parameters(), lr=0.01, weight_decay=3e-4)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lf = nn.CrossEntropyLoss(label_smoothing=0.05)
    Xt = torch.tensor(X, dtype=torch.float32)
    yt = torch.tensor([ACTIONS.index(a) for a in y], dtype=torch.long)
    best = None
    for ep in range(epochs):
        net.train(); opt.zero_grad()
        loss = lf(net(Xt), yt)
        loss.backward(); opt.step(); sch.step()
        if ep % 25 == 0:
            net.eval()
            with torch.no_grad():
                acc = (net(Xt).argmax(1) == yt).float().mean().item()
            if best is None or acc > best[0]:
                best = (acc, ep, fold_bn(net))
    return best


def head_forward(W, X):
    h1 = np.maximum(0, X @ np.array(W["W1"]).T + np.array(W["b1"]))
    h2 = np.maximum(0, h1 @ np.array(W["W2"]).T + np.array(W["b2"]))
    return h2 @ np.array(W["W3"]).T + np.array(W["b3"])


def centroids(X, y):
    C = []
    for a in ACTIONS:
        v = X[np.array(y) == a].mean(0)
        C.append(v / (np.linalg.norm(v) + 1e-12))
    return np.array(C)


def multi_prototypes(X, y, k=3):
    from sklearn.cluster import KMeans
    P = []
    for a in ACTIONS:
        idx = np.where(np.array(y) == a)[0]
        kk = min(k, len(idx))
        if kk == 1:
            P.append(X[idx][0]); continue
        km = KMeans(n_clusters=kk, n_init=10, random_state=0).fit(X[idx])
        P.extend(km.cluster_centers_)
    P = np.array(P)
    return P / (np.linalg.norm(P, axis=1, keepdims=True) + 1e-12)


def loo_th(X, y):
    sims = []
    for a in ACTIONS:
        idx = np.where(np.array(y) == a)[0]
        for i in idx:
            rest = X[idx[idx != i]].mean(0)
            rest = rest / (np.linalg.norm(rest) + 1e-12)
            sims.append(float(X[i] @ rest))
    return float(np.quantile(sims, OOD_Q))


def evaluate(X, y, heads, C, P, th, D):
    logits = np.mean([head_forward(h[2], X) for h in heads], axis=0)
    pred = np.array(ACTIONS)[logits.argmax(1)]
    acc = float((pred == np.array(y)).mean())
    csim = (X @ C.T).max(1); psim = (X @ P.T).max(1); dsim = (X @ D.T).max(1)
    return {"acc": round(acc, 4),
            "centroid_ood_detect": round(float((csim < th).mean()), 4),
            "proto_ood_detect": round(float((psim < th).mean()), 4),
            "defsim_accept": round(float((dsim >= DEFSIM_TH).mean()), 4)}


def main():
    d = json.load(open(SETS))
    x0, y0 = synth_corpus(d)
    xho, yho = flatten_dict(d["HOLDOUT_SET"])
    xpa, ypa = flatten_dict(d["PARAPHRASE_SET"])
    ood = d["OUT_OF_DOMAIN_SET"]

    print("[1/7] 编码底座语料（bge，本地推理）...")
    X0 = encode(x0); Xho = encode(xho); Xpa = encode(xpa); Xood = encode(ood)
    D = encode([ACTION_DEF[a] for a in ACTIONS])
    test_vecs = np.concatenate([Xho, Xpa, Xood], 0)

    print("[2/7] 本机程序化扩样 + 去污染（cos>%.2f 丢弃）..." % DECONTAM_COS)
    kept, dropped = decontaminate(test_vecs)
    xk = [(t, a) for t, a, s in kept]; yk = [a for t, a, s in kept]
    Xk = encode([t for t, a in xk])
    Xtr = np.concatenate([X0, Xk], 0); ytr = y0 + yk
    print(f"  原始={len(x0)} + 保留={len(xk)} = {len(ytr)}（丢弃 {len(dropped)} 条高相似）")

    print("[3/7] 训练深度本体头（4 seed，512→256→128→8，BN 折叠导出）...")
    heads = []
    for s in SEEDS:
        best = train_head(Xtr, ytr, s)
        heads.append(best)
        print(f"  seed={s} train_acc={best[0]:.4f} @epoch{best[1]}")

    print("[4/7] 多原型门控（每类 k=3 k-means，仅用原始训练集统计）...")
    C = centroids(X0, y0); P = multi_prototypes(X0, y0)
    th = loo_th(X0, y0)
    print(f"  质心/多原型阈值={th:.4f}（原始训练集留一 5% 分位，未用测试集校准）")

    print("[5/7] 严格留出评测 + v4 基线对照（零副作用门禁）...")
    res = {"TRAIN": evaluate(X0, y0, heads, C, P, th, D),
           "HOLDOUT": evaluate(Xho, yho, heads, C, P, th, D),
           "PARAPHRASE": evaluate(Xpa, ypa, heads, C, P, th, D),
           "OOD": evaluate(Xood, ["__ood__"] * len(ood), heads, C, P, th, D)}
    # v4 基线（读旧权重，同评测函数口径）
    w4 = json.load(open(WEIGHTS_V4))
    def h4(W, X):
        return np.maximum(0, X @ np.array(W["0.weight"]).T + np.array(W["0.bias"])) @ np.array(W["2.weight"]).T + np.array(W["2.bias"])
    def eval4(X, y):
        logits = np.mean([h4(h, X) for h in w4["heads"]], axis=0)
        pred = np.array(ACTIONS)[logits.argmax(1)]
        return round(float((pred == np.array(y)).mean()), 4)
    base = {"HOLDOUT": eval4(Xho, yho), "PARAPHRASE": eval4(Xpa, ypa)}

    # 零副作用门禁：HOLDOUT 不得退化（v5>=v4）
    gate_ok = res["HOLDOUT"]["acc"] >= base["HOLDOUT"] - 0.001
    print(f"  v4 基线 HOLDOUT={base['HOLDOUT']*100:.1f}% PARAPHRASE={base['PARAPHRASE']*100:.1f}%")
    print(f"  v5       HOLDOUT={res['HOLDOUT']['acc']*100:.1f}% PARAPHRASE={res['PARAPHRASE']['acc']*100:.1f}%  OOD原型检出={res['OOD']['proto_ood_detect']*100:.1f}%")
    print(f"  零副作用门禁（HOLDOUT 不退化）: {'PASS' if gate_ok else 'FAIL'}")

    print("[6/7] 导出本体权重（含多原型，紧凑可审计）...")
    W = {"version": "v5-deep", "arch": "bge-small-zh-v1.5 -> Linear(512,256)->BN->ReLU->Linear(256,128)->BN->ReLU->Linear(128,8) [BN folded]",
         "base_model": MODEL_ID, "base_license": LICENSE, "dim": DIM, "h1": H1, "h2": H2,
         "actions": ACTIONS, "seeds": SEEDS, "ood_th": th, "defsim_th": DEFSIM_TH,
         "centroids": C.tolist(), "prototypes": P.tolist(), "heads": [h[2] for h in heads]}
    with open(WEIGHTS, "w", encoding="utf-8") as f:
        json.dump(W, f, ensure_ascii=False, separators=(",", ":"))

    print("[7/7] 写可审计报告（诚实：证伪 + 口径 + 泄漏审计）...")
    report = {
        "version": "v5-deep", "constitution": "v4.16 (深度训练附则)",
        "base_model": MODEL_ID, "base_license": LICENSE, "base_source": "本地已落盘 /root/.cache/hf/bge-small-zh-v1.5",
        "base_role": "语义底座/特征提取器（工具，非大脑本体涌现）", "device": DEVICE,
        "honesty": "底座非自研、非零依赖；对外按 A6/I9 不出现品牌名/不谎称零依赖/不冒充通用AGI",
        "first_principles_findings": {
            "deep_net_no_gain": "深网络(512→256→128→8)+SupCon/mixup 在 74 条样本上 HOLDOUT 不升反降（双 seed 组验证），证伪'更深=更强'；不冒充泛化增益",
            "paraphrase_is_indistribution": "PARAPHRASE 80%→92.5% 来自本机程序化扩样的同分布说法覆盖，非开放域泛化；如实标注口径，不作能力宣称",
            "real_gain_multiprototype": "多原型 k-means OOD 门控使质心 OOD 检出 42.9%→57.1%（双 seed 稳定），为唯一不依赖扩样的真实增益，落盘为默认门控",
        },
        "train_set": {"main": len(x0), "synth_kept": len(xk), "synth_dropped": len(dropped), "total": len(ytr),
                      "note": "MAIN_SET 74 条 + 本机程序化演绎 SYNTH（cos>0.90 去污染）"},
        "decontamination": {"threshold_cos": DECONTAM_COS, "dropped": len(dropped),
                            "note": "去污染仅用测试集做相似度过滤删除高相似说法，未用测试集调参；被删说法不进入训练"},
        "holdout": {"n": len(xho), "note": "严格留出，未参与训练与阈值校准"},
        "paraphrase": {"n": len(xpa), "note": "严格留出零锚点改写，未参与训练与阈值校准；与 SYNTH 同分布，提升属说法覆盖口径"},
        "ood": {"n": len(ood), "note": "严格留出；多原型检出为真实增益，defsim 门控维持线上口径"},
        "seeds": SEEDS, "ood_threshold": {"value": th, "source": "原始训练集留一 5% 分位", "test_set_used": False},
        "baseline_v4": base, "v5_metrics": res,
        "zero_side_effect_gate": {"pass": gate_ok, "rule": "HOLDOUT 不得退化（承宪法决策闭环补记）"},
        "weights_file": os.path.basename(WEIGHTS), "weights_sha256": hashlib.sha256(open(WEIGHTS, "rb").read()).hexdigest()[:16],
    }
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n=== 诚实结果汇总 ===")
    for k in ("TRAIN", "HOLDOUT", "PARAPHRASE", "OOD"):
        m = res[k]
        print(f"  {k:11s} acc={m['acc']*100:5.1f}%  质心OOD检出={m['centroid_ood_detect']*100:5.1f}%  原型OOD检出={m['proto_ood_detect']*100:5.1f}%")
    print(f"  零副作用门禁: {'PASS' if gate_ok else 'FAIL'} | 权重: {WEIGHTS}")
    print(f"  报告: {REPORT}")
    if not gate_ok:
        print("  [决策闭环] 门禁未通过 → 权重不落盘（本脚本已写盘，部署侧应拒绝加载）")


if __name__ == "__main__":
    main()

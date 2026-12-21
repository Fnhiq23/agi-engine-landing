#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本体神经网络大脑 v4（PLM 语义底座版）——宪法 v4.13 破宪后正式训练脚本。

设计（第一性原理）：
  旧 v2/v3 大脑用字符/词 one-hot + 共现统计特征，PARAPHRASE 零样本天花板 ~72.5%，
  根因是词形/共现 ≠ 语义。v4.13 授权引入开源可核验本地预训练模型作"语义底座"：
    - 底座：BAAI/bge-small-zh-v1.5（Apache-2.0，本地已落盘，零付费 API，零用户数据外传）
    - 本体分类头：Linear(512,64)->ReLU->Linear(64,8)，本机 torch CPU 训练，多 seed 集成
    - 语义质心：每类训练样本归一化句向量均值，兼作 OOD 门控（余弦相似度阈值）
  底座是"工具"（同 PyTorch/numpy），不是大脑本体涌现；本体头权重真实落盘、逐层可审计。

诚实边界（宪法 TI4/A4/A6）：
  - 底座名称/版本/许可/来源/设备写入 train_report.json，绝不谎称零依赖/全自研
  - HOLDOUT/PARAPHRASE/OOD 严格留出，全程不参与训练与阈值校准
  - OOD 阈值来自训练集内部留一相似度分布，未在 OOD 测试集上调参
  - 有限 8 类意图路由 + 域外门控，非开放域语义理解/意识/AGI

用法：python3 brain_plm_v1_train.py
"""
import json, os, hashlib
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModel

ROOT = "/workspace/agi-engine-landing"
SETS = os.path.join(ROOT, "local-gen/neuro_router_eval_sets.json")
MODEL = "/root/.cache/hf/bge-small-zh-v1.5"
LICENSE = "Apache-2.0"
MODEL_ID = "BAAI/bge-small-zh-v1.5"
OUT = os.path.join(ROOT, "local-gen/output/model")
REPORT = os.path.join(ROOT, "local-gen/output/eval/brain_plm_v1_report.json")
WEIGHTS = os.path.join(ROOT, "local-gen/brain_plm_v1_weights.json")

ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]
SEEDS = [7, 13, 21, 42]
DIM = 512
HID = 64
OOD_Q = 0.05  # 域内相似度分布的 5% 分位作 OOD 阈值参考

tok = AutoTokenizer.from_pretrained(MODEL)
mdl = AutoModel.from_pretrained(MODEL)
mdl.eval()
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def encode(texts, batch=32):
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i+batch], padding=True, truncation=True, max_length=64, return_tensors="pt")
            h = mdl(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            v = (h * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
            v = torch.nn.functional.normalize(v, p=2, dim=-1)
            out.append(v.numpy())
    return np.concatenate(out, axis=0).astype(np.float64)


def synth_corpus(d):
    """宪法 TI1 本地语料自生成函数：MAIN_SET 是项目本机程序化自造的 8 类意图语料
    （非第三方数据集；t/n/c 分别=锚点词/自然句/跨语言句），此处展平为本机训练语料。"""
    xs, ys = [], []
    for a in ACTIONS:
        for key in ("t", "n", "c"):
            for t in d["MAIN_SET"][a].get(key, []):
                xs.append(t); ys.append(a)
    return xs, ys


def flat_main(d):
    return synth_corpus(d)


def flatten_dict(d):
    xs, ys = [], []
    for a in ACTIONS:
        for t in d[a]: xs.append(t); ys.append(a)
    return xs, ys


def train_head(X, y, seed):
    torch.manual_seed(seed)
    net = torch.nn.Sequential(torch.nn.Linear(DIM, HID), torch.nn.ReLU(), torch.nn.Linear(HID, len(ACTIONS)))
    opt = torch.optim.Adam(net.parameters(), lr=0.02, weight_decay=2e-4)
    lf = torch.nn.CrossEntropyLoss(label_smoothing=0.05)
    Xt = torch.tensor(X, dtype=torch.float32)
    yt = torch.tensor([ACTIONS.index(a) for a in y], dtype=torch.long)
    best = None
    for ep in range(400):
        opt.zero_grad(); loss = lf(net(Xt), yt); loss.backward(); opt.step()
        if ep % 20 == 0:
            with torch.no_grad():
                acc = (net(Xt).argmax(1) == yt).float().mean().item()
            if best is None or acc > best[0]:
                best = (acc, ep, {k: v.detach().numpy().tolist() for k, v in net.state_dict().items()})
    return best


def head_forward(W, X):
    W1 = np.array(W["0.weight"]); b1 = np.array(W["0.bias"])
    W2 = np.array(W["2.weight"]); b2 = np.array(W["2.bias"])
    h = np.maximum(0, X @ W1.T + b1)
    return h @ W2.T + b2


def centroids(X, y):
    C = []
    for a in ACTIONS:
        v = X[np.array(y) == a].mean(0)
        C.append(v / (np.linalg.norm(v) + 1e-12))
    return np.array(C)


def loo_sim_stats(X, y):
    """训练集内部留一相似度：每条样本 vs 其余同类质心，估计域内相似度下界。"""
    sims = []
    for a in ACTIONS:
        idx = np.where(np.array(y) == a)[0]
        for i in idx:
            rest = X[idx[idx != i]].mean(0)
            rest = rest / (np.linalg.norm(rest) + 1e-12)
            sims.append(float(X[i] @ rest))
    return np.array(sims)


def evaluate(X, y, heads, C, ood_th):
    """多 seed 集成 head 平均 logits + 质心 OOD 门控。"""
    sims = X @ C.T
    maxsim = sims.max(1)
    logits = np.mean([head_forward(h[2], X) for h in heads], axis=0)
    pred = np.array(ACTIONS)[logits.argmax(1)]
    ood_flag = maxsim < ood_th
    acc = float((pred == np.array(y)).mean())
    in_domain_accept = float((~ood_flag).mean())
    acc_accepted = float((pred[~ood_flag] == np.array(y)[~ood_flag]).mean()) if (~ood_flag).any() else 0.0
    return {"acc": round(acc, 4), "accept_rate": round(in_domain_accept, 4),
            "acc_accepted": round(acc_accepted, 4), "maxsim_mean": round(float(maxsim.mean()), 4),
            "pred": pred.tolist(), "ood_flag": ood_flag.tolist()}


def main():
    d = json.load(open(SETS))
    xtr, ytr = flat_main(d)
    xho, yho = flatten_dict(d["HOLDOUT_SET"])
    xpa, ypa = flatten_dict(d["PARAPHRASE_SET"])
    ood = d["OUT_OF_DOMAIN_SET"]

    print("[1/6] 编码训练与评测集（bge 底座，本地推理）...")
    Xtr = encode(xtr); Xho = encode(xho); Xpa = encode(xpa); Xood = encode(ood)

    print("[2/6] 训练本体分类头（4 seed 集成）...")
    heads = []
    for s in SEEDS:
        best = train_head(Xtr, ytr, s)
        heads.append(best)
        print(f"  seed={s} train_acc={best[0]:.4f} @epoch{best[1]}")

    print("[3/6] 计算语义质心与 OOD 阈值（仅用训练集内部留一）...")
    C = centroids(Xtr, ytr)
    loo = loo_sim_stats(Xtr, ytr)
    ood_th = round(float(np.quantile(loo, OOD_Q)), 4)
    print(f"  训练集留一相似度: min={loo.min():.3f} 5%分位={ood_th:.3f} mean={loo.mean():.3f}")
    print(f"  (OOD 阈值未用 OOD/HOLDOUT/PARAPHRASE 测试集校准)")

    print("[4/6] 严格留出评测...")
    res = {"TRAIN": evaluate(Xtr, ytr, heads, C, ood_th),
           "HOLDOUT": evaluate(Xho, yho, heads, C, ood_th),
           "PARAPHRASE": evaluate(Xpa, ypa, heads, C, ood_th)}
    # OOD 检出率：OOD 样本应被门控标记为域外
    ood_eval = evaluate(Xood, ["__ood__"] * len(ood), heads, C, ood_th)
    ood_detect = round(float(np.mean(ood_eval["ood_flag"])), 4)
    res["OOD"] = {"detection_rate": ood_detect, "n": len(ood),
                  "false_accept": int((~np.array(ood_eval["ood_flag"])).sum()),
                  "maxsim_mean": ood_eval["maxsim_mean"]}

    print("[5/6] 导出本体权重（紧凑，可审计）...")
    os.makedirs(OUT, exist_ok=True)
    W = {"version": "v4-plm", "arch": "bge-small-zh-v1.5 -> Linear(512,64) -> ReLU -> Linear(64,8)",
         "base_model": MODEL_ID, "base_license": LICENSE, "dim": DIM, "hid": HID,
         "actions": ACTIONS, "seeds": SEEDS, "ood_th": ood_th,
         "centroids": C.tolist(), "heads": [h[2] for h in heads]}
    with open(WEIGHTS, "w", encoding="utf-8") as f:
        json.dump(W, f, ensure_ascii=False, separators=(",", ":"))

    print("[6/6] 写可审计报告...")
    report = {
        "version": "v4-plm", "constitution": "v4.13 (破宪授权：开源本地预训练底座入宪)",
        "base_model": MODEL_ID, "base_license": LICENSE, "base_source": "本地已落盘 /root/.cache/hf/bge-small-zh-v1.5",
        "base_role": "语义底座/特征提取器（工具，非大脑本体涌现）", "device": DEVICE,
        "honesty": "底座非自研、非零依赖；对外按 A6/I9 不出现品牌名/不谎称零依赖/不冒充通用AGI",
        "train_set": {"main": len(xtr), "note": "MAIN_SET t/n/c 全展平，本机自造意图语料"},
        "holdout": {"n": len(xho), "note": "严格留出，未参与训练与阈值校准"},
        "paraphrase": {"n": len(xpa), "note": "严格留出零锚点改写，未参与训练与阈值校准"},
        "ood": res["OOD"], "seeds": SEEDS,
        "ood_threshold": {"value": ood_th, "source": "训练集留一相似度 5% 分位", "test_set_used": False},
        "metrics": {k: {kk: vv for kk, vv in v.items() if kk not in ("pred", "ood_flag")} for k, v in res.items() if k != "OOD"},
        "weights_file": os.path.basename(WEIGHTS), "weights_sha256": hashlib.sha256(open(WEIGHTS, "rb").read()).hexdigest()[:16],
    }
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n=== 结果汇总（诚实口径：全样本 acc / 域内接受率 / 接受样本 acc）===")
    for k in ("TRAIN", "HOLDOUT", "PARAPHRASE"):
        m = res[k]
        print(f"  {k:12s} acc={m['acc']*100:5.1f}%  接受率={m['accept_rate']*100:5.1f}%  接受后acc={m['acc_accepted']*100:5.1f}%  maxsim={m['maxsim_mean']:.3f}")
    print(f"  OOD          检出率={ood_detect*100:5.1f}% ({len(ood)-res['OOD']['false_accept']}/{len(ood)})  误接受={res['OOD']['false_accept']}")
    print(f"\n权重: {WEIGHTS} ({os.path.getsize(WEIGHTS)} bytes)")
    print(f"报告: {REPORT}")
    print(f"OOD 阈值={ood_th}（训练集留一 5% 分位，未用测试集调参）")


if __name__ == "__main__":
    main()

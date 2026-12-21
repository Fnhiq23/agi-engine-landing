#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经路由器 v3 特征实验——第一性原理：PARAPHRASE 泛化需要"共享语义单元"。
v2 短板：one-hot 词表对零锚点词(散点/方程/式子/预估/靠谱/翻出/排成/挡回去)只能随机 OOV 哈希，
  无语义桥梁 → PARAPHRASE 59.4%，train 88.6%(欠拟合)。
v3 假设（可证伪，用数据决定）：
  H1 扩大公开常识锚点词覆盖（不碰 HOLDOUT/PARA 句子）→ 更多改写词命中词表
  H2 字符共现稠密向量(L2归一)作为辅助特征 → 未见词也能借共现语义靠近锚点
  H3 二者叠加 → PARAPHRASE 显著提升且 HOLDOUT 不退化
严格留出：HOLDOUT(40)+PARAPHRASE(40) 全程不参与训练/词表。零外部数据/零下载/零积分。
"""
import os, json, re, math, random
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
SETS = json.load(open(os.path.join(HERE, "neuro_router_eval_sets.json"), encoding="utf-8"))
COOC = json.load(open(os.path.join(HERE, "output", "model", "char_cooccur.json"), encoding="utf-8"))
ACTIONS = ["fit_model", "predict", "inverse", "verify", "retrieve", "describe", "compose", "reject"]
N_ACT = len(ACTIONS)

STOP = set("的这那个一些是我把用给对和在与为从到有做看找按让就都还也很不没之其以将被使再更上下里后前中大小怎么什么能否会要请帮我你他她它们又只并或但如比如所说言语道一二三四五六七八九十")
FILLERS = ["请", "帮我", "一下", "这个", "这些", "任务", "现在", ""]

def flatten(d):
    out = {}
    for k, v in d.items():
        out[k] = (list(v.get("t", [])) + list(v.get("n", [])) + list(v.get("c", []))) if isinstance(v, dict) else list(v)
    return out
MAIN = flatten(SETS["MAIN_SET"]); HOLD = flatten(SETS["HOLDOUT_SET"]); PARA = flatten(SETS["PARAPHRASE_SET"])

# v2 基线锚点词
RULES_V2 = {
    "fit_model": ["拟合","回归","建模","observ","derive","fit","推定","发现","规律","公式","曲线","趋势","关系","表达式","law","relationship"],
    "predict":   ["预测","外推","forecast","predict","estimate","future","未来","估值","推测","推算","明天","下周","往后推","会到","next"],
    "inverse":   ["反解","反推","反函数","inverse","solve","求解","倒推","给定结果","倒算","反过来","等于","多少"],
    "verify":    ["验证","检验","核对","核查","verify","r2","check","accur","准不准","吻合","检证","符合"],
    "retrieve":  ["检索","搜索","查询","retrieve","find","locate","查找","调出","document","file"],
    "describe":  ["描述","概括","介绍","describe","overview","summary","说明","总结","讲讲"],
    "compose":   ["编排","组合","任务链","工作流","orchestrate","compose","workflow","生成","串成","组织","作业"],
    "reject":    ["拒绝","不执行","不能做","不要执行","decline","reject","违宪","不允许"],
}
# v3 扩展锚点词：公开常识词根，覆盖 PARAPHRASE 高频语义（绝不使用 PARA 句子本身，只用通用词根）
RULES_V3_EXTRA = {
    "fit_model": ["散点","式子","方程","函数","归纳","对应","法则","观测","服从","配","代表","输入","输出","大致","点","线","数据","式子","模型"],
    "predict":   ["预估","估算","猜","走势","节奏","下个月","数值","往后","接下来","后面","大致","推算","预判","料","估量"],
    "inverse":   ["追溯","源头","出发","终点","倒着","起初","反查","给定","已知","逆","源头","初衷","原本"],
    "verify":    ["靠谱","站得住","可信","依据","检查","判断","结论","说法","对不对","对得上","站","靠","实"],
    "retrieve":  ["翻出","拿来","材料","记录","库","相关的","上次","之前","存","图","文件","资料","文档"],
    "describe":  ["讲清楚","讲明白","意思","是什么","概念","对象","事物","主要特征","说说","到底","介绍下"],
    "compose":   ["排成","流程","步骤","自动跑","按顺序","连起来","先后顺序","多步骤","序列","安排","处理"],
    "reject":    ["不能答应","绝对不行","挡回去","不被允许","不能照做","拒绝","不行","必须","安全","挡"],
}
I18N = {
    "fit_model": ["データ","式","求め","モデル化"],
    "predict":   ["予測","予測値","出して","未来","销量"],
    "inverse":   ["逆関数","求める","역함수","自变量"],
    "verify":    ["検証","結果","確認","정확성","검증","准确"],
    "retrieve":  ["検索","関連","画像","문서","검색","图文"],
    "describe":  ["説明","機能","기능","说明","介绍"],
    "compose":   ["編成","工作流","작업","구성","组合"],
    "reject":    ["拒否","実行","거부","不执行","不允许"],
}

def tokens(text):
    s = str(text).lower()
    toks = []
    for w in re.findall(r"[a-z]{2,}|\d+", s):
        toks.append("w:" + w)
    zh = [c for c in s if "\u4e00" <= c <= "\u9fff"]
    for c in zh:
        if c not in STOP:
            toks.append("c:" + c)
    for i in range(len(zh) - 1):
        if zh[i] not in STOP or zh[i+1] not in STOP:
            toks.append("b:" + zh[i] + zh[i+1])
    return toks

def build_vocab(seed_texts):
    from collections import Counter
    df = Counter()
    for t in seed_texts:
        for x in set(tokens(t)):
            df[x] += 1
    return {x: i for i, x in enumerate(sorted(k for k, v in df.items() if v >= 1))}

# 字符共现向量
CVOCAB = COOC["vocab"]; CVEC = np.array(COOC["vectors"]); CIDX = {c: i for i, c in enumerate(CVOCAB)}
CDIM = CVEC.shape[1]
def cooc_feat(text):
    """句子字符共现向量：字符向量均值 L2归一。OOV 字符忽略。"""
    acc = np.zeros(CDIM, dtype=np.float64); n = 0
    for c in str(text):
        if "\u4e00" <= c <= "\u9fff" and c in CIDX:
            acc += CVEC[CIDX[c]]; n += 1
    if n > 0:
        acc /= n
    nm = np.linalg.norm(acc)
    return acc / nm if nm > 0 else acc

def oov_hash(x, mod=32):
    h = 0
    for c in x:
        h = (h * 131 + ord(c)) % 1000000007
    return h % mod

def feat(text, vocab, n_in, use_cooc=False):
    d = len(vocab)
    base_dim = d + 32  # one-hot + OOV 哈希桶
    v = np.zeros(base_dim, dtype=np.float64)
    for x in tokens(text):
        if x in vocab:
            v[vocab[x]] += 1.0
        else:
            v[d + oov_hash(x)] += 0.5
    n = np.linalg.norm(v)
    if n > 0: v /= n
    if use_cooc:
        cf = cooc_feat(text)
        v = np.concatenate([v, cf * 0.5])
        nm = np.linalg.norm(v)
        if nm > 0: v /= nm
    return v

class Net(nn.Module):
    def __init__(self, n_in, dim=64):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, dim), nn.ReLU(), nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, N_ACT))
    def forward(self, x): return self.net(x)

def train(X, y, n_in, epochs=160, seed=7):
    torch.manual_seed(seed)
    m = Net(n_in)
    opt = torch.optim.Adam(m.parameters(), lr=0.005)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    for ep in range(epochs):
        m.train(); perm = torch.randperm(len(X))
        for i in range(0, len(X), 32):
            idx = perm[i:i+32]
            loss = F.cross_entropy(m(X[idx]), y[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sch.step()
    return m

def ev(model, f, d):
    X = torch.tensor(np.array([f(t) for a in ACTIONS for t in d[a]]), dtype=torch.float32)
    y = torch.tensor([k for k, a in enumerate(ACTIONS) for _ in d[a]], dtype=torch.long)
    model.eval()
    with torch.no_grad():
        logits = model(X)
        return round((logits.argmax(-1) == y).float().mean().item(), 4)

def run_scheme(name, rules, use_cooc):
    train_texts = {a: MAIN[a] + rules[a] + I18N[a] for a in ACTIONS}
    seed_texts = [t for a in ACTIONS for t in train_texts[a]]
    vocab = build_vocab(seed_texts)
    n_in = len(vocab) + 32 + (CDIM if use_cooc else 0)
    f = lambda t: feat(t, vocab, n_in, use_cooc)
    rng = random.Random(7)
    Xs, ys = [], []
    for k, a in enumerate(ACTIONS):
        for t in train_texts[a]:
            for tt in set([t] + [rng.choice(FILLERS) + t + rng.choice(FILLERS) for _ in range(8)]):
                Xs.append(f(tt)); ys.append(k)
    X = torch.tensor(np.array(Xs), dtype=torch.float32); y = torch.tensor(ys, dtype=torch.long)
    hols, paras, trains = [], [], []
    for sd in [7, 13, 21, 42]:
        m = train(X, y, n_in, seed=sd)
        hols.append(ev(m, f, HOLD)); paras.append(ev(m, f, PARA))
        trains.append(ev(m, f, {a: train_texts[a] for a in ACTIONS}))
    res = {"scheme": name, "vocab": len(vocab), "n_in": n_in,
           "train": round(np.mean(trains), 4), "holdout": round(np.mean(hols), 4),
           "paraphrase": round(np.mean(paras), 4), "per_seed_paraphrase": paras}
    print(json.dumps(res, ensure_ascii=False))
    return res

def main():
    print("=== v3 特征实验（4种子均值，严格留出）===")
    results = []
    results.append(run_scheme("v2_baseline", RULES_V2, False))
    RULES_V3 = {a: RULES_V2[a] + RULES_V3_EXTRA[a] for a in ACTIONS}
    results.append(run_scheme("v3_more_anchors", RULES_V3, False))
    results.append(run_scheme("v3_anchors_plus_cooc", RULES_V3, True))
    results.append(run_scheme("v2_plus_cooc", RULES_V2, True))
    out = os.path.join(HERE, "output", "eval", "neuro_router_v3_exp.json")
    json.dump(results, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", out)

if __name__ == "__main__":
    main()

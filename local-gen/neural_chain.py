#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大脑 v5 · 全神经网络链 (NeuralBrainChain)。

与 v4 的本质区别：v4 只有 Transformer + 意图/风格两个分类头，主体/质量/数量/时长/
prompt 合成/引擎路由全是正则规则；v5 把「内部所有层与各引擎」都做成真实的
nn.Module，首尾相接成一条端到端可联合训练的神经网络链：

    TokenStream → ContextEncoder → MaskedPool
        ├→ IntentNet        (意图: images/video/files)
        ├→ StyleNet         (风格: cyberpunk/sci-fi/...)
        ├→ SubjectTagger    (逐字符序列标注提取主体，非正则)
        ├→ QualityNet       (质量: none/hd/4k/8k)
        ├→ CountNet         (数量)
        └→ SecondsNet       (时长)
    → SlotFusion (融合各槽位软分布) → PromptComposerNet (prompt 决策)
    → EngineRouter (引擎路由: ImageGen/VideoGen/LocalProgrammatic)

每一层forward都产生张量，层间以张量传递，`--trace` 可逐层查看形状与激活。

诚实边界（不可删改）：
  - 【宪法 v4.2 第六部分 · 大脑训练自主 TI1/TI2/TI3/TI4】本模型训练 100% 自主：语料由本机
    synth_corpus() 程序化自生成（规则蒸馏），零外部数据集下载、零第三方付费模型/闭源 API 调用；
    "不用第三方工具"精确定义为不用付费模型服务/闭源API/外部商用数据集，torch/numpy 等开源
    基础库属运行时基础设施（如实标注，不谎称零依赖）；无 GPU 时以 CPU + 程序化合成自举。
    train_report.json 记录 corpus_source 供审计；机器守卫 internal/gates/training-autonomy-gate.py。
  - 本链是**轻量级、弱监督**网络：标签由本地规则合成语料蒸馏而来，不是海量数据学到的
    通用认知；参数量小，不是"全球最强"，更不是 AGI / 意识。
  - 真像素生成（图像/视频）仍由上层模型工具 ImageGen/VideoGen 执行；本神经链负责
    认知、槽位决策与**引擎路由**，不在本地生成像素（本机无扩散模型/无 GPU/无权重）。
  - GPU 直调适配层 pick_device() 复用 v4：有 CUDA/MPS 即直调，本机无 GPU 降级 CPU，如实报告。
  - 不改动 app.html 的 CortexBrain（确定性可审计资产 + E2E 门禁），本模块独立可替换。

用法：
  python3 neural_chain.py --probe                       # 硬件探测
  python3 neural_chain.py --train --epochs 60            # 端到端训练 + 权重落盘
  python3 neural_chain.py --arch                         # 打印神经链每层结构/参数量
  python3 neural_chain.py "画一只赛博朋克风格的猫" --trace  # 逐层张量追踪
  python3 neural_chain.py "做一个10秒数据流光动画" --predict # 全神经认知表示(JSON)
  python3 neural_chain.py "画一只赛博朋克风格的猫" --job     # 神经引擎路由→生成 job
  python3 neural_chain.py --demo                         # 端到端演示
"""
import argparse
import json
import os
import random
import re
import sys
from datetime import datetime, timedelta, timezone

import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
CHAIN_DIR = os.path.join(OUT, "neural-chain")
MODEL_PATH = os.path.join(CHAIN_DIR, "neural_chain.pt")
VOCAB_PATH = os.path.join(CHAIN_DIR, "chain_vocab.json")
HW_PATH = os.path.join(CHAIN_DIR, "hardware.json")
TRAIN_PATH = os.path.join(CHAIN_DIR, "train_report.json")
JOB_DIR = os.path.join(OUT, "engine-jobs")
TZ = timezone(timedelta(hours=8))
SEED = 20261217

# ---------- 分类空间（全是神经头的输出类别，不再是规则判定）----------
INTENTS = ["images", "video", "files"]
STYLES = ["none", "cyberpunk", "sci-fi", "ink", "oil", "pixel", "minimal",
          "holographic", "fractal", "realistic", "watercolor"]
STYLE_ZH = {
    "赛博朋克": "cyberpunk", "科幻": "sci-fi", "水墨": "ink", "油画": "oil",
    "像素": "pixel", "极简": "minimal", "全息": "holographic", "分形": "fractal",
    "写实": "realistic", "水彩": "watercolor", "霓虹": "cyberpunk",
}
QUALITIES = ["none", "hd", "4k", "8k"]
QUALITY_ZH = {"高清": "hd", "超清": "4k", "4k": "4k", "8k": "8k"}
COUNT_CLASSES = [1, 2, 3, 4, 5, 6]
SECONDS_CLASSES = [5, 10, 15]
ENGINES = ["ImageGen", "VideoGen", "LocalProgrammatic"]
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

PAD, UNK = 0, 1
MAX_LEN = 48
D_MODEL, NHEAD, NLAYERS, FF = 64, 4, 2, 128
LAYER_NAMES = ["TokenStream", "ContextEncoder", "MaskedPool", "IntentNet", "StyleNet",
               "SubjectTagger", "QualityNet", "CountNet", "SecondsNet", "SlotFusion",
               "PromptComposerNet", "EngineRouter"]


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ================= GPU 直调适配层（复用 v4 语义）=================
def pick_device(prefer_gpu=True):
    info = {"cuda": torch.cuda.is_available(), "mps": False,
            "device_count": torch.cuda.device_count(), "torch": torch.__version__,
            "reason": "", "device": "cpu"}
    if prefer_gpu and info["cuda"]:
        info["device"] = "cuda"
        info["reason"] = "直调本地 NVIDIA GPU (CUDA)"
        try:
            info["gpu_name"] = torch.cuda.get_device_name(0)
        except Exception:
            pass
    elif prefer_gpu and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        info["device"], info["mps"] = "mps", True
        info["reason"] = "直调本地 Apple Silicon GPU (MPS)"
    else:
        info["reason"] = "本机无可用 GPU（cuda_available=False / device_count=0），降级 CPU；GPU 直调物理不可行"
    return torch.device(info["device"]), info


# ================= 12 层神经网络（全部真实 nn.Module）=================
class TokenStream(nn.Module):
    """层1：字符流嵌入 + 可学习位置编码。"""

    def __init__(self, vocab_size, d_model=D_MODEL, max_len=MAX_LEN):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_model, padding_idx=PAD)
        self.pos = nn.Parameter(torch.randn(1, max_len, d_model) * 0.02)

    def forward(self, x):
        return self.emb(x) + self.pos[:, :x.size(1), :]


class ContextEncoder(nn.Module):
    """层2：Transformer 上下文编码器。"""

    def __init__(self, d_model=D_MODEL, nhead=NHEAD, nlayers=NLAYERS, ff=FF):
        super().__init__()
        layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=nhead, dim_feedforward=ff,
            dropout=0.1, batch_first=True, activation="gelu")
        self.encoder = nn.TransformerEncoder(layer, num_layers=nlayers)

    def forward(self, h, mask):
        return self.encoder(h, src_key_padding_mask=mask)


class MaskedPool(nn.Module):
    """层3：掩码均值池化（对 padding 不敏感）。"""

    def forward(self, h, mask):
        keep = (~mask).unsqueeze(-1).to(h.dtype)
        return (h * keep).sum(1) / keep.sum(1).clamp(min=1)


class IntentNet(nn.Module):
    """层4：意图分类头。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, pooled):
        return self.net(pooled)


class StyleNet(nn.Module):
    """层5：风格分类头。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, pooled):
        return self.net(pooled)


class SubjectTagger(nn.Module):
    """层6：指针网络（span pointer）——输出主体的起点/终点分布，抽取连续片段。
    比逐字符 BIO 更稳健：结构上不会跳字（"风猫"）或截断（"csv文"）。"""

    def __init__(self, d):
        super().__init__()
        self.start_head = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
        self.end_head = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))

    def forward(self, h):
        return self.start_head(h).squeeze(-1), self.end_head(h).squeeze(-1)  # (B,L),(B,L)


class QualityNet(nn.Module):
    """层7：质量分类头。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, pooled):
        return self.net(pooled)


class CountNet(nn.Module):
    """层8：数量分类头。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, pooled):
        return self.net(pooled)


class SecondsNet(nn.Module):
    """层9：时长分类头。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, pooled):
        return self.net(pooled)


class SlotFusion(nn.Module):
    """层10：槽位融合——把各分类头的软分布嵌入并融合成统一条件向量 cond。"""

    def __init__(self, d=D_MODEL):
        super().__init__()
        self.e_intent = nn.Embedding(len(INTENTS), d)
        self.e_style = nn.Embedding(len(STYLES), d)
        self.e_quality = nn.Embedding(len(QUALITIES), d)
        self.e_count = nn.Embedding(len(COUNT_CLASSES), d)
        self.e_seconds = nn.Embedding(len(SECONDS_CLASSES), d)
        self.fc = nn.Sequential(nn.Linear(d * 5, d * 2), nn.GELU(), nn.Linear(d * 2, d))

    def forward(self, pi, ps, pq, pc, pt):
        # 用软分布对嵌入表加权（可导），保证梯度从融合层回传到各分类头
        vecs = [pi @ self.e_intent.weight, ps @ self.e_style.weight,
                pq @ self.e_quality.weight, pc @ self.e_count.weight,
                pt @ self.e_seconds.weight]
        return self.fc(torch.cat(vecs, dim=-1))


class PromptComposerNet(nn.Module):
    """层11：prompt 合成决策网络——从 cond 回归「细节强度 / 风格强度」，决定 prompt 修饰。"""

    def __init__(self, d=D_MODEL):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 2))

    def forward(self, cond):
        return self.net(cond)  # (B,2): detail, style_strength


class EngineRouter(nn.Module):
    """层12：引擎路由网络——从 cond 决定走哪个生成引擎（真引擎选择由神经链输出）。"""

    def __init__(self, d=D_MODEL):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, len(ENGINES)))

    def forward(self, cond):
        return self.net(cond)


class NeuralBrainChain(nn.Module):
    """全神经网络链：所有槽位与引擎路由均由 nn.Module 逐层产生。"""

    def __init__(self, vocab_size, cfg=None):
        super().__init__()
        cfg = cfg or {}
        d = cfg.get("d_model", D_MODEL)
        self.token_stream = TokenStream(vocab_size, d, cfg.get("max_len", MAX_LEN))
        self.context_encoder = ContextEncoder(d, cfg.get("nhead", NHEAD),
                                              cfg.get("nlayers", NLAYERS), cfg.get("ff", FF))
        self.masked_pool = MaskedPool()
        self.intent_net = IntentNet(d, len(INTENTS))
        self.style_net = StyleNet(d, len(STYLES))
        self.subject_tagger = SubjectTagger(d)
        self.quality_net = QualityNet(d, len(QUALITIES))
        self.count_net = CountNet(d, len(COUNT_CLASSES))
        self.seconds_net = SecondsNet(d, len(SECONDS_CLASSES))
        self.slot_fusion = SlotFusion(d)
        self.prompt_composer = PromptComposerNet(d)
        self.engine_router = EngineRouter(d)

    def forward(self, x, mask, collect_trace=False):
        trace = {}
        h = self.token_stream(x)
        if collect_trace:
            trace["TokenStream"] = list(h.shape)
        h = self.context_encoder(h, mask)
        if collect_trace:
            trace["ContextEncoder"] = list(h.shape)
        pooled = self.masked_pool(h, mask)
        if collect_trace:
            trace["MaskedPool"] = list(pooled.shape)

        li = self.intent_net(pooled)
        ls = self.style_net(pooled)
        sub_start, sub_end = self.subject_tagger(h)
        lq = self.quality_net(pooled)
        lc = self.count_net(pooled)
        lt = self.seconds_net(pooled)
        if collect_trace:
            trace["IntentNet"] = list(li.shape)
            trace["StyleNet"] = list(ls.shape)
            trace["SubjectTagger"] = "start%s + end%s" % (list(sub_start.shape), list(sub_end.shape))
            trace["QualityNet"] = list(lq.shape)
            trace["CountNet"] = list(lc.shape)
            trace["SecondsNet"] = list(lt.shape)

        pi, ps = F.softmax(li, -1), F.softmax(ls, -1)
        pq, pc, pt = F.softmax(lq, -1), F.softmax(lc, -1), F.softmax(lt, -1)
        cond = self.slot_fusion(pi, ps, pq, pc, pt)
        if collect_trace:
            trace["SlotFusion"] = list(cond.shape)
        prompt_dec = self.prompt_composer(cond)
        le = self.engine_router(cond)
        if collect_trace:
            trace["PromptComposerNet"] = list(prompt_dec.shape)
            trace["EngineRouter"] = list(le.shape)

        return {"intent": li, "style": ls, "sub_start": sub_start, "sub_end": sub_end,
                "quality": lq, "count": lc, "seconds": lt, "prompt": prompt_dec,
                "engine": le, "trace": trace}


# ================= 词表 / 编码 =================
def build_vocab(sentences):
    chars = set()
    for s in sentences:
        chars.update(s)
    vocab = {"<pad>": PAD, "<unk>": UNK}
    for c in sorted(chars):
        vocab[c] = len(vocab)
    return vocab


def encode(text, vocab):
    ids = [vocab.get(c, UNK) for c in text[:MAX_LEN]]
    if not ids:
        ids = [UNK]
    mask = [0] * len(ids) + [1] * (MAX_LEN - len(ids))
    ids = ids + [PAD] * (MAX_LEN - len(ids))
    return ids, mask


# ================= 合成训练语料（本地，带全槽位标签，无网络）=================
def synth_corpus():
    """生成带全槽位标签的语料，把规则知识蒸馏进神经网络的每一层。"""
    data = []
    subjects = ["猫", "城市", "数据流", "神经网络", "风景", "机器人", "芯片", "星系", "花朵", "山脉"]
    styles = list(STYLE_ZH.items())

    def add(text, intent, style, quality, count, seconds, engine, subject):
        data.append({"text": text, "intent": INTENTS.index(intent),
                     "style": STYLES.index(style), "quality": QUALITIES.index(quality),
                     "count": COUNT_CLASSES.index(count), "seconds": SECONDS_CLASSES.index(seconds),
                     "engine": ENGINES.index(engine), "subject": subject})

    # images × 风格 × 质量
    for subj in subjects:
        for zh, en in styles:
            for q in [None, "高清", "超清", "4k", "8k"]:
                text = ("{zh}风格的{subj}".format(zh=zh, subj=subj)
                        + ("，" + q if q else ""))
                add(text, "images", en, QUALITY_ZH.get(q, "none"), 4, 10, "ImageGen", subj)
        for tmpl in ["生成{subj}图片", "画一张{subj}", "{subj}海报"]:
            add(tmpl.format(subj=subj), "images", "none", "none", 4, 10, "ImageGen", subj)
        for n in COUNT_CLASSES[:5]:
            add("生成%d张%s图片" % (n, subj), "images", "none", "none", n, 10, "ImageGen", subj)
    # 修饰词/量词负样本：让 SubjectTagger 学会"风/逆光/一只"等不是主体（修泛化）
    decor = ["霓虹逆光", "逆光", "特写", "全景", "体积光", "悬浮", "发光", "电影光",
             "一只", "一个", "精致", "唯美", "神秘", "高清特写"]
    for subj in subjects:
        for zh, en in styles:
            for mod in decor:
                add("画{zh}风格的{subj}，{mod}".format(zh=zh, subj=subj, mod=mod),
                    "images", en, "none", 4, 10, "ImageGen", subj)
    # video × 时长
    for subj in subjects:
        for sec in SECONDS_CLASSES:
            for tmpl in ["做一个%d秒{subj}动画" % sec, "生成%d秒{subj}视频" % sec,
                         "{subj}动态短片%d秒" % sec]:
                add(tmpl.format(subj=subj), "video", "none", "none", 4, sec, "VideoGen", subj)
    # files → 本地引擎
    for kw in ["报告", "csv", "json", "pdf", "数据表格", "文档"]:
        for tmpl in ["生成{kw}文件", "导出{kw}", "{kw}报告"]:
            add(tmpl.format(kw=kw), "files", "none", "none", 4, 10, "LocalProgrammatic", kw)
    random.Random(SEED).shuffle(data)
    return data


def subject_span_labels(text, subject, vocab):
    """指针网络标签：主体起点/终点的位置索引（在截断到 MAX_LEN 的字符序列上）。"""
    ids = [vocab.get(c, UNK) for c in text[:MAX_LEN]]
    start = text.find(subject)
    s = start if start >= 0 else 0
    e = (start + len(subject) - 1) if start >= 0 else 0
    s, e = min(s, len(ids) - 1), min(e, len(ids) - 1)
    ids = ids + [PAD] * (MAX_LEN - len(ids))
    return ids, s, e


# ================= 端到端联合训练 =================
def train(epochs=60, lr=3e-3, prefer_gpu=True):
    os.makedirs(CHAIN_DIR, exist_ok=True)
    device, hw = pick_device(prefer_gpu)
    with open(HW_PATH, "w", encoding="utf-8") as f:
        json.dump(hw, f, ensure_ascii=False, indent=2)

    data = synth_corpus()
    texts = [d["text"] for d in data]
    vocab = build_vocab(texts)
    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)

    enc = [encode(t, vocab) for t in texts]
    X = torch.tensor([e[0] for e in enc], dtype=torch.long)
    M = torch.tensor([e[1] for e in enc], dtype=torch.bool)
    spans = [subject_span_labels(d["text"], d["subject"], vocab) for d in data]
    SS = torch.tensor([t[1] for t in spans], dtype=torch.long)
    SE = torch.tensor([t[2] for t in spans], dtype=torch.long)
    Yi = torch.tensor([d["intent"] for d in data], dtype=torch.long)
    Ys = torch.tensor([d["style"] for d in data], dtype=torch.long)
    Yq = torch.tensor([d["quality"] for d in data], dtype=torch.long)
    Yc = torch.tensor([d["count"] for d in data], dtype=torch.long)
    Yt = torch.tensor([d["seconds"] for d in data], dtype=torch.long)
    Ye = torch.tensor([d["engine"] for d in data], dtype=torch.long)
    # prompt 合成的回归目标：风格≠none → style_strength=1；质量≠none → detail=1
    Yp = torch.tensor([[1.0 if d["quality"] != "none" else 0.4,
                        1.0 if d["style"] != "none" else 0.3] for d in data], dtype=torch.float)
    X, M, SS, SE = X.to(device), M.to(device), SS.to(device), SE.to(device)
    Yi, Ys, Yq, Yc, Yt, Ye, Yp = (t.to(device) for t in (Yi, Ys, Yq, Yc, Yt, Ye, Yp))

    torch.manual_seed(SEED)
    model = NeuralBrainChain(len(vocab)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n, batch = len(data), 32
    history = []
    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        tot, acc = 0.0, {"intent": 0, "style": 0, "quality": 0, "count": 0,
                         "seconds": 0, "engine": 0, "subject": 0}
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            opt.zero_grad()
            out = model(X[idx], M[idx])
            loss = (F.cross_entropy(out["intent"], Yi[idx])
                    + F.cross_entropy(out["style"], Ys[idx])
                    + F.cross_entropy(out["quality"], Yq[idx])
                    + F.cross_entropy(out["count"], Yc[idx])
                    + F.cross_entropy(out["seconds"], Yt[idx])
                    + F.cross_entropy(out["engine"], Ye[idx])
                    + F.cross_entropy(out["sub_start"], SS[idx])
                    + F.cross_entropy(out["sub_end"], SE[idx])
                    + F.mse_loss(out["prompt"], Yp[idx]))
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
            for key, outkey, y in [("intent", "intent", Yi), ("style", "style", Ys),
                                   ("quality", "quality", Yq), ("count", "count", Yc),
                                   ("seconds", "seconds", Yt), ("engine", "engine", Ye)]:
                acc[key] += (out[outkey].argmax(1) == y[idx]).sum().item()
            sub_correct = ((out["sub_start"].argmax(1) == SS[idx]) &
                           (out["sub_end"].argmax(1) == SE[idx])).sum().item()
            acc["subject"] += sub_correct
            acc["subject_total"] = acc.get("subject_total", 0) + len(idx)
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            row = {"epoch": ep + 1, "loss": round(tot / n, 4)}
            for key in ("intent", "style", "quality", "count", "seconds", "engine"):
                row[key + "_acc"] = round(acc[key] / n, 4)
            row["subject_acc"] = round(acc["subject"] / max(acc["subject_total"], 1), 4)
            history.append(row)

    model.eval()
    with torch.no_grad():
        out = model(X, M)
        final = {}
        for key, y in [("intent", Yi), ("style", Ys), ("quality", Yq), ("count", Yc),
                       ("seconds", Yt), ("engine", Ye)]:
            final[key + "_acc"] = round((out[key].argmax(1) == y).float().mean().item(), 4)
        final["subject_acc"] = round(((out["sub_start"].argmax(1) == SS) &
                                      (out["sub_end"].argmax(1) == SE)).float().mean().item(), 4)

    torch.save({"state_dict": model.state_dict(), "vocab_size": len(vocab),
                "config": {"d_model": D_MODEL, "nhead": NHEAD, "nlayers": NLAYERS,
                           "ff": FF, "max_len": MAX_LEN},
                "classes": {"intents": INTENTS, "styles": STYLES, "qualities": QUALITIES,
                            "counts": COUNT_CLASSES, "seconds": SECONDS_CLASSES, "engines": ENGINES},
                "layers": LAYER_NAMES, "trained_at": _now(), "device": hw["device"],
                "epochs": epochs}, MODEL_PATH)
    report = {"at": _now(), "device": hw["device"], "device_reason": hw["reason"],
              "samples": n, "vocab_size": len(vocab), "epochs": epochs,
              "params": sum(p.numel() for p in model.parameters()),
              "layers": LAYER_NAMES, "final": final, "model_path": MODEL_PATH, "history": history,
              "corpus_source": "本机 synth_corpus() 程序化自生成（规则蒸馏），零外部数据集/付费模型API（宪法 v4.2 TI1/TI2）"}
    with open(TRAIN_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report, hw


def load_model():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(VOCAB_PATH):
        return None, None, None
    ckpt = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    vocab = json.load(open(VOCAB_PATH, encoding="utf-8"))
    model = NeuralBrainChain(ckpt["vocab_size"], ckpt["config"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, vocab, ckpt


# ================= 全神经推理 → 认知表示 =================
def predict(text, prefer_gpu=True, with_trace=False):
    model, vocab, ckpt = load_model()
    if model is None:
        return None, "模型未训练，请先运行 --train"
    device, hw = pick_device(prefer_gpu)
    model = model.to(device)
    ids, mask = encode(text, vocab)
    x = torch.tensor([ids], dtype=torch.long, device=device)
    m = torch.tensor([mask], dtype=torch.bool, device=device)
    with torch.no_grad():
        out = model(x, m, collect_trace=with_trace)

    intent = INTENTS[int(out["intent"].argmax(1))]
    style = STYLES[int(out["style"].argmax(1))]
    quality = QUALITIES[int(out["quality"].argmax(1))]
    count = COUNT_CLASSES[int(out["count"].argmax(1))]
    seconds = SECONDS_CLASSES[int(out["seconds"].argmax(1))]
    engine = ENGINES[int(out["engine"].argmax(1))]
    detail, style_strength = out["prompt"][0].tolist()

    # 指针网络抽主体：起点/终点由神经层 argmax 决定，取连续片段（结构上杜绝跳字）
    s = int(out["sub_start"].argmax(1)[0])
    e = int(out["sub_end"].argmax(1)[0])
    if e < s:
        s, e = e, s
    chars = list(text[:MAX_LEN])
    subject = "".join(chars[s:e + 1]) if chars else "abstract neural network"
    subject = re.sub(r"[，。！？、,!?；;：:\s]+", "", subject).strip() or "abstract neural network"

    style_tok = style if (style != "none" and style_strength > 0.5) else "cinematic holographic"
    detail_tok = "ultra detailed" if detail > 0.5 else "detailed"
    prompt_parts = [subject, style_tok, detail_tok, "no text"]
    cog = {
        "raw": text, "intent": intent, "subject": subject,
        "style": style, "style_zh": next((k for k, v in STYLE_ZH.items() if v == style), None),
        "intent_conf": round(float(F.softmax(out["intent"], -1).max()), 4),
        "style_conf": round(float(F.softmax(out["style"], -1).max()), 4),
        "engine_conf": round(float(F.softmax(out["engine"], -1).max()), 4),
        "quality": None if quality == "none" else quality,
        "count": count, "seconds": seconds,
        "engine": engine,
        "channel": "local" if engine == "LocalProgrammatic" else "engine",
        "need_engine": engine != "LocalProgrammatic",
        "prompt": ", ".join(p for p in prompt_parts if p),
        "source": "neural_chain_v5", "device": hw["device"], "at": _now(),
        "layers": LAYER_NAMES,
    }
    if with_trace:
        cog["trace"] = out["trace"]
    return cog, None


def submit_job(cog, count=None, size=None):
    os.makedirs(JOB_DIR, exist_ok=True)
    jid = datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20]
    engine = cog.get("engine") or ("VideoGen" if cog["intent"] == "video" else "ImageGen")
    if engine == "LocalProgrammatic":
        return None, {"status": "local", "reason": "神经引擎路由到本地程序化通道"}
    task = engine
    params = {"prompt": cog["prompt"], "size": size or "1536x1024", "quality": "high"}
    if task == "ImageGen":
        params["count"] = count or cog.get("count") or 4
    else:
        params["seconds"] = cog.get("seconds") or 10
    job = {"id": jid, "model_task": task, "params": params, "cognition": cog,
           "status": "submitted", "at": _now(), "brain": "v5-neural-chain",
           "engine_routed_by": "EngineRouter(nn.Module)",
           "executor": "上层 Agent 模型工具（ImageGen / VideoGen）"}
    path = os.path.join(JOB_DIR, "engine-job-%s.json" % jid)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    return path, job


def arch():
    model, _, ckpt = load_model()
    if model is None:
        print("模型未训练，请先运行 --train")
        return
    print("=== 大脑 v5 · NeuralBrainChain 层结构 ===")
    total = 0
    for name, module in model.named_children():
        p = sum(x.numel() for x in module.parameters())
        total += p
        print("  %-20s 参数 %6d" % (name, p))
    print("  %-20s 参数 %6d" % ("TOTAL", total))
    print("  训练:", ckpt["trained_at"], "| 设备:", ckpt["device"],
          "| 样本:", ckpt.get("samples", "见 train_report.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--arch", action="store_true")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--predict", action="store_true")
    ap.add_argument("--job", action="store_true")
    ap.add_argument("--no-gpu", action="store_true")
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--count", type=int)
    ap.add_argument("--size")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    prefer_gpu = not args.no_gpu

    if args.probe:
        _, hw = pick_device(prefer_gpu)
        print(json.dumps(hw, ensure_ascii=False, indent=2))
        return 0
    if args.train:
        report, hw = train(args.epochs, prefer_gpu=prefer_gpu)
        print("=== 全神经网络链训练完成 ===")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if args.arch:
        arch()
        return 0
    if args.demo:
        print("=== 大脑 v5 · 全神经网络链 演示 ===")
        _, hw = pick_device(prefer_gpu)
        print("算力:", hw["device"], "|", hw["reason"])
        for t in ["画一只赛博朋克风格的猫，霓虹逆光，高清",
                  "科幻风格的全息城市", "做一个10秒数据流光动画", "导出csv报告文件"]:
            cog, err = predict(t, prefer_gpu)
            if err:
                print("\n输入:", t, "| ERR:", err)
                continue
            print("\n输入:", t)
            print("  意图=%s(%.0f%%) 风格=%s 引擎=%s(%.0f%%) 主体=%s" %
                  (cog["intent"], cog["intent_conf"] * 100, cog["style"],
                   cog["engine"], cog["engine_conf"] * 100, cog["subject"]))
            print("  prompt:", cog["prompt"])
        return 0

    text = " ".join(args.text).strip()
    if not text:
        print("用法: neural_chain.py --probe|--train|--arch|--demo|\"语义需求\" [--trace|--predict|--job]")
        return 1
    if args.trace:
        cog, err = predict(text, prefer_gpu, with_trace=True)
        if err:
            print("ERR:", err)
            return 1
        print("=== 逐层张量追踪（证据：链上每层都真实执行）===")
        for layer in LAYER_NAMES:
            print("  %-20s -> %s" % (layer, cog["trace"].get(layer)))
        print("\n认知:", json.dumps({k: cog[k] for k in
              ("intent", "engine", "subject", "prompt")}, ensure_ascii=False))
        return 0
    if args.predict:
        cog, err = predict(text, prefer_gpu)
        if err:
            print("ERR:", err)
            return 1
        print(json.dumps(cog, ensure_ascii=False, indent=2))
        return 0

    cog, err = predict(text, prefer_gpu)
    if err:
        print("ERR:", err)
        return 1
    path, job = submit_job(cog, args.count, args.size)
    print("=== 大脑 v5 · 全神经链认知 → 引擎路由 → job ===")
    print(json.dumps({k: cog[k] for k in
          ("intent", "intent_conf", "style", "engine", "engine_conf", "subject", "prompt", "source", "device")},
          ensure_ascii=False, indent=2))
    if path is None:
        print("\n神经引擎路由结果: 本地程序化通道（无需上层模型）")
    else:
        print("\n已提交:", path)
        print("模型任务:", job["model_task"], "| 参数:", json.dumps(job["params"], ensure_ascii=False))
        print("[提示] 上层执行后回写: python3 neural_brain.py --commit %s <产物路径>" % job["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

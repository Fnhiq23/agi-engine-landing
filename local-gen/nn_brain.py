#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大脑 v4 · 真实神经网络认知模型（PyTorch Transformer）+ GPU 直调适配层。

这不是规则式槽位解析——而是一个真正可训练、可推理、权重落盘的神经网络：
  - 架构：Embedding + 2 层 TransformerEncoder + masked mean pooling + 双分类头
          （意图头 images/video/files；风格头 cyberpunk/sci-fi/... ）
  - 训练：本地合成标注语料，CPU/GPU 自动选择，权重落盘 nn-brain/cognitive_net.pt
  - GPU 直调适配层：pick_device() 自动探测 CUDA / MPS，检测到即直调本地 GPU；
          本机无 GPU 则降级 CPU（torch 2.15.0+cu132, cuda_available=False），如实报告。
  - 集成：NN 预测 → NeuralEngine job → 上层 ImageGen 执行 → --commit 回写闭环。

诚实边界（不可删改）：
  - 【宪法 v4.2 第六部分 · 大脑训练自主 TI1/TI2/TI3/TI4】本模型训练 100% 自主：语料由本机
    synth_corpus() 程序化自生成（规则蒸馏），零外部数据集下载、零第三方付费模型/闭源 API 调用；
    "不用第三方工具"精确定义为不用付费模型服务/闭源API/外部商用数据集，torch/numpy 等开源
    基础库属运行时基础设施（如实标注，不谎称零依赖）；无 GPU 时以 CPU + 程序化合成自举。
    train_report.json 记录 corpus_source 供审计；机器守卫 internal/gates/training-autonomy-gate.py。
  - 本机实测无 GPU（device_count=0），GPU 直调在本机物理不可行；适配层代码 GPU-ready，
    在真正有 GPU 的机器上运行即自动启用 CUDA/MPS。绝不声称本机用了 GPU。
  - 这是一个轻量级认知分类网络，不是"全球最强"模型，也不是 AGI / 意识；
    不联网下载权重，训练与推理全在本地。
  - 不改动 app.html 的 CortexBrain（确定性规则资产 + E2E 门禁），本模块独立可替换。

用法：
  python3 nn_brain.py --probe                       # 硬件探测（GPU 可用性）
  python3 nn_brain.py --train                       # 本地训练 + 权重落盘
  python3 nn_brain.py "画一只赛博朋克风格的猫，高清" --predict  # NN 推理认知表示
  python3 nn_brain.py "画一只赛博朋克风格的猫，高清" --job      # NN 驱动提交生图 job
  python3 nn_brain.py --demo                        # 端到端演示
"""
import argparse
import json
import math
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
NN_DIR = os.path.join(OUT, "nn-brain")
MODEL_PATH = os.path.join(NN_DIR, "cognitive_net.pt")
VOCAB_PATH = os.path.join(NN_DIR, "vocab.json")
HW_PATH = os.path.join(NN_DIR, "hardware.json")
TRAIN_PATH = os.path.join(NN_DIR, "train_report.json")
JOB_DIR = os.path.join(OUT, "engine-jobs")
REGISTRY = os.path.join(OUT, "engine-registry.json")
TZ = timezone(timedelta(hours=8))
SEED = 20261217

INTENTS = ["images", "video", "files"]
STYLES = ["none", "cyberpunk", "sci-fi", "ink", "oil", "pixel", "minimal",
          "holographic", "fractal", "realistic", "watercolor"]
STYLE_ZH = {
    "赛博朋克": "cyberpunk", "科幻": "sci-fi", "水墨": "ink", "油画": "oil",
    "像素": "pixel", "极简": "minimal", "全息": "holographic", "分形": "fractal",
    "写实": "realistic", "水彩": "watercolor", "霓虹": "cyberpunk",
}
STYLE_PAT = re.compile("|".join(STYLE_ZH.keys()), re.I)
QUALITY = re.compile(r"(高清|超清|4k|8k|high|hd|精细)", re.I)
COUNT = re.compile(r"(\d+)\s*张|([一二三四五六七八九十])\s*张")
SECONDS = re.compile(r"(\d+)\s*秒|([一二三四五六七八九十])\s*秒")
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
STOP_PAT = re.compile(
    r"(生成|做|画|来|请|帮我|一个|一张|视频|动画|短片|动起来|动态|图片|图像|图|文件|报告|高清|超清|4k|8k|uhd|hd|"
    r"赛博朋克|写实|水墨|油画|像素|极简|全息|科幻|分形|抽象|水彩|霓虹|超现实|"
    r"特写|全景|对称|俯瞰|居中|黄金分割|浅景深|逆光|体积光|电影光|柔光|黄金时刻|"
    r"静谧|磅礴|神秘|温暖|冷峻|风格|一只|一个|[一二三四五六七八九十]只|[一二三四五六七八九十]个|的|"
    r"\d+\s*张|[一二三四五六七八九十]\s*张|\d+\s*秒)"
)
PAD, UNK = 0, 1
MAX_LEN = 48
D_MODEL, NHEAD, NLAYERS, FF = 64, 4, 2, 128


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ---------------- GPU 直调适配层 ----------------
def pick_device(prefer_gpu=True):
    """自动探测本地算力：CUDA → MPS → CPU。有 GPU 即直调，无则降级并如实返回原因。"""
    info = {"cuda": torch.cuda.is_available(), "mps": False, "device_count": torch.cuda.device_count(),
            "torch": torch.__version__, "reason": "", "device": "cpu"}
    if prefer_gpu and info["cuda"]:
        info["device"] = "cuda"
        info["reason"] = "直调本地 NVIDIA GPU (CUDA)"
        try:
            info["gpu_name"] = torch.cuda.get_device_name(0)
        except Exception:
            pass
    elif prefer_gpu and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        info["device"] = "mps"
        info["mps"] = True
        info["reason"] = "直调本地 Apple Silicon GPU (MPS)"
    else:
        info["device"] = "cpu"
        info["reason"] = "本机无可用 GPU（cuda_available=False / device_count=0），降级 CPU；GPU 直调在物理上不可行"
    return torch.device(info["device"]), info


# ---------------- 真实神经网络 ----------------
class CognitiveNet(nn.Module):
    """Transformer 编码器认知网络：文本 → 意图 + 风格双分类。"""

    def __init__(self, vocab_size, d_model=D_MODEL, nhead=NHEAD,
                 nlayers=NLAYERS, ff=FF, n_intent=len(INTENTS), n_style=len(STYLES)):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_model, padding_idx=PAD)
        self.pos = nn.Parameter(torch.randn(1, MAX_LEN, d_model) * 0.02)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=nhead, dim_feedforward=ff,
            dropout=0.1, batch_first=True, activation="gelu",
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=nlayers)
        self.intent_head = nn.Linear(d_model, n_intent)
        self.style_head = nn.Linear(d_model, n_style)

    def forward(self, x, mask):
        h = self.emb(x) + self.pos[:, :x.size(1), :]
        h = self.encoder(h, src_key_padding_mask=mask)
        keep = (~mask).unsqueeze(-1)
        h = (h * keep).sum(1) / keep.sum(1).clamp(min=1)
        return self.intent_head(h), self.style_head(h)


# ---------------- 词表 / 编码 ----------------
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
    mask = [0] * len(ids) + [1] * (MAX_LEN - len(ids))  # True=padding
    ids = ids + [PAD] * (MAX_LEN - len(ids))
    return ids, mask


# ---------------- 合成训练语料（本地，无网络） ----------------
def synth_corpus():
    """生成标注语料：(文本, 意图idx, 风格idx)。模板化合成，覆盖各意图/风格。"""
    data = []
    subjects = ["猫", "城市", "数据流动", " neural network", "风景", "机器人", "芯片", "星系", "花朵", "山脉"]
    styles = list(STYLE_ZH.items())
    # images + 各风格
    for subj in subjects:
        for zh, en in styles:
            for tmpl in ["画一个{zh}风格的{subj}", "生成{subj}的{zh}插画", "{zh}风格的{subj}，高清"]:
                data.append((tmpl.format(zh=zh, subj=subj), INTENTS.index("images"), STYLES.index(en)))
    # images 无风格
    for subj in subjects:
        for tmpl in ["生成{subj}图片", "画一张{subj}", "{subj}海报"]:
            data.append((tmpl.format(subj=subj), INTENTS.index("images"), STYLES.index("none")))
    # video
    for subj in subjects:
        for tmpl in ["做一个{subj}的动画", "生成10秒{subj}视频", "{subj}动态短片"]:
            data.append((tmpl.format(subj=subj), INTENTS.index("video"), STYLES.index("none")))
    # files
    for kw in ["报告", "csv", "json", "pdf", "数据表格", "文档"]:
        for tmpl in ["生成{kw}文件", "导出{kw}", "{kw}报告"]:
            data.append((tmpl.format(kw=kw), INTENTS.index("files"), STYLES.index("none")))
    random.Random(SEED).shuffle(data)
    return data


def train(epochs=60, lr=3e-3, prefer_gpu=True):
    os.makedirs(NN_DIR, exist_ok=True)
    device, hw = pick_device(prefer_gpu)
    with open(HW_PATH, "w", encoding="utf-8") as f:
        json.dump(hw, f, ensure_ascii=False, indent=2)

    data = synth_corpus()
    texts = [d[0] for d in data]
    vocab = build_vocab(texts)
    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)

    enc = [encode(t, vocab) for t in texts]
    X = torch.tensor([e[0] for e in enc], dtype=torch.long)
    M = torch.tensor([e[1] for e in enc], dtype=torch.bool)
    Yi = torch.tensor([d[1] for d in data], dtype=torch.long)
    Ys = torch.tensor([d[2] for d in data], dtype=torch.long)
    X, M, Yi, Ys = X.to(device), M.to(device), Yi.to(device), Ys.to(device)

    torch.manual_seed(SEED)
    model = CognitiveNet(len(vocab)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n = len(data)
    batch = 32
    history = []
    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        tot, correct_i, correct_s = 0.0, 0, 0
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            opt.zero_grad()
            li, ls = model(X[idx], M[idx])
            loss = F.cross_entropy(li, Yi[idx]) + F.cross_entropy(ls, Ys[idx])
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
            correct_i += (li.argmax(1) == Yi[idx]).sum().item()
            correct_s += (ls.argmax(1) == Ys[idx]).sum().item()
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            history.append({"epoch": ep + 1, "loss": round(tot / n, 4),
                            "intent_acc": round(correct_i / n, 4), "style_acc": round(correct_s / n, 4)})

    model.eval()
    with torch.no_grad():
        li, ls = model(X, M)
        final_i = (li.argmax(1) == Yi).float().mean().item()
        final_s = (ls.argmax(1) == Ys).float().mean().item()

    torch.save({"state_dict": model.state_dict(), "vocab_size": len(vocab),
                "intents": INTENTS, "styles": STYLES, "config":
                {"d_model": D_MODEL, "nhead": NHEAD, "nlayers": NLAYERS, "ff": FF, "max_len": MAX_LEN},
                "trained_at": _now(), "device": hw["device"], "epochs": epochs}, MODEL_PATH)

    report = {
        "at": _now(), "device": hw["device"], "device_reason": hw["reason"],
        "samples": n, "vocab_size": len(vocab), "epochs": epochs,
        "final_intent_acc": round(final_i, 4), "final_style_acc": round(final_s, 4),
        "params": sum(p.numel() for p in model.parameters()),
        "model_path": MODEL_PATH, "history": history,
        "corpus_source": "本机 synth_corpus() 程序化自生成（规则蒸馏），零外部数据集/付费模型API（宪法 v4.2 TI1/TI2）",
    }
    with open(TRAIN_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report, hw


def load_model():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(VOCAB_PATH):
        return None, None, None
    ckpt = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    vocab = json.load(open(VOCAB_PATH, encoding="utf-8"))
    cfg = ckpt["config"]
    model = CognitiveNet(ckpt["vocab_size"], cfg["d_model"], cfg["nhead"], cfg["nlayers"], cfg["ff"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, vocab, ckpt


# ---------------- NN 推理 → 认知表示 ----------------
def predict(text, prefer_gpu=True):
    model, vocab, ckpt = load_model()
    if model is None:
        return None, "模型未训练，请先运行 --train"
    device, hw = pick_device(prefer_gpu)
    model = model.to(device)
    ids, mask = encode(text, vocab)
    x = torch.tensor([ids], dtype=torch.long, device=device)
    m = torch.tensor([mask], dtype=torch.bool, device=device)
    with torch.no_grad():
        li, ls = model(x, m)
        pi = F.softmax(li, -1)[0]
        ps = F.softmax(ls, -1)[0]
    intent = INTENTS[int(li.argmax(1))]
    style_idx = int(ls.argmax(1))
    style = STYLES[style_idx]
    style_zh = next((k for k, v in STYLE_ZH.items() if v == style), None)

    qm = QUALITY.search(text)
    cm = COUNT.search(text)
    sm = SECONDS.search(text)

    def num(m):
        if not m:
            return None
        return int(m.group(1)) if m.group(1) else CN_NUM.get(m.group(2))

    subject = STOP_PAT.sub(" ", text)
    subject = re.sub(r"[，。！？、,!?；;：:]+", " ", subject)
    subject = re.sub(r"\s+", " ", subject).strip() or "abstract neural network"
    prompt_parts = [subject, style if style != "none" else "cinematic holographic",
                    "ultra detailed, no text"]
    cog = {
        "raw": text, "intent": intent, "subject": subject,
        "style": style, "style_zh": style_zh,
        "intent_conf": round(float(pi.max()), 4), "style_conf": round(float(ps.max()), 4),
        "quality": qm.group(0) if qm else None,
        "count": num(cm), "seconds": num(sm),
        "channel": "local" if intent == "files" else "engine",
        "need_engine": intent != "files",
        "prompt": ", ".join(p for p in prompt_parts if p),
        "source": "neural_net", "device": hw["device"], "at": _now(),
    }
    return cog, None


# ---------------- 神经引擎 job（与 v3 共用落盘协议） ----------------
def submit_job(cog, count=None, size=None):
    os.makedirs(JOB_DIR, exist_ok=True)
    jid = datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20]
    task = "VideoGen" if cog["intent"] == "video" else "ImageGen"
    params = {"prompt": cog["prompt"], "size": size or "1536x1024", "quality": "high"}
    if task == "ImageGen":
        params["count"] = count or cog["count"] or 4
    else:
        params["seconds"] = cog["seconds"] or 10
    job = {"id": jid, "model_task": task, "params": params, "cognition": cog,
           "status": "submitted", "at": _now(), "brain": "v4-neural-net",
           "executor": "上层 Agent 模型工具（ImageGen / VideoGen）"}
    path = os.path.join(JOB_DIR, "engine-job-%s.json" % jid)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    return path, job


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*")
    ap.add_argument("--probe", action="store_true", help="硬件探测")
    ap.add_argument("--train", action="store_true", help="本地训练 + 权重落盘")
    ap.add_argument("--predict", action="store_true", help="NN 推理认知表示")
    ap.add_argument("--job", action="store_true", help="NN 驱动提交生图 job")
    ap.add_argument("--no-gpu", action="store_true", help="禁用 GPU（强制 CPU）")
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--count", type=int, help="覆盖生成张数")
    ap.add_argument("--size", help="覆盖分辨率，如 1536x1024")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    prefer_gpu = not args.no_gpu

    if args.probe:
        _, hw = pick_device(prefer_gpu)
        print(json.dumps(hw, ensure_ascii=False, indent=2))
        return 0

    if args.train:
        report, hw = train(args.epochs, prefer_gpu=prefer_gpu)
        print("=== 神经网络训练完成 ===")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if args.demo:
        print("=== 大脑 v4 · 真实神经网络 + GPU 直调适配 演示 ===")
        _, hw = pick_device(prefer_gpu)
        print("算力设备:", hw["device"], "|", hw["reason"])
        for t in ["画一只赛博朋克风格的猫，霓虹逆光，高清",
                  "科幻风格的全息城市", "做一个10秒数据流动画", "导出csv报告文件"]:
            cog, err = predict(t, prefer_gpu)
            if err:
                print("\n输入:", t, "| ERR:", err)
                continue
            print("\n输入:", t)
            print("  NN预测: 意图=%s(%.0f%%) 风格=%s(%.0f%%)" %
                  (cog["intent"], cog["intent_conf"] * 100, cog["style"], cog["style_conf"] * 100))
            print("  prompt:", cog["prompt"])
        return 0

    text = " ".join(args.text).strip()
    if not text:
        print("用法: nn_brain.py --probe | --train | --demo | \"语义需求\" [--predict|--job]")
        return 1

    cog, err = predict(text, prefer_gpu)
    if err:
        print("ERR:", err)
        return 1
    if args.predict:
        print(json.dumps(cog, ensure_ascii=False, indent=2))
        return 0

    path, job = submit_job(cog, args.count, args.size)
    print("=== 大脑 v4 · NN 认知 → 神经引擎 job ===")
    print(json.dumps({k: cog[k] for k in
          ("intent", "intent_conf", "style", "style_conf", "subject", "prompt", "source", "device")},
          ensure_ascii=False, indent=2))
    print("\n已提交:", path)
    print("模型任务:", job["model_task"], "| 参数:", json.dumps(job["params"], ensure_ascii=False))
    print("[提示] 上层执行后回写: python3 neural_brain.py --commit %s <图片路径>" % job["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

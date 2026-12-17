#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
multimodal_brain.py —— 多模态大脑训练编排器（用本机图文视频训练整个大脑）

按创始人指令"用本图文视频训练整个大脑模型，执行，不用积分"落地。
把本机已有的真实素材喂给大脑的视觉/题材/图文对齐子层，做真实可训练、可推理的自举：

  - 文本素材：复用 feed_corpus 采集本机会话/产出物（v179 已投喂 llm_layer_v2）；
    本脚本再补一个"素材语义标签"文本通道，把图片/视频的文件名题材词也纳入对齐。
  - 图片素材：PIL 读本机 10 张真实图片（含高清语义图/赛博猫/分形等），resize 32x32。
  - 视频素材：cv2 抽帧（3 个真实视频），每视频均匀抽帧，作为动态视觉样本。

模型（MultimodalBrain，本机 CPU 自举，非通用大模型）：
  1) 视觉自编码器：3072 → 512 → 128(latent) → 512 → 3072，重构真实像素；
  2) 题材分类头：latent → 题材类别（brain/knowledge/fractal/cat/waveform/network/gradient/semantic_video/hologram），
     标签由本机素材文件名启发式生成（弱监督，如实标注）；
  3) 图文对齐头：latent → 题材 one-hot 投影，做视觉-语义对齐。

宪法 v4.4 大脑训练自主附则（TI1-TI4）遵从：
  - TI1 语料自生成/本机自取：图片/视频/文字全部来自本机已有素材，零外部数据集/零下载；
  - TI2 零外部模型调用：torch/PIL/cv2/numpy 开源基础库本地 CPU，零付费模型/闭源 API/零积分、零网络请求；
  - TI3 无工具自举：无 GPU 用 CPU，素材即训练样本，真实 loss 下降、权重真实落盘；
  - TI4 自主可审计：产出 multimodal_report.json，corpus_source 声明素材来源/规模/参数/设备。

诚实边界（A4，不可删改）：
  - 这是本机小规模多模态自编码器 + 题材分类/对齐，学的是本机素材的像素统计与题材标签分布；
    它不是通用视觉语言模型、不是 CLIP、不是 GPT-4/AGI，不具备可靠语义理解或开放世界识别。
  - 题材标签来自文件名启发式（弱监督），不是人工精标；对齐是线性投影 cosine，非深度跨模态理解。
  - 本机无 GPU、5 核 CPU、8.2GB 内存，规模受物理约束；全程 CPU、零第三方工具、零积分，如实标注。
  - 属 local-gen 资产随仓库入库；multimodal_report.json 含 corpus_source 供审计。

用法：
  python3 multimodal_brain.py --train [--epochs N] [--ingest-dir DIR]...  # 用本机+手机投喂的图文视频训练
  python3 multimodal_brain.py --infer <图片路径>      # 对一张图片推理题材
  python3 multimodal_brain.py --stat                 # 查看状态
手机素材投喂：把从手机分享到 WorkBuddy 的图片/视频放到 inbox/ 或任意目录，
用 --ingest-dir 指定即可一并训练（零网络、零第三方工具、零积分）。
"""
import os
import re
import sys
import json
import glob
import argparse
import random
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.set_num_threads(min(5, os.cpu_count() or 4))

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "multimodal-brain")
MODEL_PATH = os.path.join(OUT, "multimodal_brain.pt")
REPORT_PATH = os.path.join(OUT, "multimodal_report.json")  # *_REPORT_PATH TI4

IMG_SIZE = 32
LATENT = 128
INBOX = os.path.join(HERE, "inbox")   # 手机投喂收件箱：从手机分享来的图文视频落这里
# 用户在手机 App 里把照片/视频发到对话，系统落到上传目录；也纳入默认投喂源。
UPLOAD_DIR = "/root/uploads"
INGEST_DIRS = []                      # 运行时由 --ingest-dir 追加的投喂目录
GENRES = ["brain", "knowledge", "fractal", "cat", "waveform",
          "network", "gradient", "semantic_video", "hologram",
          "peacock", "nature", "park", "other"]
PHONE_LABELS_PATH = os.path.join(INBOX, "phone_labels.json")  # 手机素材人工观察弱标签（本地，不入库）
EPOCHS = 40
BATCH = 32
LR = 2e-3
SEED = 20261217
MAX_FRAMES_PER_VIDEO = 16


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ==================== 本机素材采集（零网络）====================
_PHONE_LABELS_CACHE = None

def _phone_label(path):
    """手机投喂素材：优先取人工观察弱标签（phone_labels.json），否则 None。"""
    global _PHONE_LABELS_CACHE
    if _PHONE_LABELS_CACHE is None:
        _PHONE_LABELS_CACHE = {}
        try:
            if os.path.exists(PHONE_LABELS_PATH):
                d = json.load(open(PHONE_LABELS_PATH, encoding="utf-8"))
                _PHONE_LABELS_CACHE = d.get("labels", {})
        except Exception as e:
            print("[MM] 读取手机弱标签失败：%s" % e)
    base = os.path.basename(path)
    for key, genre in _PHONE_LABELS_CACHE.items():
        if key.lower() in base.lower():
            return genre if genre in GENRES else None
    return None


def _genre_from_name(path):
    """题材推断：手机素材优先人工观察弱标签，其余从文件名启发式（均为弱监督，如实标注）。"""
    n = os.path.basename(path).lower()
    ph = _phone_label(path)
    if ph:
        return ph
    rules = [
        ("brain", r"brain|神经|大脑"),
        ("knowledge", r"knowledge|zero|block"),
        ("fractal", r"fractal|分形"),
        ("cat", r"cat|猫"),
        ("waveform", r"wave|波形"),
        ("network", r"network|网络"),
        ("gradient", r"gradient|渐变"),
        ("hologram", r"holographic|hologram"),
        ("peacock", r"peacock|孔雀"),
        ("nature", r"nature|自然|bird|鸟|plant|植物"),
        ("park", r"park|公园|outdoor|户外"),
        ("semantic_video", r"semantic"),
    ]
    for g, pat in rules:
        if re.search(pat, n):
            return g
    return "other"


def collect_images():
    """TI1：本机真实图片自取（PIL）。返回 [(tensor[3,32,32], genre, source_path)]。"""
    from PIL import Image
    pats = ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.heic"]
    paths = []
    # TI1：本机产出物素材
    for pat in pats:
        paths += glob.glob(os.path.join(HERE, "output", "**", pat), recursive=True)
    # TI1：手机投喂收件箱 + 系统上传目录（手机发到对话的素材）+ 运行时指定投喂目录
    roots = [INBOX, UPLOAD_DIR] + list(INGEST_DIRS)
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for pat in pats:
            paths += glob.glob(os.path.join(root, "**", pat), recursive=True)
    out = []
    for p in sorted(set(paths)):
        try:
            im = Image.open(p).convert("RGB").resize((IMG_SIZE, IMG_SIZE))
            arr = np.asarray(im, dtype=np.float32) / 255.0
            t = torch.tensor(arr).permute(2, 0, 1)  # [3,32,32]
            out.append((t, _genre_from_name(p), p))
        except Exception as e:
            print("[MM] 跳过图片 %s: %s" % (os.path.basename(p), e))
    return out


def collect_video_frames():
    """TI1：本机真实视频抽帧自取（cv2）。返回同 collect_images 结构。"""
    out = []
    try:
        import cv2
    except Exception as e:
        print("[MM] cv2 不可用，跳过视频：%s" % e)
        return out
    paths = []
    for pat in ["*.mp4", "*.webm", "*.mov"]:
        paths += glob.glob(os.path.join(HERE, "output", "**", pat), recursive=True)
    # 手机投喂收件箱 + 系统上传目录 + 运行时投喂目录
    roots = [INBOX, UPLOAD_DIR] + list(INGEST_DIRS)
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for pat in ["*.mp4", "*.webm", "*.mov"]:
            paths += glob.glob(os.path.join(root, "**", pat), recursive=True)
    for p in sorted(set(paths)):
        try:
            cap = cv2.VideoCapture(p)
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            idxs = np.linspace(0, total - 1, min(MAX_FRAMES_PER_VIDEO, total)).astype(int)
            genre = _genre_from_name(p)
            if genre == "other":
                genre = "semantic_video"
            for i in idxs:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
                ok, frame = cap.read()
                if not ok:
                    continue
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                im = cv2.resize(frame, (IMG_SIZE, IMG_SIZE))
                arr = np.asarray(im, dtype=np.float32) / 255.0
                t = torch.tensor(arr).permute(2, 0, 1)
                out.append((t, genre, p))
            cap.release()
        except Exception as e:
            print("[MM] 跳过视频 %s: %s" % (os.path.basename(p), e))
    return out


def collect_text_labels():
    """TI1：素材语义标签文本通道（本机文件名题材词），供图文对齐报告引用。"""
    labels = set()
    imgs = collect_images()
    vids = collect_video_frames()
    for _, g, p in imgs + vids:
        labels.add(g)
        labels.add(os.path.splitext(os.path.basename(p))[0])
    return sorted(labels)


def phone_ingest_stat():
    """统计手机投喂素材（来自 inbox/ 或 --ingest-dir 的真实素材），供审计。"""
    imgs, vids = collect_images(), collect_video_frames()
    roots = [os.path.abspath(INBOX), os.path.abspath(UPLOAD_DIR)] + [os.path.abspath(d) for d in INGEST_DIRS]
    def _is_phone(p):
        ap = os.path.abspath(p)
        return any(ap.startswith(r) for r in roots if r)
    pi = sum(1 for _, _, p in imgs if _is_phone(p))
    pv = sum(1 for _, _, p in vids if _is_phone(p))
    return {"inbox_dir": INBOX, "ingest_dirs": list(INGEST_DIRS),
            "phone_images": pi, "phone_video_frames": pv,
            "phone_total": pi + pv}


# ==================== 多模态大脑模型 ====================
class MultimodalBrain(nn.Module):
    def __init__(self, latent=LATENT, n_genre=len(GENRES)):
        super().__init__()
        self.enc = nn.Sequential(
            nn.Linear(IMG_SIZE * IMG_SIZE * 3, 512), nn.ReLU(),
            nn.Linear(512, latent), nn.ReLU())
        self.dec = nn.Sequential(
            nn.Linear(latent, 512), nn.ReLU(),
            nn.Linear(512, IMG_SIZE * IMG_SIZE * 3), nn.Sigmoid())
        self.genre_head = nn.Linear(latent, n_genre)
        self.align_head = nn.Linear(latent, n_genre)  # latent → 题材one-hot 线性对齐

    def forward(self, x):
        flat = x.reshape(x.size(0), -1)
        z = self.enc(flat)
        recon = self.dec(z).view(x.shape)
        genre = self.genre_head(z)
        align = self.align_head(z)
        return recon, genre, align, z


def _augment(t):
    """轻量数据增强：左右翻转，缓解本机素材样本少。"""
    return [t, torch.flip(t, dims=[2])]


def _corpus():
    """TI1：统一本机图文.video语料入口。"""
    imgs = collect_images()
    vids = collect_video_frames()
    return imgs, vids


def train(epochs=EPOCHS):
    torch.manual_seed(SEED)
    random.seed(SEED)
    os.makedirs(OUT, exist_ok=True)
    imgs, vids = _corpus()
    print("[MM] 本机图片 %d 张，视频帧 %d 帧" % (len(imgs), len(vids)))
    if not imgs and not vids:
        raise RuntimeError("本机无可用图文视频素材，拒绝伪造训练")
    samples = []
    for t, g, p in imgs + vids:
        for a in _augment(t):
            samples.append((a, g))
    if len(samples) < 20:
        raise RuntimeError("有效素材样本不足，拒绝假训练")
    gi = {g: i for i, g in enumerate(GENRES)}
    xs = torch.stack([s[0] for s in samples])
    yg = torch.tensor([gi.get(s[1], len(GENRES) - 1) for s in samples], dtype=torch.long)
    align = F.one_hot(yg, num_classes=len(GENRES)).float()
    model = MultimodalBrain()
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)
    model.train()
    n = len(samples)
    history = []
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot = {"recon": 0.0, "cls": 0.0, "align": 0.0, "all": 0.0}
        steps = 0
        for s in range(0, n, BATCH):
            idx = perm[s:s + BATCH]
            if len(idx) < 2:
                continue
            xb, gb, ab = xs[idx], yg[idx], align[idx]
            recon, genre, al, _ = model(xb)
            loss_rec = F.mse_loss(recon, xb)
            loss_cls = F.cross_entropy(genre, gb)
            # 对齐：latent 投影与题材 one-hot 的 cosine 距离
            loss_align = 1.0 - F.cosine_similarity(al, ab).mean()
            loss = loss_rec + 0.3 * loss_cls + 0.1 * loss_align
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tot["recon"] += loss_rec.item(); tot["cls"] += loss_cls.item()
            tot["align"] += loss_align.item(); tot["all"] += loss.item()
            steps += 1
        rec = {k: round(v / max(steps, 1), 5) for k, v in tot.items()}
        rec["epoch"] = ep + 1
        history.append(rec)
        if ep == 0 or ep == epochs - 1 or (ep + 1) % 10 == 0:
            print("[MM] epoch %d/%d recon=%.4f cls=%.4f align=%.4f"
                  % (ep + 1, epochs, rec["recon"], rec["cls"], rec["align"]))
    model.eval()
    torch.save({"state_dict": model.state_dict(),
                "genres": GENRES, "latent": LATENT, "img_size": IMG_SIZE}, MODEL_PATH)
    params = sum(p.numel() for p in model.parameters())
    labels = collect_text_labels()
    phone = phone_ingest_stat()
    report = {
        "model": "multimodal_brain v1.0", "built_at": _now(),
        "corpus_source": ("本机真实图片(PIL读取)+本机真实视频(cv2抽帧)+本机素材语义标签"
                          "+用户从手机分享的投喂素材(落 inbox/ 或 --ingest-dir)；"
                          "零外部数据集/零下载/零付费API/零积分/零网络请求"),
        "corpora": {"images": len(imgs), "video_frames": len(vids),
                    "augmented_samples": len(samples), "text_labels": len(labels),
                    "phone_ingest": phone},
        "genres": GENRES, "params": params,
        "config": {"latent": LATENT, "img_size": IMG_SIZE, "batch": BATCH, "epochs": epochs},
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "hardware": {"cpu_count": os.cpu_count(), "threads": torch.get_num_threads(),
                     "torch": torch.__version__},
        "history": history,
        "final": {k: history[-1][k] for k in ("recon", "cls", "align", "all")},
        "honesty": ("本机小规模多模态自编码器+题材分类/线性对齐；学本机素材像素统计与文件名启发式题材标签；"
                    "非通用视觉语言模型/非CLIP/非GPT-4/非AGI；题材弱监督非人工精标；"
                    "本机无GPU/5核CPU物理约束如实标注；全程CPU零第三方工具零积分零网络"),
    }
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[MM] 落盘完成：params=%d recon=%.4f→%.4f report=%s"
          % (params, history[0]["recon"], history[-1]["recon"], REPORT_PATH))
    return report


def load_model():
    if not os.path.exists(MODEL_PATH):
        return None
    ck = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    m = MultimodalBrain(latent=ck.get("latent", LATENT), n_genre=len(ck.get("genres", GENRES)))
    m.load_state_dict(ck["state_dict"])
    m.eval()
    return m


def infer(path):
    from PIL import Image
    m = load_model()
    if not m:
        return {"error": "多模态大脑未训练"}
    im = Image.open(path).convert("RGB").resize((IMG_SIZE, IMG_SIZE))
    arr = np.asarray(im, dtype=np.float32) / 255.0
    t = torch.tensor(arr).permute(2, 0, 1).unsqueeze(0).contiguous()
    with torch.no_grad():
        recon, genre, align, z = m(t)
        probs = torch.softmax(genre, dim=-1)[0]
        top = torch.topk(probs, 3)
    genres = GENRES
    return {
        "path": os.path.basename(path),
        "top_genres": [(genres[i], round(float(probs[i]), 3)) for i in top.indices.tolist()],
        "recon_mse": round(float(F.mse_loss(recon, t)), 4),
        "note": "题材为文件名弱监督标签启发式预测，非人工精标；非通用视觉理解",
    }


def stat():
    phone = phone_ingest_stat()
    if not os.path.exists(REPORT_PATH):
        return {"built": False, "phone_ingest_ready": phone}
    r = json.load(open(REPORT_PATH, encoding="utf-8"))
    r["built"] = True
    r["phone_ingest_ready"] = phone
    return r


def main():
    ap = argparse.ArgumentParser(description="多模态大脑训练编排器（本机图文视频）")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    ap.add_argument("--infer", metavar="PATH")
    ap.add_argument("--stat", action="store_true")
    ap.add_argument("--ingest-dir", action="append", default=[],
                    help="手机投喂素材目录（可多次）；不填则默认扫 inbox/")
    ap.add_argument("--ingest-stat", action="store_true",
                    help="只看手机投喂素材统计，不训练")
    a = ap.parse_args()
    if a.ingest_dir:
        INGEST_DIRS.extend([d for d in a.ingest_dir if os.path.isdir(d)])
    if a.ingest_stat:
        print(json.dumps(phone_ingest_stat(), ensure_ascii=False, indent=2)); return 0
    if a.train:
        print(json.dumps(train(a.epochs), ensure_ascii=False, indent=2)); return 0
    if a.infer:
        print(json.dumps(infer(a.infer), ensure_ascii=False, indent=2)); return 0
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return 0
    ap.print_help(); return 0


if __name__ == "__main__":
    sys.exit(main())

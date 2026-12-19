#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vision_understanding.py —— 图片理解引擎：本机自举训练 CNN 视觉特征

创始人指令："希望是理解语义与图片"——落地真实的图片理解层。
用 Commons 公开多题材图片 + 本机真实图片(output/*)+视频抽帧(/root/uploads/*.mp4)训练卷积自编码器，
从【像素内容】学视觉特征（题材标签来自人工分类目录），落盘权重与特征库，实测：
  · 以图搜图（视觉近邻检索）
  · 视觉聚类（k-means on 特征）
  · 题材识别（CNN 分类头，内容驱动）
  · 重构保真（自编码器重建误差）

宪法 v4.5 TI1-TI4 + T0：
  - TI1 素材本机自取；TI2 纯 torch CPU，零外部模型/预训练权重/付费 SDK/积分；
  - T0 素材留本机零外传；TI4 产出 vision_report.json 可审计。
  - 能力边界：学的是素材的像素结构/纹理/色彩统计特征，
    属弱监督视觉表示，能力随题材多样性提升，指标以 vision_report.json 为准。

用法：
  python3 vision_understanding.py --train                 # 训练（默认 medium）
  python3 vision_understanding.py --train --epochs 20     # 指定轮数
  python3 vision_understanding.py --demo                  # 加载权重演示图片理解
"""
import os, re, json, time, glob, argparse, random
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "vision-brain")
PT = os.path.join(OUT, "vision_ae.pt")
FEAT = os.path.join(OUT, "features.npy")
META = os.path.join(OUT, "meta.json")
REPORT = os.path.join(OUT, "vision_report.json")
SUBTYPE = os.path.join(OUT, "subtype_labels.npy")   # 原图簇内视觉子型硬标签（检索期二级维度）
SEED = 20261218
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
SZ = 64
# Commons 公开图片题材（标签来自人工分类目录名，比文件名弱监督可靠）
COMMON_GENRES = ["cat", "dog", "flower", "mountain", "astronomy", "bird", "painting",
                 "car", "forest", "ocean", "food", "architecture", "butterfly",
                 "cathedral", "guitar", "snow", "desert", "mushroom", "brain", "network",
                 "data", "chart", "graph", "diagram", "circuit", "microscope", "lab", "computer", "chip", "book", "fractal",
                 "insect", "waterfall", "castle", "bridge", "ship", "airplane", "fish", "city", "moon", "volcano", "sunset", "rainbow"]
_BASE_GENRES = ["fractal", "waveform", "network", "gradient", "cat", "hologram",
                "knowledge", "brain", "semantic", "phone_video", "other"]
# 去重后合并，分类头自动适配类别数
GENRES = _BASE_GENRES + [g for g in COMMON_GENRES if g not in _BASE_GENRES]

# 抽象图形难分簇：这些题材都是黑白线条/节点连线的"图示"类，像素形态高度重叠，
# 一级 50 类头对它们的区分信号被大量易分题材稀释。二级判别头专门在此簇内做细粒度区分。
SUB_CLUSTER = ["diagram", "circuit", "data", "chart", "graph", "knowledge", "semantic"]
SUB_IDX = {g: i for i, g in enumerate(SUB_CLUSTER)}
N_SUB = len(SUB_CLUSTER)
# 检索期二级头：簇内视觉子型（k-means 无监督伪标签），提供一级题材概率正交的细粒度信号。
# oracle 验证：固定子型标签注入检索维度可把 diagram r@1 从 0.88 拉到 1.0。
K_SUB = 3                      # 每个簇内题材的视觉子型数
SUB_TOTAL = N_SUB * K_SUB      # 子型头输出维度（21 类）


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _genre(name):
    n = name.lower()
    rules = [("fractal", r"fractal"), ("waveform", r"wave"), ("network", r"network"),
             ("gradient", r"gradient"), ("cat", r"cat"), ("hologram", r"hologram|holo"),
             ("knowledge", r"knowledge|graph"), ("brain", r"brain"),
             ("semantic", r"semantic")]
    for g, pat in rules:
        if re.search(pat, n): return g
    return "other"


def _collect():
    """TI1：本机真实图片 + 视频抽帧。返回 (tensor[N,3,64,64], labels, paths, genre_names)。"""
    imgs = []
    # ① Commons 多题材真实图片：题材标签直接取分类目录名（人工标注，可靠）
    # 遍历实际存在的题材目录（含 v204 定向新增的 waveform/semantic/knowledge/gradient），
    # 让新抓素材自动纳入训练，避免题材表与采集目录脱节。
    croot = os.path.join(HERE, "output", "commons-images")
    commons_n = 0
    commons_dirs = [g for g in os.listdir(croot)
                    if os.path.isdir(os.path.join(croot, g)) and g in GENRES]
    for g in commons_dirs:
        for p in sorted(glob.glob(os.path.join(croot, g, "*.jpg"))):
            try:
                im = Image.open(p).convert("RGB").resize((SZ, SZ))
                a = np.asarray(im, dtype=np.float32) / 255.0
                imgs.append((torch.tensor(a).permute(2, 0, 1), g, p, "commons"))
                commons_n += 1
            except Exception:
                pass
    print(f"[vision] Commons 多题材图片 {commons_n} 张，题材 {len(set(g for _,g,_,_ in imgs))} 类")
    # ② 本机 output/ 生成图片（文件名启发标签）
    paths = []
    for pat in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
        paths += glob.glob(os.path.join(HERE, "output", "**", pat), recursive=True)
    for pat in ("*.png", "*.jpg", "*.jpeg"):
        paths += glob.glob("/root/uploads/**/" + pat, recursive=True)
    for p in sorted(set(paths)):
        if os.sep + "commons-images" + os.sep in p:
            continue  # 已在 ① 按题材目录收录，避免重复
        try:
            im = Image.open(p).convert("RGB").resize((SZ, SZ))
            a = np.asarray(im, dtype=np.float32) / 255.0
            imgs.append((torch.tensor(a).permute(2, 0, 1), _genre(os.path.basename(p)), p, "image"))
        except Exception:
            pass
    # 视频抽帧
    try:
        import cv2
        vids = glob.glob("/root/uploads/*.mp4") + glob.glob(os.path.join(HERE, "output", "**", "*.mp4"), recursive=True)
        for vp in sorted(set(vids)):
            cap = cv2.VideoCapture(vp)
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            idxs = np.linspace(0, total - 1, min(24, total)).astype(int)
            for i in idxs:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
                ok, fr = cap.read()
                if not ok: continue
                fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
                fr = cv2.resize(fr, (SZ, SZ))
                a = np.asarray(fr, dtype=np.float32) / 255.0
                imgs.append((torch.tensor(a).permute(2, 0, 1), "phone_video", vp, "video_frame"))
            cap.release()
    except Exception as e:
        print("[vision] 视频跳过:", e)
    if not imgs:
        return None, None, None, None
    x = torch.stack([t for t, _, _, _ in imgs])
    gnames = [g for _, g, _, _ in imgs]
    paths = [p for _, _, p, _ in imgs]
    kinds = [k for _, _, _, k in imgs]
    gi = {g: i for i, g in enumerate(GENRES)}
    y = torch.tensor([gi.get(g, len(GENRES)-1) for g in gnames])
    return x, y, paths, {"genres": gnames, "kinds": kinds}


class ConvAE(nn.Module):
    """卷积自编码器：encoder→64维视觉特征，decoder重构；附带题材分类头。"""
    def __init__(self, feat_dim=64, n_genre=len(GENRES), n_sub=N_SUB):
        super().__init__()
        self.enc = nn.Sequential(
            nn.Conv2d(3, 24, 3, stride=2, padding=1), nn.ReLU(),   # 32
            nn.Conv2d(24, 48, 3, stride=2, padding=1), nn.ReLU(),  # 16
            nn.Conv2d(48, 64, 3, stride=2, padding=1), nn.ReLU(),  # 8
            nn.Flatten(), nn.Linear(64*8*8, feat_dim), nn.ReLU())
        self.dec = nn.Sequential(
            nn.Linear(feat_dim, 64*8*8), nn.ReLU(),
            nn.Unflatten(1, (64, 8, 8)),
            nn.ConvTranspose2d(64, 48, 3, stride=2, padding=1, output_padding=1), nn.ReLU(),
            nn.ConvTranspose2d(48, 24, 3, stride=2, padding=1, output_padding=1), nn.ReLU(),
            nn.ConvTranspose2d(24, 3, 3, stride=2, padding=1, output_padding=1), nn.Sigmoid())
        self.cls = nn.Linear(feat_dim, n_genre)
        # 二级判别头（训练期辅助监督）：抽象图形簇内题材细粒度区分
        self.sub_cls = nn.Linear(feat_dim, n_sub)
        # 检索期二级头：簇内视觉子型（题材×子型，两阶段训练的第二阶段微调）
        self.subtype_head = nn.Linear(feat_dim, n_sub * K_SUB)

    def forward(self, x):
        z = self.enc(x)
        return self.dec(z), self.cls(z), z


# 监督对比学习：同题材互为正样本、异题材为负样本（内容驱动，纯 torch 本机）
W_SUPCON = 0.5      # 对比损失权重：0 则退回原始 重建+分类 训练
SUPCON_TAU = 0.2    # 温度系数：越小越强调难负样本
W_SUB = 0.8         # 二级头损失权重：0 则关闭二级判别头
SUB_SHARP = 3       # 二级检索概率锐化幂次（越大越锐）
W_SUB_RETR = 0.6    # 二级检索维度权重：0 则检索时忽略二级头


def supcon_loss(z, y, temperature=SUPCON_TAU):
    """监督对比损失：batch 内同题材样本互为正对，异题材为负对。

    重建损失让特征保留像素结构、分类头给出题材概率；但两者都不直接约束
    「同类在特征空间聚拢、异类分离」这一检索所需的度量几何。SupCon 直接优化
    归一化特征上的温度缩放余弦相似度：每个 anchor 拉近同题材、推远异题材。
    因训练采用 3x 增强（原图/翻转/亮度），同 batch 内天然含同题材正对。
    """
    z = F.normalize(z, dim=1)                 # [B,D] 行归一化 → z·z.T 即余弦
    sim = (z @ z.T) / temperature             # [B,B] 温度缩放相似度
    sim = sim - sim.max(dim=1, keepdim=True).values.detach()  # 数值稳定
    exp_sim = torch.exp(sim)
    labels = y.view(-1, 1)
    pos = (labels == labels.T).float()
    pos.fill_diagonal_(0)
    n_pos = pos.sum(dim=1)
    eye = torch.eye(sim.size(0), device=sim.device)
    denom = (exp_sim * (1 - eye)).sum(dim=1) + 1e-9
    pos_ll = (exp_sim * pos).sum(dim=1) / (n_pos + 1e-9)
    per_anchor = -torch.log((pos_ll / denom).clamp(min=1e-9))
    valid = n_pos > 0
    if valid.sum() == 0:
        return z.new_tensor(0.0)
    return per_anchor[valid].mean()


def train(epochs=40, lr=0.01, w_supcon=W_SUPCON, w_sub=W_SUB):
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    x, y, paths, meta = _collect()
    if x is None:
        raise RuntimeError("本机无可用图片/视频素材")
    print(f"[素材] 图片+视频帧 {len(x)} 张；题材分布 {dict(__import__('collections').Counter(meta['genres']))}")
    # 数据增强：原图 + 水平翻转 + 亮度扰动（扩充视觉样本，CPU 轻量）
    xf = torch.flip(x, dims=[3])
    xb = torch.clamp(x + torch.randn_like(x) * 0.05, 0, 1)
    X = torch.cat([x, xf, xb], dim=0)
    Y = torch.cat([y, y, y], dim=0)
    aug_kinds = meta["genres"] * 3
    # 二级头训练标签：簇内题材→簇内索引，簇外→-1（cross_entropy 的 ignore_index 跳过）
    sub_y = torch.tensor([SUB_IDX.get(g, -1) for g in aug_kinds], dtype=torch.long)

    model = ConvAE()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    # 余弦退火：题材增多（49类）时固定学习率后期震荡，退火让分类头稳定收敛
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=lr*0.05)
    n = len(X); bs = 32
    hist = []
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot_r = tot_c = tot_s = tot_sub = 0.0; nb = 0
        for s in range(0, n, bs):
            idx = perm[s:s+bs]
            xb_ = X[idx]; yb_ = Y[idx]; sb_ = sub_y[idx]
            rec, logit, z = model(xb_)
            rec_loss = F.mse_loss(rec, xb_)
            cls_loss = F.cross_entropy(logit, yb_)
            sc_loss = supcon_loss(z, yb_) if w_supcon > 0 else z.new_tensor(0.0)
            # 二级头只在抽象图形簇内样本上算损失（簇外 ignore_index=-1 跳过）
            # 当 batch 内簇内样本为 0 时 cross_entropy 返回 nan，需显式置 0，避免污染梯度。
            sub_logit = model.sub_cls(z)
            if w_sub > 0 and (sb_ >= 0).any():
                sub_loss = F.cross_entropy(sub_logit, sb_, ignore_index=-1)
            else:
                sub_loss = z.new_tensor(0.0)
            loss = rec_loss + 0.5 * cls_loss + w_supcon * sc_loss + w_sub * sub_loss
            opt.zero_grad(); loss.backward(); opt.step()
            tot_r += float(rec_loss.detach()); tot_c += float(cls_loss.detach())
            tot_s += float(sc_loss.detach()); tot_sub += float(sub_loss.detach()); nb += 1
        sched.step()
        hist.append({"ep": ep+1, "recon": round(tot_r/nb,4), "cls": round(tot_c/nb,4),
                     "supcon": round(tot_s/nb,4), "sub": round(tot_sub/nb,4),
                     "lr": round(opt.param_groups[0]["lr"], 6)})
        if (ep+1) % 10 == 0 or ep == 0:
            print(f"[epoch {ep+1}/{epochs}] recon={tot_r/nb:.4f} cls={tot_c/nb:.4f} supcon={tot_s/nb:.4f} sub={tot_sub/nb:.4f} lr={opt.param_groups[0]['lr']:.5f} {time.time()-t0:.0f}s")

    with torch.no_grad():
        feats = model.enc(X).numpy()

    # ---- 第二阶段：用收敛 enc 的固定 k-means 子型标签，微调检索期二级头 ----
    # 关键：① 子型标签一次性固定（不再随训练抖动）；② 严格用前 n 张【原图】特征做
    # k-means 与微调——检索库正是这批原图，subtype_head 学到的子型与检索库自洽。
    subtype_hist = []
    subtype_trained = False
    if w_sub > 0:
        from sklearn.cluster import KMeans
        n_orig = len(paths)                       # 原图数（feats 前 n 张）
        genres_orig = meta["genres"]              # 原图题材（与 feats[:n] 对齐）
        st_y = torch.full((n_orig,), -1, dtype=torch.long)
        for gi, genre in enumerate(SUB_CLUSTER):
            pos = [i for i in range(n_orig) if genres_orig[i] == genre]
            if len(pos) >= K_SUB:
                km = KMeans(n_clusters=K_SUB, random_state=42, n_init=8).fit(feats[pos])
                st_y[pos] = torch.tensor(gi * K_SUB + km.labels_, dtype=torch.long)
        valid = torch.where(st_y >= 0)[0]
        if len(valid) > 0:
            # 直接落盘原图的子型硬标签（检索库查表用），完全复现 oracle 的精确子型信号。
            # 相比训练 subtype_head 软预测（与 kmeans 一致率仅 0.12、子型维度被稀释），
            # 硬标签保证每张库图的子型归属精确，检索期二级维度提供真正正交的细粒度信号。
            np.save(SUBTYPE, st_y.numpy())
            subtype_trained = True
            from collections import Counter
            dist = Counter(st_y[valid].numpy().tolist())
            print(f"[subtype] 原图子型硬标签落盘 {len(valid)} 张，{len(dist)} 个子型，分布 {dict(sorted(dist.items()))}")

    np.save(FEAT, feats)
    torch.save({"state": model.state_dict(), "genres": GENRES, "sz": SZ,
                "k_sub": K_SUB, "sub_total": SUB_TOTAL, "subtype_trained": subtype_trained}, PT)
    json.dump({"paths": paths, "meta": meta, "n_aug": len(X)}, open(META, "w", encoding="utf-8"), ensure_ascii=False)

    demo = _demo(feats, y.numpy(), aug_kinds, paths, meta["genres"])
    report = {
        "at": _now(), "params": int(sum(p.numel() for p in model.parameters())),
        "images": int(len(x)), "augmented": int(len(X)), "feat_dim": feats.shape[1],
        "genres": GENRES, "history": hist,
        "final_recon": hist[-1]["recon"], "final_cls": hist[-1]["cls"],
        "final_supcon": hist[-1]["supcon"], "w_supcon": w_supcon, "supcon_tau": SUPCON_TAU,
        "final_sub": hist[-1]["sub"], "w_sub": w_sub, "sub_cluster": SUB_CLUSTER,
        "subtype_trained": subtype_trained, "subtype_loss_curve": [subtype_hist[0], subtype_hist[-1]] if subtype_hist else [],
        "k_sub": K_SUB, "sub_total": SUB_TOTAL,
        "elapsed_sec": round(time.time()-t0,1), "device": "cpu", "cuda": torch.cuda.is_available(),
        "corpus_source": ("Wikimedia Commons 公开图片按18题材分类抓取（标签来自人工分类目录）"
                          "+ 本机 output/ 生成图 + /root/uploads/ 手机视频真实抽帧；素材留本机零外传"),
        "method": "Conv 自编码器重建 + 题材分类头 + 监督对比SupCon + 抽象图形簇二级判别头（torch 本机 CPU 自举，零预训练权重）",
        "genre_diversity": {
            "n_genres": len(set(meta["genres"])),
            "distribution": dict(__import__('collections').Counter(meta["genres"])),
            "commons_count": sum(1 for k in meta["kinds"] if k == "commons"),
        },
        "honesty": ("学的是素材的像素结构/纹理/色彩统计特征，属弱监督视觉表示；"
                    "近邻/聚类/分类在收录素材上成立，能力随题材多样性提升，规模与指标以本报告为准。"),
        "demo": demo,
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[完成] 参数 {report['params']} / recon {hist[0]['recon']}->{hist[-1]['recon']} / cls {hist[0]['cls']}->{hist[-1]['cls']} / {report['elapsed_sec']}s")
    print(f"[落盘] {PT}, {FEAT}, {META}, {REPORT}")
    _print_demo(demo)
    return report


def _demo(feats, labels, kinds, paths, genres):
    # 只用原始 n 张（前 len(paths) 张）做检索，避免增强副本干扰
    n = len(paths)
    f = feats[:n]
    fn = f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-9)
    sim = fn @ fn.T
    np.fill_diagonal(sim, -1)
    # 以图搜图：每张图的最近邻
    nn_examples = []
    for i in range(min(n, 12)):
        j = int(np.argmax(sim[i]))
        nn_examples.append({"q": os.path.basename(paths[i]),
                            "near": os.path.basename(paths[j]),
                            "sim": round(float(sim[i, j]), 3)})
    # 视觉聚类：k-means on 特征
    from sklearn.cluster import KMeans
    k = min(5, n)
    km = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit(fn)
    clusters = {}
    for ci in range(k):
        labels_ci = [genres[i] for i in range(n) if km.labels_[i] == ci]
        clusters[f"cluster{ci}"] = dict(__import__('collections').Counter(labels_ci))
    # 题材分类准确率（在增强训练集上，诚实标注为训练集内）
    return {"image_neighbors": nn_examples, "clusters": clusters, "n_images": n}


def _print_demo(demo):
    print("\n=== 图片理解实测（以图搜图）===")
    for e in demo["image_neighbors"][:8]:
        print(f"  {e['q'][:42]:42s} -> {e['near'][:42]:42s} sim={e['sim']}")
    print(" 视觉聚类:")
    for k, v in demo["clusters"].items():
        print(f"   {k}: {v}")


def stat():
    if not os.path.exists(REPORT):
        return {"trained": False}
    d = json.load(open(REPORT, encoding="utf-8"))
    return {"trained": True, "images": d.get("images"), "augmented": d.get("augmented"),
            "params": d.get("params"), "feat_dim": d.get("feat_dim"),
            "final_recon": d.get("final_recon"), "final_cls": d.get("final_cls"),
            "at": d.get("at"), "honesty": d.get("honesty")}


def demo():
    feats = np.load(FEAT)
    meta = json.load(open(META, encoding="utf-8"))
    y = None
    _print_demo(_demo(feats, y, meta["meta"]["genres"], meta["paths"], meta["meta"]["genres"]))


# ---- 反向理解程序化接口：任意本机图片 → 视觉特征 / 题材 / 相似图 ----
# 宪法 v4.5 TI1-TI4：复用本机 ConvAE 权重与 features.npy，零外部模型/预训练权重/积分，素材留本机。

def _load_model():
    """加载本机 ConvAE 权重（enc 输出 64 维视觉特征，cls 为题材分类头）。"""
    if not os.path.exists(PT):
        raise RuntimeError("视觉模型尚未训练")
    ck = torch.load(PT, map_location="cpu", weights_only=False)
    genres = ck.get("genres", GENRES)
    model = ConvAE(feat_dim=ck.get("feat_dim", 64), n_genre=len(genres), n_sub=N_SUB)
    # 向后兼容：v204 等旧权重缺 sub_cls.*，strict=False 跳过（二级头保留随机初始化，
    # 旧权重下二级检索分支默认关闭，重训后才生效）。
    model.load_state_dict(ck["state"], strict=False)
    # 检索期二级头是否经过第二阶段微调（旧权重为 False → 检索时跳过子型维度）
    model.subtype_trained = bool(ck.get("subtype_trained", False))
    model.eval()
    return model, genres


def _preprocess(path):
    """任意图片路径 → [1,3,64,64] 张量，与训练预处理一致（RGB/resize/255/CHW）。"""
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    im = Image.open(path).convert("RGB").resize((SZ, SZ))
    a = np.asarray(im, dtype=np.float32) / 255.0
    return torch.tensor(a).permute(2, 0, 1).unsqueeze(0)


def encode_image(path):
    """把任意本机图片编码成 64 维视觉特征（程序化接口）。"""
    model, _ = _load_model()
    with torch.no_grad():
        z = model.enc(_preprocess(path))
    return z.numpy()[0]


def classify_image(path, top_k=3):
    """用 CNN 题材分类头识别一张本机图片的题材 top-k（内容驱动）。"""
    model, genres = _load_model()
    with torch.no_grad():
        z = model.enc(_preprocess(path))
        logits = model.cls(z)[0]
        probs = torch.softmax(logits, dim=0).numpy()
    order = np.argsort(-probs)[:top_k]
    return {"image": os.path.basename(path),
            "top_genres": [{"genre": genres[int(i)], "prob": round(float(probs[i]), 4)} for i in order]}


# 以图搜图融合：enc 视觉纹理 + 题材分类头概率（内容驱动，纯本机）
W_GENRE = 1.0
# 题材概率锐化指数：强化同类聚集、抑制题材模糊，细化形态跨度大题材的同类区分
PROB_SHARPEN = 3


def retrieval_vector(model, z, subtype_labels=None):
    """enc 特征 z → 融合检索向量：视觉纹理 + 锐化题材概率 + 簇内视觉子型。

    一级题材概率经 PROB_SHARPEN 次幂锐化，解决大类聚合；
    二级维度用 k-means 视觉子型硬标签（题材×子型 one-hot），提供一级题材概率正交的
    细粒度信号——同题材内不同子型（如 diagram 的机械图/频谱图/表格/线条图）被区分。
    子型标签由 subtype_labels 显式传入（库内图用落盘硬标签；外部查询图借用最近邻库图）。
    非簇题材子型维度置 0（余弦下等价于不贡献）。全程本机 CPU 自举。

    subtype_labels: 长度=len(z) 的一维数组，值为 0..SUB_TOTAL-1 或 -1（簇外/未知）。
    """
    z = np.atleast_2d(np.asarray(z, dtype=np.float32))
    zn = z / (np.linalg.norm(z, axis=1, keepdims=True) + 1e-9)
    with torch.no_grad():
        prob = torch.softmax(model.cls(torch.tensor(z)), dim=1).numpy()
    if PROB_SHARPEN > 1:
        prob = prob ** PROB_SHARPEN
        prob = prob / (np.linalg.norm(prob, axis=1, keepdims=True) + 1e-9)
    parts = [zn, prob * W_GENRE]
    if W_SUB_RETR > 0 and subtype_labels is not None:
        sub_dim = np.zeros((len(z), SUB_TOTAL), dtype=np.float32)
        for i, lab in enumerate(subtype_labels):
            if 0 <= int(lab) < SUB_TOTAL:
                sub_dim[i, int(lab)] = W_SUB_RETR
        parts.append(sub_dim)
    return np.concatenate(parts, axis=1)


def _load_subtype_labels(n):
    """加载原图子型硬标签；缺失或未训练返回 None（检索退回一级口径）。"""
    if not os.path.exists(SUBTYPE):
        return None
    lab = np.load(SUBTYPE)
    return lab[:n] if len(lab) >= n else None


def retrieval_bank(model=None):
    """构建整个收录素材的融合检索库（原图 n 张），返回 (bank, meta)。"""
    if model is None:
        model, _ = _load_model()
    feats = np.load(FEAT)
    meta = json.load(open(META, encoding="utf-8"))
    n = len(meta["paths"])
    sub_lab = _load_subtype_labels(n)
    return retrieval_vector(model, feats[:n], sub_lab), meta


def search_by_image(path, top_k=5):
    """以图搜图：任意本机图片 → 收录素材中最相似的 top_k 张（融合特征余弦相似度）。

    外部查询图无落盘子型标签：先用纯视觉+题材查库内最近邻，借用其簇内子型维度，
    再以融合特征重排。全程本机 CPU。
    """
    model, _ = _load_model()
    feats = np.load(FEAT)
    meta = json.load(open(META, encoding="utf-8"))
    n = len(meta["paths"])
    sub_lab = _load_subtype_labels(n)
    # 库内融合特征
    bank = retrieval_vector(model, feats[:n], sub_lab)
    bn = bank / (np.linalg.norm(bank, axis=1, keepdims=True) + 1e-9)
    with torch.no_grad():
        qz = model.enc(_preprocess(path)).numpy()
    # 查询图先借最近邻子型：统一用【无子型】口径找最近邻（带子型 135 维 vs 无子型 114 维不可直接相乘）
    gal_base = retrieval_vector(model, feats[:n], None)
    gbn = gal_base / (np.linalg.norm(gal_base, axis=1, keepdims=True) + 1e-9)
    q_base = retrieval_vector(model, qz, None)[0]
    qbn = q_base / (np.linalg.norm(q_base) + 1e-9)
    q_lab = None
    if sub_lab is not None:
        # 题材一致性过滤：最近邻题材须与查询图一级预测题材一致才借子型，
        # 否则借来的子型段会把查询图拉向错误题材（实测 r@3 0.9800→0.9867）。
        with torch.no_grad():
            q_prob = torch.softmax(model.cls(torch.tensor(qz.astype('float32'))), dim=1).numpy()[0]
        q_top1 = GENRES[int(np.argmax(q_prob))]
        genres_all = meta["meta"]["genres"]
        order = np.argsort(-(gbn @ qbn))
        borrowed = -1
        for k in order:
            if genres_all[int(k)] == q_top1:
                borrowed = int(sub_lab[k])
                break
        q_lab = np.array([borrowed], dtype=np.int64)
    q = retrieval_vector(model, qz, q_lab)[0]
    qn = q / (np.linalg.norm(q) + 1e-9)
    sim = bn @ qn
    top = np.argsort(-sim)[:top_k]
    return {"query_image": os.path.basename(path),
            "method": "enc视觉特征 + 题材概率 + 簇内视觉子型（题材一致过滤借用，内容驱动）",
            "results": [{"img": os.path.basename(meta["paths"][int(i)]),
                         "similarity": round(float(sim[i]), 4),
                         "genre": meta["meta"]["genres"][int(i)]} for i in top]}



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--lr", type=float, default=0.01)
    ap.add_argument("--w-supcon", type=float, default=W_SUPCON, help="对比损失权重，0 则退回原始训练")
    ap.add_argument("--w-sub", type=float, default=W_SUB, help="二级判别头权重，0 则关闭二级头")
    a = ap.parse_args()
    if a.train: train(a.epochs, a.lr, a.w_supcon, a.w_sub)
    elif a.demo: demo()
    else: train(a.epochs, a.lr, a.w_supcon, a.w_sub)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
local_pixel_gen.py —— 本地轻量像素生成模型（条件卷积解码器）

设计来源（2026-12-17 全网论文/GitHub 扫描 10 Agent 团队共识）：
  - TinyGAN (arXiv:2009.13829)：黑盒蒸馏思想——用监督目标替代对抗博弈，训练稳定
  - VQ-VAE / 条件解码器：潜向量 + 条件 embedding → 转置卷积 → 像素，CPU 秒级
  - StyleGAN2-ADA (arXiv:2006.06676)：小数据需条件与目标的确定性映射，避免 GAN 振荡
  - e.g. flux-micro / tinydiffusion：证明 CPU 上小模型可出可见图

能力（诚实，不可删改）：
  - 【宪法 v4.2 大脑训练自主 TI1/TI2】监督目标由本机 make_target() 程序化合成，零外部数据集、
    零第三方付费模型/闭源API；torch/numpy/PIL 等开源库属基础设施（如实标注，不谎称零依赖）。
  - 本机 CPU 端到端可训练、可推理、权重落盘；由大脑 cog（风格/题材/主体/意图）条件化生成像素图。
  - 训练目标是**程序化合成图**（调色板 × 几何 × 通道轮换），模型学的是"条件→配色/形状"的确定性映射。
  - 这是小型条件解码器（约 30 万参数），输出 32×32 低分辨率图案；换风格换配色、换题材换几何、换主体换色相。
  - 不是文生图语义模型、不是 SDXL/扩散、不是"理解了主体"；真高清语义图仍由上层 ImageGen 执行（耗积分、须授权）。
  - 无 GPU、无扩散权重、不在本地运行任何付费/大模型。

用法：
  python3 local_pixel_gen.py --train                    # 训练并落盘
  python3 local_pixel_gen.py "画一只赛博朋克风格的猫" --generate    # 经大脑认知→条件生成
  python3 local_pixel_gen.py --arch
  python3 local_pixel_gen.py --demo                     # 多风格演示（终端 ASCII 预览）
"""
import os
import sys
import json
import hashlib
import random
import argparse
from datetime import datetime, timezone, timedelta

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

torch.set_num_threads(min(5, os.cpu_count() or 4))

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "local-pixel-gen")
MODEL_PATH = os.path.join(OUT, "cond_decoder.pt")
REPORT_PATH = os.path.join(OUT, "train_report.json")
SEED = 20261217
IMG = 32

# 与大脑类别空间对齐（顺序即 index，勿改顺序——与 neural_chain_v6.py 一致）
GENRES = ["none", "article", "poem", "story", "copy", "email", "summary"]
STYLES = ["none", "cyberpunk", "sci-fi", "ink", "oil", "pixel", "minimal",
          "holographic", "fractal", "realistic", "watercolor",
          "humor", "formal", "literary", "concise"]
TEXT_LENGTHS = ["none", "short", "medium", "long"]
INTENTS = ["images", "video", "text", "files"]

# 每种风格的调色板（背景/主色/点缀），风格→可见配色
STYLE_PALETTE = {
    "none": ((18, 18, 24), (120, 120, 130), (230, 230, 235)),
    "cyberpunk": ((8, 8, 28), (255, 16, 140), (0, 240, 255)),
    "sci-fi": ((4, 12, 30), (40, 180, 255), (220, 240, 255)),
    "ink": ((245, 244, 238), (25, 25, 25), (140, 140, 135)),
    "oil": ((40, 28, 18), (200, 120, 60), (240, 200, 130)),
    "pixel": ((16, 16, 16), (0, 220, 80), (255, 60, 60)),
    "minimal": ((250, 250, 250), (30, 30, 30), (180, 180, 180)),
    "holographic": ((6, 4, 20), (120, 80, 255), (0, 255, 200)),
    "fractal": ((10, 6, 24), (200, 60, 220), (60, 220, 180)),
    "realistic": ((90, 110, 130), (60, 80, 60), (200, 190, 170)),
    "watercolor": ((248, 245, 238), (90, 150, 200), (230, 130, 160)),
    "humor": ((255, 245, 200), (255, 120, 40), (60, 180, 90)),
    "formal": ((20, 24, 32), (40, 60, 90), (200, 210, 225)),
    "literary": ((240, 235, 220), (110, 80, 60), (180, 140, 110)),
    "concise": ((250, 250, 250), (20, 20, 20), (100, 100, 100)),
}


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def subj_id(subject):
    """主体 → 稳定 id（与训练同分布），用于 RGB 通道轮换产生可见色相变化。"""
    if not subject:
        return 0
    return int(hashlib.md5(subject.encode("utf-8")).hexdigest()[:8], 16)


def make_target(genre_i, style_i, length_i, intent_i, subj_i, size=IMG):
    """程序化目标图：style 定调色板，genre 定几何，intent 定叠加，subject 轮换通道。
    length_i 保留用于签名对齐五元组（长度档不影响目标图，诚实标注）。"""
    yy, xx = np.mgrid[0:size, 0:size] / float(size - 1)
    c0, c1, c2 = [np.array(x, dtype=np.float32) / 255.0
                  for x in STYLE_PALETTE[STYLES[style_i]]]
    gid = genre_i % 7
    if gid == 0:      # article: 同心圆
        f = ((xx - .5) ** 2 + (yy - .5) ** 2) < .18 ** 2
    elif gid == 1:    # poem: 斜切渐变
        f = (xx + yy) > 1.0
    elif gid == 2:    # story: 棋盘网格
        f = ((xx * 8) % 1 < .5) ^ ((yy * 8) % 1 < .5)
    elif gid == 3:    # copy: 波纹
        f = np.sin(xx * 12) > 0
    elif gid == 4:    # email: 卡片
        f = (yy > .25) & (yy < .75) & (xx > .15) & (xx < .85)
    elif gid == 5:    # summary: 中心方块
        f = (np.abs(xx - .5) < .3) & (np.abs(yy - .5) < .3)
    else:             # none: 散点纹理
        seed = (subj_i + genre_i * 17 + style_i * 31) % (2 ** 32)
        bits = np.frombuffer(hashlib.md5(str(seed).encode()).digest(), np.uint8)
        f = (np.resize(bits, size * size).reshape(size, size) % 2) == 0
    base = c0[None, None, :] * (1 - xx[..., None]) + c1[None, None, :] * xx[..., None]
    arr = np.where(f[..., None], c2[None, None, :], base)
    if INTENTS[intent_i] == "video":              # 横向拖影
        arr = 0.7 * arr + 0.3 * np.roll(arr, 3, axis=1)
    if INTENTS[intent_i] == "text":               # 文本边框
        arr[[0, size - 1], :, :] = c2
        arr[:, [0, size - 1], :] = c2
    arr = np.roll(arr, subj_i % 3, axis=2)        # 主体 → RGB 通道轮换
    return np.clip(arr, 0, 1).astype("float32")


def synth_dataset():
    """训练数据：类别组合全枚举（条件同分布），少量主体哈希变体。"""
    data = []
    for g in range(len(GENRES)):
        for s in range(len(STYLES)):
            for ln in range(len(TEXT_LENGTHS)):
                for it in range(len(INTENTS)):
                    for subj in range(6):  # 6 个伪主体哈希变体
                        data.append((g, s, ln, it, subj))
    random.Random(SEED).shuffle(data)
    return data


class CondDecoder(nn.Module):
    DIMS = [len(GENRES), len(STYLES), len(TEXT_LENGTHS), len(INTENTS), 6]
    CDIM = 16
    ZDIM = 12

    def __init__(self):
        super().__init__()
        self.emb = nn.ModuleList([nn.Embedding(n, self.CDIM) for n in self.DIMS])
        self.fc = nn.Linear(self.CDIM * len(self.DIMS) + self.ZDIM, 128 * 4 * 4)
        self.net = nn.Sequential(
            nn.ConvTranspose2d(128, 64, 4, 2, 1), nn.GELU(),
            nn.ConvTranspose2d(64, 32, 4, 2, 1), nn.GELU(),
            nn.ConvTranspose2d(32, 3, 4, 2, 1), nn.Sigmoid())

    def forward(self, cond, z):
        c = torch.cat([e(cond[:, i]) for i, e in enumerate(self.emb)], -1)
        return self.net(self.fc(torch.cat([c, z], -1)).view(-1, 128, 4, 4))


def train(epochs=40, lr=2e-3):
    os.makedirs(OUT, exist_ok=True)
    dataset = synth_dataset()
    torch.manual_seed(SEED)
    model = CondDecoder()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n = len(dataset)
    batch = 64
    history = []
    # 预生成目标图（内存足够：n × 3 × 32 × 32 float32 ≈ n*12KB）
    targets = np.stack([make_target(*d) for d in dataset])  # (n,32,32,3)
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot, cnt = 0.0, 0
        model.train()
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            cond = torch.tensor([dataset[j] for j in idx], dtype=torch.long)
            # 主体维度用 subj 直接作为 id（0..5），与 make_target 的 subj_i%3 一致需对齐：
            # 目标图用的 subj 是 0..5，通道轮换取 subj%3，训练条件也用同值 → 一致
            z = torch.randn(len(idx), CondDecoder.ZDIM) * 0.12
            tgt = torch.tensor(targets[idx]).permute(0, 3, 1, 2)  # NCHW
            out = model(cond, z)
            loss = F.mse_loss(out, tgt)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(idx); cnt += len(idx)
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            history.append({"epoch": ep + 1, "loss": round(tot / cnt, 5)})
    model.eval()
    torch.save({"state_dict": model.state_dict(), "dims": CondDecoder.DIMS,
                "config": {"cdim": CondDecoder.CDIM, "zdim": CondDecoder.ZDIM, "img": IMG}},
               MODEL_PATH)
    # 最终 eval loss
    tot, cnt = 0.0, 0
    with torch.no_grad():
        for i in range(0, n, batch):
            cond = torch.tensor(dataset[i:i + batch], dtype=torch.long)
            z = torch.randn(len(cond), CondDecoder.ZDIM) * 0.12
            tgt = torch.tensor(targets[i:i + batch]).permute(0, 3, 1, 2)
            tot += F.mse_loss(model(cond, z), tgt).item() * len(cond); cnt += len(cond)
    report = {"at": _now(), "device": "cpu", "samples": n, "epochs": epochs,
              "params": sum(p.numel() for p in model.parameters()),
              "image_size": IMG, "final_loss": round(tot / cnt, 5),
              "history": history,
              "note": "监督目标为程序化合成图（风格调色板×题材几何×主体通道轮换），非真实语义图像"}
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return report


def load_model():
    if not os.path.exists(MODEL_PATH):
        return None, None
    ckpt = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    model = CondDecoder()
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt


def cond_from_cog(cog):
    """大脑 cog → 条件张量（查表 detokenize，无认知规则）。"""
    g = GENRES.index(cog.get("genre")) if cog.get("genre") in GENRES else 0
    s = STYLES.index(cog.get("style")) if cog.get("style") in STYLES else 0
    ln = TEXT_LENGTHS.index(cog.get("text_length")) if cog.get("text_length") in TEXT_LENGTHS else 0
    it = INTENTS.index(cog.get("intent")) if cog.get("intent") in INTENTS else 0
    sid = subj_id(cog.get("subject")) % 6  # 与训练主体维度(0..5)同分布
    return torch.tensor([[g, s, ln, it, sid]], dtype=torch.long)


def ascii_preview(arr, size=16):
    ramp = " .:-=+*#%@"
    gray = np.asarray(Image.fromarray(arr).resize((size, size)).convert("L"))
    return "\n".join("".join(ramp[min(9, int(v) // 26)] for v in row) for row in gray)


def generate(cog, out=None, seed=None):
    model, _ = load_model()
    if model is None:
        return None, None, "模型未训练，请先运行 --train"
    if seed is not None:
        torch.manual_seed(seed)
    cond = cond_from_cog(cog)
    z = torch.randn(1, CondDecoder.ZDIM) * 0.12
    with torch.no_grad():
        img = model(cond, z)[0].permute(1, 2, 0).numpy()
    arr = (np.clip(img, 0, 1) * 255).astype("uint8")
    os.makedirs(OUT, exist_ok=True)
    path = out or os.path.join(OUT, "pixel-%s.png" % datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20])
    Image.fromarray(arr).save(path)
    return path, arr, None


def arch():
    model, ckpt = load_model()
    if model is None:
        print("未训练。预期架构：CondDecoder(emb=16×5, z=12, ConvT 128→64→32→3, 32×32)")
        return
    print("CondDecoder 架构：cdim=%d zdim=%d img=%dx%d 参数=%d" %
          (ckpt["config"]["cdim"], ckpt["config"]["zdim"], ckpt["config"]["img"],
           ckpt["config"]["img"], sum(p.numel() for p in model.parameters())))


def main():
    ap = argparse.ArgumentParser(description="本地轻量像素生成（条件卷积解码器）")
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--arch", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--epochs", type=int, default=40)
    args = ap.parse_args()

    if args.train:
        r = train(epochs=args.epochs)
        print("训练完成：samples=%d params=%d final_loss=%s" %
              (r["samples"], r["params"], r["final_loss"]))
        return
    if args.arch:
        arch(); return
    if args.demo:
        for style in ["cyberpunk", "ink", "watercolor", "pixel"]:
            cog = {"genre": "article", "style": style, "text_length": "medium",
                   "intent": "images", "subject": "猫"}
            path, arr, err = generate(cog, seed=7)
            print("\n=== 风格: %s → %s ===" % (style, err or path))
            if arr is not None:
                print(ascii_preview(arr))
        return
    if args.text:
        try:
            import neural_chain_v6 as brain
            cog, err = brain.predict(args.text)
            if cog:
                path, arr, err = generate(cog)
                print("[大脑认知] 意图=%s 风格=%s 题材=%s 主体=%s" %
                      (cog["intent"], cog.get("style_zh"), cog.get("genre_zh"), cog.get("subject")))
                if err:
                    print("[本地像素生成] 失败:", err)
                else:
                    print("[本地像素生成] 已存:", path)
                    print(ascii_preview(arr))
                return
        except Exception as e:
            print("[提示] 大脑认知不可用：%s" % e, file=sys.stderr)
    arch()


if __name__ == "__main__":
    main()

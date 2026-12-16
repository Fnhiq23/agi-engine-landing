#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""纯本地多模态生成器（对话驱动 / 零外部算力 / 零外部模型 / 零网络）。

只用本机已装库：numpy、Pillow、matplotlib、openpyxl、reportlab，以及 ffmpeg。
不访问网络、不调用任何 LLM/扩散模型/在线 API。所有"生成"都是确定性程序化合成。

能力：
  A) 生成多种格式文件：md / csv / json / yaml / txt / svg / html / pdf
  B) 一次性生成 4 张图（程序化）：分形 / 波形频谱 / 关系网络 / 品牌渐变
  C) 一次性生成 10 秒视频（ffmpeg + 程序化帧，24fps×10s=240帧）

诚实边界：
  图与视频是算法合成（几何/分形/数据可视化/动态图形），不是语义级文生图或 AI 视频；
  不调用外部模型是硬约束，本脚本严格遵守。内容主题为可核验的确定性数据。

用法：
  python3 generate.py                 # 全部生成到 output/
  python3 generate.py --outdir DIR    # 指定输出目录
  python3 generate.py --only files|images|video
"""
import argparse
import csv
import json
import math
import os
import random
import struct
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261217
random.seed(SEED)
np.random.seed(SEED)

TOPIC = "零度智链 · 本地生成演示"
PALETTE = ["#0b1d3a", "#123a6b", "#1f6fb2", "#39a0e0", "#7fd4ff", "#e8f6ff"]


def now():
    return datetime.now(TZ)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


# ---------------------------------------------------------------- 文件类
def gen_files(out):
    made = []
    stamp = now().isoformat(timespec="seconds")

    # 1) Markdown
    md = (
        f"# {TOPIC}\n\n"
        f"> 生成时间：{stamp} · 纯本地程序化生成，未调用外部算力/模型/网络。\n\n"
        "## 说明\n\n"
        "本目录全部内容由 `generate.py` 在本机合成。图像与视频为算法产物，"
        "非语义级文生图/AI 视频。数据为可复现的确定性样本（seed=20261217）。\n\n"
        "## 清单\n\n"
        "| 类别 | 产物 | 格式 |\n|---|---|---|\n"
        "| 文件 | report / data / manifest / config / notes / diagram / card | md,csv,json,yaml,txt,svg,html,pdf |\n"
        "| 图像 | fractal / waveform / network / gradient | png ×4 |\n"
        "| 视频 | showcase | mp4 (10s) |\n"
    )
    made.append(write(os.path.join(out, "report.md"), md))

    # 2) CSV
    rows = [["step", "edges", "nodes", "probe_rate", "converged"]]
    steps = 0
    edges = 0
    for i in range(12):
        steps += 25
        edges = min(31, edges + random.randint(5, 12))
        rate = round(0.6 + 0.4 * (edges / 31), 4)
        rows.append([steps, edges, edges * 2, rate, "true" if edges >= 31 else "false"])
    p = os.path.join(out, "data.csv")
    os.makedirs(out, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    made.append(p)

    # 3) JSON
    manifest = {
        "topic": TOPIC,
        "generated_at": stamp,
        "seed": SEED,
        "policy": {
            "external_compute": False,
            "external_model": False,
            "network": False,
            "image_route": "procedural-deterministic",
        },
        "files": ["report.md", "data.csv", "manifest.json", "config.yaml",
                  "notes.txt", "diagram.svg", "card.html", "report.pdf"],
        "images": ["01-fractal.png", "02-waveform.png", "03-network.png", "04-gradient.png"],
        "video": {"file": "showcase-10s.mp4", "seconds": 10, "fps": 24, "frames": 240},
    }
    made.append(write(os.path.join(out, "manifest.json"),
                      json.dumps(manifest, ensure_ascii=False, indent=2)))

    # 4) YAML
    yaml_text = (
        f"# {TOPIC}\n"
        f"generated_at: {stamp}\n"
        "seed: 20261217\n"
        "policy:\n"
        "  external_compute: false\n"
        "  external_model: false\n"
        "  network: false\n"
        "generator:\n"
        "  image_route: procedural-deterministic\n"
        "  video:\n"
        "    fps: 24\n"
        "    seconds: 10\n"
        "    resolution: [640, 360]\n"
    )
    made.append(write(os.path.join(out, "config.yaml"), yaml_text))

    # 5) TXT
    txt = (
        f"{TOPIC}\n"
        f"生成时间: {stamp}\n"
        "本文件与同目录全部产物均由本机程序化生成。\n"
        "未调用外部算力、外部模型或任何网络请求。\n"
        "图像/视频为确定性算法合成，非 AI 语义生成。\n"
    )
    made.append(write(os.path.join(out, "notes.txt"), txt))

    # 6) SVG
    circles = "\n".join(
        f'  <circle cx="{100+i*62}" cy="{120+int(40*math.sin(i))}" r="{8+i*2}" fill="{PALETTE[i%len(PALETTE)]}"/>'
        for i in range(8)
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="240" viewBox="0 0 640 240">\n'
        f'  <rect width="640" height="240" fill="{PALETTE[0]}"/>\n'
        f'{circles}\n'
        f'  <text x="24" y="210" fill="#e8f6ff" font-size="22" font-family="sans-serif">{TOPIC}</text>\n'
        '</svg>\n'
    )
    made.append(write(os.path.join(out, "diagram.svg"), svg))

    # 7) HTML
    html = (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{TOPIC}</title><style>'
        'body{margin:0;background:#0b1d3a;color:#e8f6ff;font-family:system-ui,sans-serif;padding:40px}'
        '.card{border:1px solid #1f6fb2;border-radius:16px;padding:28px;max-width:760px}'
        'h1{color:#7fd4ff}code{color:#39a0e0}'
        '</style></head><body><div class="card">'
        f'<h1>{TOPIC}</h1><p>生成时间：<code>{stamp}</code></p>'
        '<p>本页与同目录产物均为纯本地程序化生成，未调用外部算力/模型/网络。</p>'
        '<p>图像与视频为确定性算法合成，非语义级文生图/AI 视频。</p>'
        '</div></body></html>'
    )
    made.append(write(os.path.join(out, "card.html"), html))

    # 8) PDF（英文内容，避免缺中文字体的乱码）
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as pdfcanvas
        p = os.path.join(out, "report.pdf")
        c = pdfcanvas.Canvas(p, pagesize=A4)
        c.setFillColorRGB(0.04, 0.11, 0.23)
        c.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        c.setFillColorRGB(0.5, 0.83, 1.0)
        c.setFont("Helvetica-Bold", 22)
        c.drawString(60, 760, "Local Procedural Generation")
        c.setFont("Helvetica", 12)
        c.drawString(60, 730, "Zero external compute / model / network")
        c.drawString(60, 710, "Seed: 20261217  |  Generated: %s" % stamp)
        y = 670
        for line in [
            "All artifacts in this folder are synthesized locally.",
            "Images and video are deterministic algorithmic outputs,",
            "NOT semantic text-to-image or AI-generated video.",
            "Formats: md csv json yaml txt svg html pdf png mp4.",
        ]:
            c.drawString(60, y, line)
            y -= 22
        c.showPage()
        c.save()
        made.append(p)
    except Exception as e:
        print("[WARN] PDF skipped:", e)

    return made


# ---------------------------------------------------------------- 图像类
def img_fractal(size=(960, 960)):
    """Julia 集分形，纯 numpy 迭代。"""
    w, h = size
    x = np.linspace(-1.6, 1.6, w)
    y = np.linspace(-1.6, 1.6, h)
    X, Y = np.meshgrid(x, y)
    Z = X + 1j * Y
    C = complex(-0.7, 0.27015)
    out = np.zeros((h, w), dtype=np.float32)
    mask = np.ones((h, w), dtype=bool)
    for i in range(60):
        Z = np.where(mask, Z * Z + C, Z)
        escaped = (np.abs(Z) > 2) & mask
        out[escaped] = i
        mask &= ~escaped
    t = out / 60.0
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = np.clip(255 * (1 - t) ** 2, 0, 255).astype(np.uint8)
    arr[..., 1] = np.clip(255 * (1 - t) * 0.6, 0, 255).astype(np.uint8)
    arr[..., 2] = np.clip(255 * (0.4 + 0.6 * t), 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def img_waveform(size=(960, 540)):
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = 11
    arr[..., 1] = 29
    arr[..., 2] = 58
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    xs = np.linspace(0, w, 400)
    for k, (freq, amp, color, phase) in enumerate([
        (0.02, 120, (57, 160, 224), 0.0),
        (0.035, 80, (127, 212, 255), 1.1),
        (0.011, 150, (31, 111, 178), 2.3),
    ]):
        pts = [(int(x), int(h / 2 + amp * math.sin(freq * x + phase))) for x in xs]
        d.line(pts, fill=color, width=3)
    for x in range(0, w, 80):
        d.line([(x, 0), (x, h)], fill=(20, 55, 100), width=1)
    return img


def img_network(size=(960, 540)):
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = 9
    arr[..., 1] = 24
    arr[..., 2] = 48
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(SEED)
    n = 34
    pts = [(int(rng.integers(40, w - 40)), int(rng.integers(40, h - 40))) for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < 0.09:
                d.line([pts[i], pts[j]], fill=(31, 111, 178), width=1)
    for i, (x, y) in enumerate(pts):
        r = 5 + (i % 4) * 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=(127, 212, 255))
    return img


def img_gradient(size=(960, 540)):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    t = (xx / w * 0.6 + yy / h * 0.4)
    wave = 0.5 + 0.5 * np.sin((xx / w) * 6.0 + (yy / h) * 3.0)
    r = np.clip(11 + 120 * t, 0, 255)
    g = np.clip(29 + 180 * (t * 0.6 + wave * 0.4), 0, 255)
    b = np.clip(58 + 200 * (1 - t), 0, 255)
    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    return Image.fromarray(arr)


def gen_images(out):
    img_dir = os.path.join(out, "images")
    os.makedirs(img_dir, exist_ok=True)
    makers = [
        ("01-fractal.png", img_fractal),
        ("02-waveform.png", img_waveform),
        ("03-network.png", img_network),
        ("04-gradient.png", img_gradient),
    ]
    made = []
    for name, fn in makers:
        p = os.path.join(img_dir, name)
        fn().save(p, "PNG")
        made.append(p)
    return made


# ---------------------------------------------------------------- 视频类
def gen_video(out, seconds=10, fps=24, size=(640, 360)):
    """ffmpeg rawvideo 管道，程序化帧，10 秒。"""
    path = os.path.join(out, "showcase-10s.mp4")
    w, h = size
    frames = seconds * fps

    # 预计算背景渐变
    yy, xx = np.mgrid[0:h, 0:w]
    t = (xx / w * 0.5 + yy / h * 0.5)
    bg = np.stack([
        np.clip(8 + 20 * t, 0, 255),
        np.clip(20 + 40 * t, 0, 255),
        np.clip(40 + 80 * t, 0, 255),
    ], axis=-1).astype(np.uint8)

    rng = np.random.default_rng(SEED)
    n = 22
    nodes = [(float(rng.integers(30, w - 30)), float(rng.integers(30, h - 30))) for _ in range(n)]
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < 0.11:
                edges.append((i, j))

    # 编码器自适应：本机 ffmpeg 常不含 libx264，优先 libopenh264，回退 mpeg4。
    def pick_encoder():
        r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                           capture_output=True, text=True)
        enc = r.stdout + r.stderr
        if "libx264" in enc:
            return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]
        if "libopenh264" in enc:
            return ["-c:v", "libopenh264", "-b:v", "1500k"]
        return ["-c:v", "mpeg4", "-q:v", "5"]
    vcodec = pick_encoder()
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
        "-i", "-", "-an",
    ] + vcodec + [
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(frames):
            img = Image.fromarray(bg.copy())
            d = ImageDraw.Draw(img)
            phase = 2 * math.pi * f / frames
            # 传播脉冲的边
            for idx, (i, j) in enumerate(edges):
                x1, y1 = nodes[i]
                x2, y2 = nodes[j]
                p = (phase * 2 + idx * 0.37) % 1.0
                px, py = x1 + (x2 - x1) * p, y1 + (y2 - y1) * p
                glow = int(90 + 120 * (0.5 + 0.5 * math.sin(phase * 3 + idx)))
                d.line([(x1, y1), (x2, y2)], fill=(31, 90, 150), width=1)
                d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(glow, 200, 255))
            # 呼吸节点
            for idx, (x, y) in enumerate(nodes):
                r = 3 + int(2 * (0.5 + 0.5 * math.sin(phase * 4 + idx)))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(127, 212, 255))
            # 进度条
            d.rectangle([0, h - 4, int(w * f / frames), h - 1], fill=(57, 160, 224))
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError("ffmpeg failed: " + err[-500:])
    except Exception as e:
        try:
            proc.stdin.close()
        except Exception:
            pass
        err = ""
        try:
            err = proc.stderr.read().decode("utf-8", "replace")[-500:]
        except Exception:
            pass
        proc.kill()
        raise RuntimeError("ffmpeg pipe failed: %s | %s" % (e, err)) from e
    return path, frames


def probe_video(path):
    """用 ffprobe 核验时长。"""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=30,
        )
        return float(r.stdout.strip())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=os.path.join(HERE, "output"))
    ap.add_argument("--only", choices=["files", "images", "video", "all"], default="all")
    args = ap.parse_args()
    out = os.path.abspath(args.outdir)
    os.makedirs(out, exist_ok=True)

    print("=== 纯本地多模态生成（零外部算力/模型/网络）===")
    print("输出目录:", out)

    if args.only in ("files", "all"):
        made = gen_files(out)
        print("[文件] 生成 %d 个: %s" % (len(made), ", ".join(os.path.basename(p) for p in made)))

    if args.only in ("images", "all"):
        made = gen_images(out)
        print("[图像] 生成 %d 张: %s" % (len(made), ", ".join(os.path.basename(p) for p in made)))

    if args.only in ("video", "all"):
        path, frames = gen_video(out)
        dur = probe_video(path)
        print("[视频] %s | %d 帧 | 时长 %s 秒" % (os.path.basename(path), frames, dur))
        if dur is None or abs(dur - 10.0) > 0.5:
            print("[WARN] 视频时长异常，预期 10 秒，实测 %s" % dur)

    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())

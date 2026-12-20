#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""neural_core.py —— 神经网络大脑多模态编排核心（v259）。

把项目已有的三个"真实训练、可推理"的神经资产串成一条端到端链路：
  语音/文本 → nn_brain.CognitiveNet(语义理解→认知向量 cog)
            → local_pixel_gen.CondDecoder(cog→图片)
            → cog 驱动的视频帧管道(图片+语义动画→mp4)

这是"本体神经网络大脑模型"的统一编排层：语义理解由 Transformer 认知网络承担，
图像由条件生成器承担，视频由 ffmpeg 帧管道承担，全部本机 CPU/零外部模型/零积分。

诚实边界（A4，不可删改）：
  - "语义理解"是本项目自造语料训练的小型认知网络（3 类意图 + 风格分类），
    属分布式表示与受控路由，不是人类级语义理解、不是 AGI、不是通用大模型。
  - 图像是条件生成器的程序化合成图（32×32 放大），不是照片级文生图；
    视频是把生成图 + 语义驱动的动画编码成 mp4，不是世界模型/视频预测。
  - 语音转文字由浏览器 Web Speech API / 调用方传入文本完成，本项目不训练 ASR；
    这是本机可用的系统能力，零外部付费模型、零积分。

用法：
  python3 neural_core.py --text "生成一张赛博朋克风格的猫" --image --video
  python3 neural_core.py --demo
  python3 neural_core.py --stat
"""
import os, sys, re, json, time, math, hashlib, argparse, subprocess, datetime
from collections import Counter

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "output", "neural-core")
REPORT_PATH = os.path.join(OUT, "neural_core_report.json")
VERSION = "v259"
SCHEMA = "neural_core/1"
SEED = 20261220
TZ = datetime.timezone(datetime.timedelta(hours=8))


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


# ---------------- 1. 语义理解：nn_brain 认知网络 ----------------
def understand(text):
    """语音转写文本 → 神经网络认知向量 cog（意图/风格/主体 + 置信度）。

    认知网络给了意图/风格分类；对用户在语音里明确说出的风格词（赛博朋克/水墨等），
    用轻量关键词兜底校正 style——这是确定性规则，不改模型、不冒充模型能力。
    """
    import nn_brain as nb
    cog, err = nb.predict(text)
    if err:
        raise RuntimeError("语义理解失败: %s" % err)
    # 显式风格词兜底：小网络对 3 词风格分类有漏检，用户明说时直接采用
    import local_pixel_gen as pg
    for zh, style in (nb.STYLE_ZH.items() if hasattr(nb, "STYLE_ZH") else []):
        if zh in text and style in pg.STYLES:
            cog["style"] = style
            cog["style_zh"] = zh
            cog["style_source"] = "keyword-override"
            break
    return cog


# ---------------- 2. 图片生成：cog → 条件生成器 ----------------
def _map_cog_to_pixel(cog):
    """把 nn_brain 的 cog 字段适配到 local_pixel_gen.cond_from_cog 所需字段。"""
    import local_pixel_gen as pg
    # nn_brain.intent ∈ {images,video,files}；pixel_gen.intent 含 images/video/text/files
    intent = cog.get("intent", "images")
    if intent not in pg.INTENTS:
        intent = "images"
    style = cog.get("style", "none")
    if style not in pg.STYLES:
        style = "none"
    return {
        "genre": "none",
        "style": style,
        "text_length": "medium",
        "intent": intent,
        "subject": cog.get("subject") or "abstract",
    }


def generate_image(cog, seed=None):
    """认知向量 → 条件生成图片（真实 CondDecoder 推理），返回 (path, arr)。"""
    import local_pixel_gen as pg
    pcog = _map_cog_to_pixel(cog)
    path, arr, err = pg.generate(pcog, seed=seed)
    if err:
        raise RuntimeError("图片生成失败: %s" % err)
    return path, arr


# ---------------- 3. 视频生成：cog + 图片 → mp4 ----------------
def _pick_encoder():
    r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    enc = r.stdout + r.stderr
    if "libx264" in enc:
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]
    if "libopenh264" in enc:
        return ["-c:v", "libopenh264", "-b:v", "1500k"]
    return ["-c:v", "mpeg4", "-q:v", "5"]


def generate_video(cog, img_arr, seconds=4, fps=20, size=(640, 360), path=None):
    """把认知向量 + 生成图编码成语义动画视频（ffmpeg rawvideo 管道）。

    - 背景：用生成图的颜色统计灌入渐变（图的语义配色驱动视频色调）。
    - 前景：语义关键词哈希决定节点/脉冲的相位与布局（受 cog 驱动，非纯随机）。
    - 编码器自适应，零外部模型。
    """
    w, h = size
    frames = seconds * fps
    path = path or os.path.join(OUT, "neural-%s.mp4" % datetime.datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20])
    os.makedirs(OUT, exist_ok=True)

    # 从生成图提取主色调（语义条件的可视化延续）
    small = np.asarray(Image.fromarray(img_arr).resize((32, 32))).astype(np.float64) / 255.0
    mean_rgb = small.reshape(-1, 3).mean(axis=0)
    base = np.clip(mean_rgb * 255, 0, 255).astype(np.uint8)

    # 背景渐变：混合生成图主色与深色底
    yy, xx = np.mgrid[0:h, 0:w]
    t = (xx / w * 0.6 + yy / h * 0.4)[..., None]
    bg = np.clip(base[None, None, :] * (0.25 + 0.75 * t) + 12 * (1 - t), 0, 255).astype(np.uint8)

    # 语义哈希驱动布局（同一 cog 得同一视频结构，可复现）
    seed_str = (cog.get("prompt") or "") + "|" + (cog.get("style") or "") + "|" + (cog.get("intent") or "")
    hsh = int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(hsh)
    n = 18
    nodes = [(float(rng.integers(30, w - 30)), float(rng.integers(30, h - 30))) for _ in range(n)]
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < 0.12]
    accent = tuple(int(x) for x in np.clip(base * 1.3 + 40, 0, 255).astype(int))

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-an"] + _pick_encoder() + [
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(frames):
            img = Image.fromarray(bg.copy())
            d = ImageDraw.Draw(img)
            phase = 2 * math.pi * f / max(1, frames - 1)
            for idx, (i, j) in enumerate(edges):
                x1, y1 = nodes[i]; x2, y2 = nodes[j]
                p = (phase * 2 + idx * 0.37) % 1.0
                px, py = x1 + (x2 - x1) * p, y1 + (y2 - y1) * p
                glow = int(90 + 120 * (0.5 + 0.5 * math.sin(phase * 3 + idx)))
                d.line([(x1, y1), (x2, y2)], fill=tuple(int(x * 0.6) for x in accent), width=1)
                d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(glow, *accent[1:]))
            for idx, (x, y) in enumerate(nodes):
                r = 3 + int(2 * (0.5 + 0.5 * math.sin(phase * 4 + idx)))
                d.ellipse([x - r, y - r, x + r, y + r], fill=accent)
            # 进度条
            d.rectangle([0, h - 4, int(w * f / max(1, frames - 1)), h - 1], fill=accent)
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed: " + err[-400:])
    except Exception as e:
        try: proc.stdin.close()
        except Exception: pass
        proc.kill()
        raise RuntimeError("ffmpeg pipe failed: %s" % e) from e
    return path, frames


# ---------------- 4. 端到端编排 ----------------
def run(text, with_image=True, with_video=True, seed=None, video_seconds=4):
    """语音转写文本 → 语义理解 → 图片 → 视频，一次跑通。"""
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    cog = understand(text)
    result = {
        "schema": SCHEMA, "version": VERSION, "at": _now(),
        "input": text, "cog": cog, "image": None, "video": None,
    }
    img_arr = None
    if with_image:
        path, arr = generate_image(cog, seed=seed)
        img_arr = arr
        result["image"] = {
            "path": os.path.relpath(path, HERE),
            "size": list(arr.shape[:2]),
            "ascii": _ascii(arr),
        }
    if with_video and img_arr is not None:
        vpath, frames = generate_video(cog, img_arr, seconds=video_seconds)
        result["video"] = {
            "path": os.path.relpath(vpath, HERE),
            "frames": frames, "seconds": video_seconds,
        }
    result["elapsed_sec"] = round(time.time() - t0, 2)
    result["honesty"] = ("语义理解=自造语料训练的小型认知网络(3意图+风格分类),非人类级语义/AGI/通用大模型; "
                         "图片=条件生成器程序化合成(32x32放大),非照片级文生图; "
                         "视频=生成图+语义动画经ffmpeg编码,非世界模型/视频预测; "
                         "语音转文字由浏览器Web Speech API/调用方传入,本项目不训练ASR; 零外部模型/零积分。")
    return result


def _ascii(arr, size=16):
    ramp = " .:-=+*#%@"
    gray = np.asarray(Image.fromarray(arr).resize((size, size)).convert("L"))
    return "\n".join("".join(ramp[min(9, int(v) // 26)] for v in row) for row in gray)


def stat():
    rows = []
    if os.path.isdir(OUT):
        for f in sorted(os.listdir(OUT)):
            p = os.path.join(OUT, f)
            if os.path.isfile(p):
                rows.append({"file": f, "bytes": os.path.getsize(p)})
    return {"version": VERSION, "schema": SCHEMA, "outputs": rows,
            "note": "端到端神经大脑编排：语义→图片→视频；诚实边界见 run().honesty"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="语音转写后的文本")
    ap.add_argument("--image", action="store_true")
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--seconds", type=int, default=4)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--stat", action="store_true")
    a = ap.parse_args()
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return
    if a.demo or a.text:
        text = a.text or "生成一张赛博朋克风格的猫，做成视频"
        r = run(text, with_image=a.image or a.demo, with_video=a.video or a.demo,
                seed=a.seed, video_seconds=a.seconds)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()

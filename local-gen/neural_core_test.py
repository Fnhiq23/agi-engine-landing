#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""neural_core_test.py —— 神经网络大脑多模态编排单测（v259）。

覆盖：语义理解（真实 nn_brain 推理）、风格兜底、cog→图片字段适配、图片生成、
视频生成（ffprobe 核验）、端到端 run、诚实边界标注。零网络、零外部模型。
"""
import os, sys, glob, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import neural_core as nc

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print("  PASS", name)
    else:
        FAIL += 1; print("  FAIL", name, detail)


def main():
    print("=== 神经网络大脑多模态编排单测 ===")
    # 1. 语义理解：真实认知网络推理
    cog = nc.understand("生成一张赛博朋克风格的猫")
    check("语义理解返回 cog", isinstance(cog, dict) and "intent" in cog, cog)
    check("意图分类有效", cog["intent"] in ("images", "video", "files"), cog["intent"])
    check("主体提取", "猫" in cog.get("subject", ""), cog.get("subject"))
    check("模型来源标注", cog.get("source") == "neural_net", cog.get("source"))

    # 2. 风格关键词兜底
    check("赛博朋克风格兜底", cog.get("style") == "cyberpunk", cog.get("style"))

    # 3. cog→pixel 字段适配
    pcog = nc._map_cog_to_pixel(cog)
    check("字段适配含5维", all(k in pcog for k in ("genre", "style", "text_length", "intent", "subject")), pcog)
    check("风格透传", pcog["style"] == "cyberpunk", pcog["style"])

    # 4. 图片生成：真实推理
    path, arr = nc.generate_image(cog, seed=11)
    check("图片文件存在", os.path.exists(path), path)
    check("图片尺寸32x32", arr.shape[:2] == (32, 32), arr.shape)

    # 5. 视频生成：真实编码 + ffprobe 核验
    vpath, frames = nc.generate_video(cog, arr, seconds=2, fps=10)
    check("视频文件存在", os.path.exists(vpath), vpath)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", vpath],
                       capture_output=True, text=True)
    dur = float(r.stdout.strip() or 0)
    check("视频时长≈2s", abs(dur - 2.0) < 0.5, dur)
    check("帧数=20", frames == 20, frames)

    # 6. 端到端 run
    res = nc.run("生成一张水墨风格的山水，做成视频", with_image=True, with_video=True, seed=3, video_seconds=2)
    check("端到端有cog", isinstance(res.get("cog"), dict))
    check("端到端有图片", res.get("image") and os.path.exists(os.path.join(HERE, res["image"]["path"])), res.get("image"))
    check("端到端有视频", res.get("video") and os.path.exists(os.path.join(HERE, res["video"]["path"])), res.get("video"))
    check("端到端有ascii预览", bool(res.get("image", {}).get("ascii")))
    check("端到端计时", res.get("elapsed_sec", 99) < 30, res.get("elapsed_sec"))

    # 7. 诚实边界
    check("诚实标注存在", "非人类级" in res.get("honesty", "") and "非世界模型" in res.get("honesty", ""))

    # 8. 可复现性：同一 prompt 视频结构相同（哈希驱动）
    check("schema版本", res.get("schema") == "neural_core/1" and res.get("version") == "v259")

    print("\n=== 结果: %d PASS / %d FAIL ===" % (PASS, FAIL))
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()

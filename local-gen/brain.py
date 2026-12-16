#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""升级版编排中枢 v2 —— 对话 × 生成 双通道协同（深度槽位解析 + 广度通道扩展）。

相对 chat.py v1 的升级：
  深度：单层正则意图 → 多层槽位解析（意图 / 主体 / 风格 / 质量 / 数量 / 时长 / 分辨率）
  广度：单一本地通道 → 双通道协同
        · local    本地确定性通道（generate.py，零模型）
        · semantic 语义生成通道（产出结构化 spec，供上层 AI 模型 ImageGen/VideoGen 执行）

诚实边界（不可删改）：
  这是"编排层"的深度与广度升级，不是神经网络权重升级。项目大脑（CortexBrain）
  本体仍是确定性规则系统。semantic 通道本身不调用模型，只产出可核验的生成请求 spec；
  真正的语义生图/视频由上层 Agent 工具执行（会产生积分消耗，须用户授权）。

用法：
  python3 brain.py "生成4张赛博朋克风格的高清图"   # 自动判通道
  python3 brain.py "画一只猫" --emit-spec           # 只输出语义 spec（JSON）
  python3 brain.py "做一个10秒视频" --channel local
  python3 brain.py --demo                           # 深度/广度能力演示
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
SPEC_DIR = os.path.join(OUT, "semantic", "specs")
TZ = timezone(timedelta(hours=8))

# ---- 深度：多层槽位词表 ----
INTENT = [
    ("video",  r"(视频|影片|动画|短片|video|mp4|动态|动起来|.*秒)"),
    ("images", r"(图|图片|图像|生图|海报|插画|画|image|picture|张)"),
    ("files",  r"(文件|文档|报告|csv|json|yaml|pdf|表格|数据|导出|file|doc|report)"),
]
STYLE = r"(赛博朋克|写实|水墨|油画|像素|极简|全息|科幻|分形|抽象|superreal|cyberpunk|realistic|anime|3d|水彩|霓虹)"
QUALITY = r"(高清|超清|4k|8k|high|hd|uhd|精细)"
COUNT = re.compile(r"(\d+)\s*张|([一二三四五六七八九十])\s*张")
SECONDS = re.compile(r"(\d+)\s*秒|([一二三四五六七八九十])\s*秒")
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
SEMANTIC_HINT = re.compile(
    r"(赛博朋克|写实|水墨|油画|像素|极简|全息|科幻|抽象|画一只|画一个|一只|一个|superreal|cyberpunk|realistic|anime|水彩|霓虹|高清|超清|4k|8k)",
    re.I,
)
LOCAL_HINT = re.compile(r"(程序化|确定性|本地生成|分形|波形|关系网络|渐变场|不要模型|零模型)", re.I)


def _num(m):
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    return int(a) if a else CN_NUM.get(b)


def parse_deep(text):
    """深度槽位解析：返回结构化 spec（无模型，纯规则 + 槽位表）。"""
    t = (text or "").strip()
    spec = {
        "raw": t,
        "intent": None, "subject": "", "style": None, "quality": None,
        "count": None, "seconds": None, "channel": None,
        "need_model": False, "at": datetime.now(TZ).isoformat(timespec="seconds"),
    }
    if not t:
        return spec

    for name, pat in INTENT:
        if re.search(pat, t, re.I):
            spec["intent"] = name
            break

    sm = re.search(STYLE, t, re.I)
    if sm:
        spec["style"] = sm.group(0)
    qm = re.search(QUALITY, t, re.I)
    if qm:
        spec["quality"] = qm.group(0)
    spec["count"] = _num(COUNT.search(t))
    spec["seconds"] = _num(SECONDS.search(t))

    # 主体：去掉意图/风格/数量/质量词后的剩余描述（简单启发式，作为 prompt 骨架）
    subject = t
    for pat in [STYLE, QUALITY, r"\d+\s*张", r"[一二三四五六七八九十]\s*张",
                r"\d+\s*秒", r"[一二三四五六七八九十]\s*秒",
                r"(生成|做|画|来|请|帮我|一个|一张|视频|图片|图像|图|文件|报告|高清|超清)"]:
        subject = re.sub(pat, " ", subject, flags=re.I)
    spec["subject"] = re.sub(r"\s+", " ", subject).strip()

    # 广度：双通道判定
    if LOCAL_HINT.search(t):
        spec["channel"] = "local"
    elif SEMANTIC_HINT.search(t) or spec["style"]:
        spec["channel"] = "semantic"
        spec["need_model"] = True
    else:
        spec["channel"] = "local"
    return spec


def build_model_request(spec):
    """把语义 spec 转成上层模型可执行的请求（ImageGen / VideoGen 参数草案）。"""
    style = spec["style"] or "cinematic holographic blue"
    subj = spec["subject"] or spec["raw"] or "abstract neural network"
    quality = "high" if spec["quality"] else "medium"
    req = {"model_task": None, "params": {}}
    if spec["intent"] == "video":
        req["model_task"] = "VideoGen"
        req["params"] = {
            "prompt": f"{subj}, {style}, smooth motion, cinematic lighting, no text",
            "seconds": spec["seconds"] or 10,
            "note": "image-to-video 需首帧图；若未指定则由上层 Agent 选定",
        }
    elif spec["intent"] == "images":
        req["model_task"] = "ImageGen"
        req["params"] = {
            "prompt": f"{subj}, {style}, ultra detailed, no text",
            "size": "1536x1024", "quality": quality,
            "count": spec["count"] or 4,
        }
    else:
        req["model_task"] = "ImageGen|VideoGen"
        req["params"] = {"prompt": f"{subj}, {style}", "note": "意图不明确，需上层 Agent 分解"}
    return req


def emit_spec(spec):
    os.makedirs(SPEC_DIR, exist_ok=True)
    req = build_model_request(spec)
    payload = {"brain_spec": spec, "model_request": req}
    path = os.path.join(SPEC_DIR, "req-%s.json" % datetime.now(TZ).strftime("%Y%m%d-%H%M%S"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path, payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", help="对话输入")
    ap.add_argument("--emit-spec", action="store_true", help="只输出语义 spec，不执行本地生成")
    ap.add_argument("--channel", choices=["auto", "local", "semantic"], default="auto")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    if args.demo:
        samples = [
            "生成4张程序化分形图",
            "画一只赛博朋克风格的猫，高清",
            "做一个10秒的全息数据流动画",
            "生成报告文件 csv 和 pdf",
        ]
        print("=== v2 编排中枢 · 深度槽位 + 广度双通道 演示 ===")
        for s in samples:
            sp = parse_deep(s)
            print("\n输入:", s)
            print("  槽位:", json.dumps({k: sp[k] for k in
                  ("intent", "subject", "style", "quality", "count", "seconds", "channel", "need_model")},
                  ensure_ascii=False))
        print("\n诚实边界：这是编排层升级，非神经网络权重升级；semantic 通道只产出 spec，模型由上层执行。")
        return 0

    text = " ".join(args.text).strip()
    if not text:
        print("用法: brain.py \"你的需求\" [--emit-spec] [--channel auto|local|semantic]")
        return 1

    spec = parse_deep(text)
    if args.channel != "auto":
        spec["channel"] = args.channel
        spec["need_model"] = (args.channel == "semantic")

    print("[编排中枢 v2] 槽位解析:")
    print(json.dumps({k: spec[k] for k in
          ("intent", "subject", "style", "quality", "count", "seconds", "channel", "need_model")},
          ensure_ascii=False, indent=2))

    if spec["channel"] == "semantic" or args.emit_spec:
        path, payload = emit_spec(spec)
        print("\n[语义通道] 已产出模型请求 spec:", path)
        print(json.dumps(payload["model_request"], ensure_ascii=False, indent=2))
        print("[提示] 语义生图/视频由上层 Agent 工具执行，会产生积分消耗，须用户授权。")
        return 0

    # local 通道：委托本地生成层
    only = spec["intent"] or "all"
    cmd = [sys.executable, os.path.join(HERE, "generate.py"), "--outdir", OUT]
    if only in ("files", "images", "video"):
        cmd += ["--only", only]
    print("\n[本地通道] 委托 generate.py 执行...")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print((proc.stdout or "") + (proc.stderr or ""))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())

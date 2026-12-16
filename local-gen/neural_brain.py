#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大脑 v3 · 认知模型 + 神经生图引擎编排层（端到端语义化生图闭环）。

相对 v2（brain.py）的实质升级：
  认知模型  CognitionModel：8 槽位 → 深度认知表示
            （意图/主体/风格/构图/光照/氛围/质量/数量/时长 + 合成 prompt）
  神经引擎  NeuralEngine：大脑提交 engine job → 上层真模型工具执行 → 回写登记
            形成「认知 → 提交 → 执行 → 登记」端到端闭环，而非只产出静态 spec。

诚实边界（不可删改）：
  - 认知模型 = 确定性深度语义解析（槽位 + 认知合成），不是 LLM / 神经网络推理。
  - 神经引擎 = 编排适配层；本机无 GPU / 无权重 / diffusers 未装，
    不存在可「启用」的本地神经网络权重引擎。
  - 真语义生图由上层 Agent 的 ImageGen / VideoGen 工具执行，消耗积分，须用户授权。

用法：
  python3 neural_brain.py "画一只赛博朋克风格的猫，霓虹逆光，高清" --parse   # 看认知表示
  python3 neural_brain.py "画一只赛博朋克风格的猫，霓虹逆光，高清" --job      # 提交生图 job
  python3 neural_brain.py --commit <job_id> <图片路径...>                    # 回写执行结果
  python3 neural_brain.py --status                                            # 查看登记表
  python3 neural_brain.py --demo                                              # 能力演示
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
JOB_DIR = os.path.join(OUT, "engine-jobs")
REGISTRY = os.path.join(OUT, "engine-registry.json")
TZ = timezone(timedelta(hours=8))

# ---------------- 认知词表（确定性，无模型） ----------------
INTENT = [
    ("video", r"(视频|影片|动画|短片|video|mp4|动态|动起来|\d+\s*秒)"),
    ("images", r"(图|图片|图像|生图|海报|插画|画|image|picture|张)"),
    ("files", r"(文件|文档|报告|csv|json|yaml|pdf|表格|数据|导出|file|doc|report)"),
]
STYLE_ZH = {
    "赛博朋克": "cyberpunk", "写实": "photorealistic", "水墨": "ink wash painting",
    "油画": "oil painting", "像素": "pixel art", "极简": "minimalist",
    "全息": "holographic", "科幻": "sci-fi", "分形": "fractal", "抽象": "abstract",
    "水彩": "watercolor", "霓虹": "neon", "3d": "3d render", "anime": "anime",
    "超现实": "surreal",
}
STYLE_PAT = re.compile("|".join(STYLE_ZH.keys()) + r"|cyberpunk|realistic|surreal|anime", re.I)
COMP_ZH = {"特写": "close-up", "全景": "wide shot", "对称": "symmetrical", "俯瞰": "aerial view",
           "居中": "centered", "黄金分割": "rule of thirds", "浅景深": "shallow depth of field"}
LIGHT_ZH = {"霓虹": "neon glow", "逆光": "backlit", "体积光": "volumetric light",
            "电影光": "cinematic lighting", "柔光": "soft light", "黄金时刻": "golden hour"}
MOOD_ZH = {"静谧": "serene", "磅礴": "majestic", "神秘": "mysterious",
           "温暖": "warm tones", "冷峻": "cold tones"}
QUALITY = re.compile(r"(高清|超清|4k|8k|high|hd|uhd|精细)", re.I)
COUNT = re.compile(r"(\d+)\s*张|([一二三四五六七八九十])\s*张")
SECONDS = re.compile(r"(\d+)\s*秒|([一二三四五六七八九十])\s*秒")
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
LOCAL_HINT = re.compile(r"(程序化|确定性|本地生成|波形|关系网络|渐变场|不要模型|零模型)", re.I)
STOP_PAT = re.compile(
    r"(生成|做|画|来|请|帮我|一个|一张|视频|图片|图像|图|文件|报告|高清|超清|4k|8k|uhd|hd|"
    r"赛博朋克|写实|水墨|油画|像素|极简|全息|科幻|分形|抽象|水彩|霓虹|超现实|"
    r"特写|全景|对称|俯瞰|居中|黄金分割|浅景深|逆光|体积光|电影光|柔光|黄金时刻|"
    r"静谧|磅礴|神秘|温暖|冷峻|风格|一只|一个|[一二三四五六七八九十]只|[一二三四五六七八九十]个|的|"
    r"\d+\s*张|[一二三四五六七八九十]\s*张|\d+\s*秒)"
)


def _num(m):
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    return int(a) if a else CN_NUM.get(b)


def _match_zh(text, mapping):
    for zh, en in mapping.items():
        if zh in text:
            return zh, en
    return None, None


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ---------------- 认知模型层 ----------------
class CognitionModel:
    """确定性深度语义解析 + 认知合成。不是 LLM / 神经网络推理。"""

    @staticmethod
    def parse(text):
        t = (text or "").strip()
        cog = {
            "raw": t, "intent": None, "subject": "", "style": None, "style_en": None,
            "composition": None, "lighting": None, "mood": None, "quality": None,
            "count": None, "seconds": None, "channel": None, "need_engine": False,
            "prompt": None, "at": _now(),
        }
        if not t:
            return cog

        for name, pat in INTENT:
            if re.search(pat, t, re.I):
                cog["intent"] = name
                break

        sm = STYLE_PAT.search(t)
        if sm:
            zh = sm.group(0)
            cog["style"] = zh
            cog["style_en"] = STYLE_ZH.get(zh.lower()) or STYLE_ZH.get(zh) or zh

        for key, mapping in (("composition", COMP_ZH), ("lighting", LIGHT_ZH), ("mood", MOOD_ZH)):
            _, en = _match_zh(t, mapping)
            if en:
                cog[key] = en

        qm = QUALITY.search(t)
        if qm:
            cog["quality"] = qm.group(0)
        cog["count"] = _num(COUNT.search(t))
        cog["seconds"] = _num(SECONDS.search(t))

        subject = STOP_PAT.sub(" ", t)
        subject = re.sub(r"[，。！？、,!?；;：:]+", " ", subject)
        cog["subject"] = re.sub(r"\s+", " ", subject).strip()

        # 通道判定：显式"要本地"→ local；语义/风格/审美线索 → engine（需真模型）
        if LOCAL_HINT.search(t):
            cog["channel"] = "local"
        elif (cog["style"] or cog["composition"] or cog["lighting"] or cog["mood"]
              or re.search(r"(画一只|画一个|风格|唯美|高清|超清|4k|8k)", t, re.I)):
            cog["channel"] = "engine"
            cog["need_engine"] = True
        else:
            cog["channel"] = "local"

        # 认知合成：把槽位编成模型友好的英文 prompt
        subj = cog["subject"] or "abstract neural network, holographic data"
        parts = [
            subj,
            cog["style_en"] or "cinematic holographic",
            cog["composition"],
            cog["lighting"] or "cinematic lighting",
            cog["mood"],
            "ultra detailed, no text",
        ]
        cog["prompt"] = ", ".join(p for p in parts if p)
        return cog


# ---------------- 神经生图引擎编排层 ----------------
class NeuralEngine:
    """提交 engine job → 上层真模型执行 → 回写登记。不在此脚本内硬编码模型调用。"""

    @staticmethod
    def submit(cog, count=None, size=None):
        os.makedirs(JOB_DIR, exist_ok=True)
        jid = datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20]
        task = "VideoGen" if cog["intent"] == "video" else "ImageGen"
        params = {
            "prompt": cog["prompt"],
            "size": size or "1536x1024",
            "quality": "high" if cog["quality"] else "medium",
        }
        if task == "ImageGen":
            params["count"] = count or cog["count"] or 4
        else:
            params["seconds"] = cog["seconds"] or 10
            params["note"] = "image-to-video 首帧由上层 Agent 选定"
        job = {
            "id": jid, "model_task": task, "params": params, "cognition": cog,
            "status": "submitted", "at": _now(),
            "executor": "上层 Agent 模型工具（ImageGen / VideoGen）",
        }
        path = os.path.join(JOB_DIR, "engine-job-%s.json" % jid)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False, indent=2)
        return path, job

    @staticmethod
    def commit(job_id, artifacts):
        entries = []
        if os.path.exists(REGISTRY):
            try:
                entries = json.load(open(REGISTRY, encoding="utf-8"))
            except Exception:
                entries = []
        entry = {"id": job_id, "status": "done", "artifacts": artifacts, "at": _now()}
        entries = [e for e in entries if e.get("id") != job_id] + [entry]
        with open(REGISTRY, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
        jp = os.path.join(JOB_DIR, "engine-job-%s.json" % job_id)
        if os.path.exists(jp):
            job = json.load(open(jp, encoding="utf-8"))
            job["status"] = "done"
            job["artifacts"] = artifacts
            with open(jp, "w", encoding="utf-8") as f:
                json.dump(job, f, ensure_ascii=False, indent=2)
        return entry

    @staticmethod
    def status():
        if not os.path.exists(REGISTRY):
            return []
        try:
            return json.load(open(REGISTRY, encoding="utf-8"))
        except Exception:
            return []


COG_FIELDS = ("intent", "subject", "style", "style_en", "composition", "lighting",
              "mood", "quality", "count", "seconds", "channel", "need_engine", "prompt")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", help="对话/语义输入")
    ap.add_argument("--parse", action="store_true", help="只输出认知表示")
    ap.add_argument("--job", action="store_true", help="提交生图 job（产出可执行清单）")
    ap.add_argument("--commit", nargs="+", metavar=("JOB_ID", "ARTIFACT"), help="回写执行结果")
    ap.add_argument("--status", action="store_true", help="查看引擎登记表")
    ap.add_argument("--demo", action="store_true", help="能力演示")
    ap.add_argument("--count", type=int, help="覆盖生成张数")
    ap.add_argument("--size", help="覆盖分辨率，如 1536x1024")
    args = ap.parse_args()

    if args.demo:
        samples = [
            "画一只赛博朋克风格的猫，霓虹逆光，特写，高清",
            "科幻风格的全息城市，体积光，磅礴，8k",
            "做一个10秒的全息数据流动画，神秘氛围",
        ]
        print("=== 大脑 v3 · 认知模型 + 神经生图引擎 演示 ===")
        for s in samples:
            c = CognitionModel.parse(s)
            print("\n输入:", s)
            print("  认知:", json.dumps({k: c[k] for k in COG_FIELDS if c[k] is not None}, ensure_ascii=False))
            print("  prompt:", c["prompt"])
        print("\n诚实边界：认知模型是确定性语义解析（非 LLM/神经网络推理）；")
        print("真语义生图由上层模型工具 ImageGen/VideoGen 执行，消耗积分，须用户授权。")
        return 0

    if args.status:
        rows = NeuralEngine.status()
        print("=== 神经引擎登记表 ===")
        if not rows:
            print("(空) 尚无已登记的执行结果")
        for r in rows:
            print("  %s  %s  artifacts=%d" % (r["id"], r["status"], len(r.get("artifacts", []))))
        return 0

    if args.commit:
        jid, artifacts = args.commit[0], args.commit[1:]
        if not artifacts:
            print("--commit 需提供 job_id 及至少一个产物路径")
            return 1
        entry = NeuralEngine.commit(jid, artifacts)
        print("已登记:", json.dumps(entry, ensure_ascii=False))
        return 0

    text = " ".join(args.text).strip()
    if not text:
        print("用法: neural_brain.py \"语义需求\" [--parse|--job] [--count N] [--size WxH]")
        print("      neural_brain.py --commit <job_id> <图片...> | --status | --demo")
        return 1

    cog = CognitionModel.parse(text)
    if args.parse:
        print(json.dumps({k: cog[k] for k in COG_FIELDS}, ensure_ascii=False, indent=2))
        return 0

    # 默认 / --job：提交引擎 job
    path, job = NeuralEngine.submit(cog, args.count, args.size)
    print("[大脑 v3] 认知表示:")
    print(json.dumps({k: cog[k] for k in COG_FIELDS if cog[k] is not None}, ensure_ascii=False, indent=2))
    print("\n[神经引擎] 已提交生图 job:", path)
    print("  模型任务:", job["model_task"])
    print("  执行参数:", json.dumps(job["params"], ensure_ascii=False))
    print("[提示] 真语义生图由上层 Agent 调 ImageGen/VideoGen 执行（消耗积分，须授权）；")
    print("       执行后用 --commit %s <图片路径...> 回写登记。" % job["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

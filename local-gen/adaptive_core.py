#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adaptive_core.py —— 设备性能自适应的神经大脑端到端编排（v260）。

创始人指令："以用户的设备性能决定"能力上限——有 GPU 的用户设备本地加载开源模型
即可达成真实语义理解/语音/生图/生视频；本机 CPU 则用内置小模型兜底。
本模块把"设备探测 → 能力分级 → 适配器择优 → 端到端生成"串成一条可落地链路。

链路（每步走当前设备最优适配器，失败自动降级并如实标注）：
  语音转写文本 → 语义理解(cog) → 图片 → 视频

宪法合规：零网络探测、零外部付费模型、零数据外发、零积分；L1/L2 权重由用户设备自备。
诚实边界：档位非能力承诺；本机实测 L0；L1/L2 能否真跑取决于用户设备库+权重。
"""
import os, sys, json, time, argparse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v260"
SCHEMA = "adaptive_core/1"


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


def capability_report():
    """设备能力全景：档位 + 每类能力最优适配器 + 用户可落地方案。"""
    import device_capability as dc
    import model_adapters as ma
    scan = dc.scan()
    adapters = ma.detect_all()
    return {
        "schema": SCHEMA, "version": VERSION, "at": _now(),
        "tier": scan["tier"],
        "device": {k: scan.get(k) for k in ("cpu_count", "gpu_name", "vram_gb",
                                            "mps_available", "cuda_available", "mem_total_kb")},
        "libs": scan["libs"],
        "tier_capabilities": scan["capabilities"],
        "adapter_detection": adapters,
        "plan": dc.plan(scan),
        "honesty": ("能力上限由用户设备性能决定:L0内置小模型/L1-L2用户自备开源模型本地推理;"
                    "项目不下载任何权重;档位非能力承诺,实测为准;零外部付费模型/零数据外发/零积分。"),
    }


def run(text, seconds=4, seed=None):
    """设备自适应端到端：语音转写文本 → 语义 → 图片 → 视频。"""
    import device_capability as dc
    import model_adapters as ma
    t0 = time.time()
    tier = dc.scan()["tier"]
    stages = []

    # 1. 语义理解（ASR 文本已在前端完成，后端从 text 起）
    sem = ma.ADAPTERS["semantic"].resolve(text)
    cog = sem["cog"]
    stages.append({"stage": "semantic", "adapter": sem["adapter"],
                   "fallback_reason": sem.get("fallback_reason")})

    # 2. 图片生成
    img = ma.ADAPTERS["t2i"].resolve(cog, seed=seed)
    arr = img["arr"]
    stages.append({"stage": "t2i", "adapter": img["adapter"],
                   "fallback_reason": img.get("fallback_reason")})

    # 3. 视频生成
    vid = ma.ADAPTERS["t2v"].resolve(cog, arr, seconds=seconds)
    stages.append({"stage": "t2v", "adapter": vid["adapter"],
                   "fallback_reason": vid.get("fallback_reason")})

    # 图片转 data URI（供前端展示）
    import base64
    data_uri = None
    try:
        from io import BytesIO
        from PIL import Image
        buf = BytesIO()
        Image.fromarray(arr).save(buf, format="PNG")
        data_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        pass

    return {
        "schema": SCHEMA, "version": VERSION, "at": _now(),
        "input": text, "tier": tier,
        "cog": cog,
        "stages": stages,
        "image": {"path": os.path.relpath(img["path"], HERE), "data_uri": data_uri,
                  "size": list(arr.shape[:2])},
        "video": {"path": os.path.relpath(vid["path"], HERE), "frames": vid["frames"], "seconds": seconds},
        "elapsed_sec": round(time.time() - t0, 2),
        "honesty": ("语义理解=当前设备最优适配器(本机L0为自造语料小型认知网络,非人类级语义/AGI);"
                    "图片=条件生成器程序化合成非照片级文生图;视频=生成图+语义动画经ffmpeg编码非世界模型;"
                    "L1/L2需用户设备自备开源权重本地推理,项目不下载;零外部付费模型/零数据外发/零积分。"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capability", action="store_true", help="输出设备能力报告")
    ap.add_argument("--text", help="端到端生成（语音转写后文本）")
    ap.add_argument("--seconds", type=int, default=4)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    if a.capability or not a.text:
        print(json.dumps(capability_report(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(run(a.text, a.seconds, a.seed), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

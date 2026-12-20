#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adaptive_core.py —— 设备自适应 + 用户主权的神经大脑端到端编排（v261）。

创始人指令："以用户的设备性能决定"能力上限；"这个要改，权力应给到用户"。
  - 有 GPU 的用户设备可本地加载开源模型达成真实语义/语音/生图/生视频；
  - 但**决定权归用户**：是否下载/加载/覆盖档位/选哪个模型，由用户显式授权
    （user_sovereignty.py，默认安全 default-deny，撤销前向失效）。
本模块把"设备探测 → 用户主权闸 → 能力分级 → 适配器择优 → 端到端生成"串成链路。

链路（每步走当前设备最优且用户已授权的适配器，失败自动降级并如实标注）：
  语音转写文本 → 语义理解(cog) → 图片 → 视频

v261 修正：v260 把"绝不下载/必须自备"写成项目硬规则=替用户做主；本版所有决策读用户主权。
宪法合规：零网络、零外部付费模型、零数据外发、零积分；外部权重由用户在自有设备授权下执行。
诚实边界：档位非能力承诺；本机实测 L0；L1/L2 能否真跑取决于用户设备库+权重+用户授权。
"""
import os, sys, json, time, argparse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v261"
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
        "auto_tier": scan.get("auto_tier"),
        "user_override_tier": scan.get("user_override_tier", False),
        "device": {k: scan.get(k) for k in ("cpu_count", "gpu_name", "vram_gb",
                                            "mps_available", "cuda_available", "mem_total_kb")},
        "libs": scan["libs"],
        "tier_capabilities": scan["capabilities"],
        "adapter_detection": adapters,
        "plan": dc.plan(scan),
        "sovereignty": scan.get("sovereignty"),
        "honesty": ("权力归用户:能力上限由用户设备性能决定,但下载/加载/档位/模型选择"
                    "由用户显式授权(默认安全default-deny,撤销前向失效);L0内置小模型/L1-L2用户设备"
                    "开源模型本地推理;项目只提供机制与审计、不替用户预置选择、不下载/不联网/不积分;"
                    "档位非能力承诺,实测为准;零外部付费模型/零数据外发。"),
    }


def run(text, seconds=4, seed=None):
    """设备自适应端到端：语音转写文本 → 语义 → 图片 → 视频。"""
    import device_capability as dc
    import model_adapters as ma
    import user_sovereignty as us
    t0 = time.time()
    scan = dc.scan()
    tier = scan["tier"]
    sovereignty = scan.get("sovereignty")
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
        "tier_user_overridden": scan.get("user_override_tier", False),
        "sovereignty": sovereignty,
        "cog": cog,
        "stages": stages,
        "image": {"path": os.path.relpath(img["path"], HERE), "data_uri": data_uri,
                  "size": list(arr.shape[:2])},
        "video": {"path": os.path.relpath(vid["path"], HERE), "frames": vid["frames"], "seconds": seconds},
        "elapsed_sec": round(time.time() - t0, 2),
        "honesty": ("语义理解=当前设备最优且用户已授权的适配器(本机L0为自造语料小型认知网络,非人类级语义/AGI);"
                    "图片=条件生成器程序化合成非照片级文生图;视频=生成图+语义动画经ffmpeg编码非世界模型;"
                    "外部权重是否下载/加载/覆盖档位决定权归用户(默认安全,撤销前向失效),项目只提供机制与审计、"
                    "不替用户预置选择、不下载/不联网/不积分;零外部付费模型/零数据外发。"),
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

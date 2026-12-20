#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adaptive_core_test.py —— 设备能力自适应引擎单测（v260）。

覆盖：设备探测分级、能力声明、适配器检测与降级、端到端自适应生成、诚实边界。
零网络、零外部模型、零积分。
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import device_capability as dc
import model_adapters as ma
import adaptive_core as ac

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print("  PASS", name)
    else:
        FAIL += 1; print("  FAIL", name, detail)


def main():
    print("=== 设备能力自适应引擎单测 ===")
    # 1. 设备探测
    s = dc.scan()
    check("探测返回档位", s["tier"] in ("L0", "L1", "L2"), s["tier"])
    check("探测零网络字段齐全", all(k in s for k in ("cpu_count", "cuda_available", "mps_available", "libs")))
    check("档位与硬件一致", (s["tier"] == "L0") == (not s["cuda_available"] and not s["mps_available"]), s["tier"])

    # 2. 能力声明四类齐全
    check("四类能力声明", set(s["capabilities"]) == {"semantic", "asr", "t2i", "t2v"}, list(s["capabilities"]))
    for cap, c in s["capabilities"].items():
        check(f"{cap} 有 effective", bool(c.get("effective")), c)

    # 3. plan 诚实边界
    p = dc.plan(s)
    check("plan 含诚实边界", "权重由用户设备自备" in p["honesty"], p["honesty"][:40])

    # 4. 适配器检测
    det = ma.detect_all()
    check("适配器四类", set(det) == {"semantic", "asr", "t2i", "t2v"})
    check("本机无权重时内置兜底", det["semantic"]["effective"] == "builtin:nn_brain", det["semantic"]["effective"])

    # 5. 语义适配器端到端（resolve 走内置）
    sem = ma.ADAPTERS["semantic"].resolve("生成一张赛博朋克风格的猫")
    check("语义适配器可用", sem["ok"] and sem["adapter"] == "builtin:nn_brain", sem)
    check("语义适配器有降级说明", "fallback_reason" in sem, sem.get("fallback_reason"))

    # 6. 能力报告
    rep = ac.capability_report()
    check("能力报告含设备", rep["tier"] in ("L0", "L1", "L2") and "device" in rep)
    check("能力报告含适配器检测", "adapter_detection" in rep and "plan" in rep)

    # 7. 端到端自适应
    r = ac.run("生成一张水墨风格的山水，做成视频", seconds=2, seed=5)
    check("端到端有档位", r["tier"] in ("L0", "L1", "L2"))
    check("端到端三阶段", len(r["stages"]) == 3, r["stages"])
    check("端到端有认知向量", isinstance(r["cog"], dict) and "intent" in r["cog"])
    check("端到端有图片", r["image"]["data_uri"].startswith("data:image/png"))
    check("端到端有视频", r["video"]["frames"] == 40 and r["video"]["seconds"] == 2, r["video"])
    check("端到端计时", r["elapsed_sec"] < 30, r["elapsed_sec"])

    # 8. 诚实边界
    check("诚实标注存在", "非人类级语义" in r["honesty"] and "项目不下载" in r["honesty"])

    print("\n=== 结果: %d PASS / %d FAIL ===" % (PASS, FAIL))
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""easy_core_test.py —— v263 零摩擦一键层端到端单测。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import easy_core as ec

passed = 0
total = 0
def check(name, cond, detail=""):
    global passed, total
    total += 1
    if cond:
        passed += 1
        print("  ok  ", name)
    else:
        print("  FAIL", name, detail)

print("=== v263 零摩擦一键层单测 ===")

# 1. 预设示例
ex = ec.examples()
check("示例 >= 4 个", len(ex["examples"]) >= 4)
check("示例结构完整", all("text" in e and "tag" in e for e in ex["examples"]))

# 2. 友好翻译
s = ec.friendly_summary({"intent": "images", "style": "cyberpunk", "subject": "猫 成"},
                        "L0", [{"stage": "t2i", "fallback_reason": "x"}])
check("清洗 subject 噪声", "猫" in s and "猫 成" not in s, s)
check("含风格中文", "赛博朋克" in s, s)
check("说成视频不矛盾", "视频" in s, s)
check("无技术术语", not any(k in s for k in ("intent", "cog", "tier", "adapter")), s)

# 3. 空输入
check("空输入拒绝", not ec.run_easy("")["ok"])

# 4. 一键端到端
r = ec.run_easy("生成一张水墨风格的山水，做成视频", seconds=2, seed=5)
check("一键成功", r["ok"], r.get("error", ""))
if r["ok"]:
    rr = r["result"]
    check("友好摘要非空", bool(rr.get("summary")))
    check("图片 data_uri", bool(rr["image"].get("data_uri")))
    check("有视频路径", bool(rr["video"].get("path")))
    check("用时记录", rr.get("elapsed_sec", 0) > 0)
    check("主层不含技术细节", not any(k in rr for k in ("cog", "tier", "stages", "sovereignty")))
    check("高级层含技术细节", all(k in rr["detail"] for k in ("cog", "tier", "stages", "sovereignty", "honesty")))
    honesty = rr["detail"]["honesty"]
    check("诚实标注非AGI", "AGI" in honesty or "人类级" in honesty)

print("=== 结果: %d/%d ===" % (passed, total))
sys.exit(0 if passed == total else 1)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一理解入口：一句自然语言 → 相关仓库 + 相关图片

把两条语义通路串成一条命令：
  - 句级语义检索（sentence_understanding）：整句编码 → 馆藏 16 万真实仓库
  - 以文搜图（crossmodal_understanding）：整句编码 → 本机多题材图片

用法：
  python3.11 unified_understanding.py "用于图像分类的神经网络"
  python3.11 unified_understanding.py "neural network for image classification" --top-k 3
"""
import os, sys, json, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def understand(text, top_k=3):
    """统一理解：一句话同时检索相关仓库与相关图片。"""
    result = {"query": text, "at": now(), "channels": {}}
    # 通路 1：句级语义检索真实仓库
    try:
        import sentence_understanding as se
        r = se.search(text, top_k)
        result["channels"]["repositories"] = {
            "status": "ok" if not r.get("error") else r["error"],
            "items": r.get("results", []),
        }
    except Exception as e:
        result["channels"]["repositories"] = {"status": f"error: {type(e).__name__}", "items": []}

    # 通路 2：以文搜图（跨模态共享空间）
    try:
        import crossmodal_understanding as cu
        r = cu.search(text, top_k)
        result["channels"]["images"] = {
            "status": "ok" if r.get("images") else "no_match",
            "items": r.get("images", []),
        }
    except Exception as e:
        result["channels"]["images"] = {"status": f"error: {type(e).__name__}", "items": []}

    result["honesty"] = ("统一入口并行调用句级语义检索与以文搜图两条通路；"
                         "仓库来自公开元数据、图片来自本机收录素材，相似度反映语义/视觉契合度，"
                         "规模与指标见各引擎训练报告。")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", help="一句自然语言")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = understand(a.text, a.top_k)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"\n=== 统一理解：「{r['query']}」 ===")
    print("\n【相关仓库 · 句级语义检索】")
    for it in r["channels"]["repositories"]["items"]:
        print(f"  {it['similarity']:.3f}  {it['full_name']}")
        print(f"          {it['description'][:90]}")
    print("\n【相关图片 · 以文搜图】")
    for it in r["channels"]["images"]["items"]:
        print(f"  {it['similarity']:.3f}  {it['img']}  [{it['genre']}]")
    print("\n[能力边界]", r["honesty"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

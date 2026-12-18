#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反向理解入口：一张本机图片 → 题材识别 + 相似图 + 相关真实仓库

与 unified_understanding.py（文→仓库+图）对称，补齐双向闭环的另一半：
  - 图片 → CNN 题材分类头（内容驱动的题材识别）
  - 图片 → ConvAE 视觉特征 → 以图搜图（收录素材最相似图）
  - 图片 → 题材词 → 句级语义检索（馆藏真实仓库）

用法：
  python3.11 reverse_understanding.py output/commons-images/cat/cat_0001.jpg --top-k 3
  python3.11 reverse_understanding.py /root/uploads/某图.jpg --json
"""
import os, sys, json, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

GENRE_HINT = {
    "brain": "brain neural network", "network": "neural network graph",
    "knowledge": "knowledge graph", "semantic": "semantic understanding",
    "data": "data visualization", "chart": "chart plotting", "graph": "graph visualization",
    "diagram": "technical diagram", "circuit": "electronic circuit", "computer": "computer vision",
    "chip": "microchip processor", "fractal": "fractal generation", "phone_video": "video processing",
}


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def understand_image(path, top_k=3):
    """反向理解：一张图 → 题材 + 相似图 + 相关仓库。"""
    result = {"image": os.path.basename(path), "path": path, "at": now(), "channels": {}}

    # 通路 1：CNN 题材分类（内容驱动）
    try:
        import vision_understanding as vu
        cls = vu.classify_image(path, top_k)
        result["channels"]["genres"] = {"status": "ok", "items": cls["top_genres"]}
        top_genre = cls["top_genres"][0]["genre"] if cls["top_genres"] else None
    except Exception as e:
        result["channels"]["genres"] = {"status": f"error: {type(e).__name__}", "items": []}
        top_genre = None

    # 通路 2：以图搜图（视觉近邻）
    try:
        import vision_understanding as vu
        sim = vu.search_by_image(path, top_k)
        result["channels"]["similar_images"] = {"status": "ok", "items": sim["results"]}
    except Exception as e:
        result["channels"]["similar_images"] = {"status": f"error: {type(e).__name__}", "items": []}

    # 通路 3：题材词 → 句级语义检索真实仓库
    try:
        import sentence_understanding as se
        hint = GENRE_HINT.get(top_genre, top_genre) if top_genre else ""
        r = se.search(hint, top_k) if hint else {"results": []}
        result["channels"]["repositories"] = {
            "status": "ok" if r.get("results") else "no_match",
            "via_genre": hint,
            "items": [{"full_name": x["full_name"], "similarity": x["similarity"],
                       "description": x["description"]} for x in r.get("results", [])],
        }
    except Exception as e:
        result["channels"]["repositories"] = {"status": f"error: {type(e).__name__}", "items": []}

    result["honesty"] = ("题材来自本机 CNN 分类头，相似图来自 ConvAE 视觉特征近邻，"
                         "仓库由识别题材经句级语义检索馆藏公开元数据得到；"
                         "三步均为本机自举模型，能力随素材与语料而定，指标见各引擎训练报告。")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="一张本机图片路径")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = understand_image(a.image, a.top_k)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2)); return 0
    print(f"\n=== 反向理解：「{r['image']}」 ===")
    print("\n【题材识别 · CNN 分类头】")
    for it in r["channels"]["genres"]["items"]:
        print(f"  {it['prob']:.4f}  {it['genre']}")
    print("\n【相似图片 · 以图搜图】")
    for it in r["channels"]["similar_images"]["items"]:
        print(f"  {it['similarity']:.4f}  {it['img']}  [{it['genre']}]")
    print("\n【相关仓库 · 题材→句级检索】")
    print(f"  题材查询: {r['channels']['repositories'].get('via_genre', '')}")
    for it in r["channels"]["repositories"]["items"]:
        print(f"  {it['similarity']:.4f}  {it['full_name']}")
        print(f"          {it['description'][:90]}")
    print("\n[能力边界]", r["honesty"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

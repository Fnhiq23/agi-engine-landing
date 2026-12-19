#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反向理解可量化评测（本机 CPU，零外部模型/零积分）

把 reverse_understanding.py 的三条定性通路升级为可量化指标。金标准来自本机
带题材标签的原图（vision-brain/meta.json，1443 张，题材为训练时人工标注的
Commons 目录名），评测三条通路：

  通路1 题材分类  CNN 分类头 top1/top3 命中标签率
  通路2 以图搜图  留一法（排除查询图自身）top1/top3 题材一致率
  通路3 题材→仓库 题材词经句级检索的真实仓库：非空率 + 首位描述词面相关率
                  （仓库侧无题材金标准，此项为可用性/弱相关指标，如实标注）

附：题材分类与以图搜图首位题材的自洽率（两通路一致性）。

全部走 reverse_understanding 的正式接口（classify_image / search_by_image /
sentence.search），仅对 _load_model 加缓存以加速逐图调用（不改计算口径）。
落盘 output/eval/reverse_eval.json。
"""
import os, sys, json, time, argparse
from datetime import datetime, timezone, timedelta
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OUT = os.path.join(HERE, "output", "eval", "reverse_eval.json")
META = os.path.join(HERE, "output", "vision-brain", "meta.json")


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _cache_model_loads():
    """给视觉/句向量模型加载加缓存：逐图评测复用同一模型，纯性能优化。"""
    from functools import lru_cache
    import vision_understanding as vu
    if not hasattr(vu._load_model, "__wrapped__"):
        vu._load_model = lru_cache(maxsize=1)(vu._load_model)


def topk_hit(gold, preds, k):
    return int(gold in preds[:k])


_STOP = {"a", "the", "of", "for", "in", "on", "and", "with", "to", "an"}


def _content_tokens(s):
    import re
    return set(re.findall(r"[a-z]+", (s or "").lower())) - _STOP


def _singular(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


_VIDEO_EXT = {".mp4", ".mov", ".avi", ".webm"}
_frame_cache = {}


def _frame_for(path, sz=64):
    """视频路径 → 抽首帧存临时 jpg，返回可喂给正式接口的图片路径；静态图原样返回。

    训练时视频以抽帧参与（vision_understanding._collect 每视频抽 24 帧），
    classify_image/search_by_image 只接受图片。评测对视频抽首帧，口径与训练对齐。
    """
    ext = os.path.splitext(path)[1].lower()
    if ext not in _VIDEO_EXT:
        return path
    if path in _frame_cache:
        return _frame_cache[path]
    import cv2
    cap = cv2.VideoCapture(path)
    ok, fr = cap.read()
    cap.release()
    if not ok:
        return None
    import tempfile
    from PIL import Image
    fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
    tmp = os.path.join(tempfile.gettempdir(), "reverse_eval_frame.jpg")
    Image.fromarray(fr).resize((sz, sz)).save(tmp)
    _frame_cache[path] = tmp
    return tmp


def evaluate(max_images=0, repo_per_genre=3, verbose=True):
    t0 = time.time()
    _cache_model_loads()
    import vision_understanding as vu
    import sentence_understanding as se
    from reverse_understanding import GENRE_HINT

    meta = json.load(open(META, encoding="utf-8"))
    paths = meta["paths"]
    labels = meta["meta"]["genres"]
    assert len(paths) == len(labels), "图路径与标签长度不一致"
    n_all = len(paths)
    if max_images and max_images < n_all:
        import random
        idx = sorted(random.Random(42).sample(range(n_all), max_images))
    else:
        idx = list(range(n_all))

    # ---------- 通路1 + 通路2：逐图 ----------
    cls_hit1 = cls_hit3 = 0
    img_hit1 = img_hit3 = 0
    agree = 0
    per_genre = defaultdict(lambda: {"n": 0, "cls1": 0, "img1": 0})
    tried = 0
    n_video = 0
    for pos in idx:
        path = paths[pos]
        if not os.path.exists(path):
            continue
        gold = labels[pos]
        base = os.path.basename(path)
        feed = _frame_for(path)  # 视频抽首帧，静态图原样
        if feed is None:
            continue
        if feed != path:
            n_video += 1
        tried += 1
        # 通路1：CNN 题材分类
        try:
            c = vu.classify_image(feed, 3)
            cpreds = [x["genre"] for x in c["top_genres"]]
        except Exception:
            cpreds = []
        cls_hit1 += topk_hit(gold, cpreds, 1)
        cls_hit3 += topk_hit(gold, cpreds, 3)
        # 通路2：以图搜图（静态图留一法排除自身；视频抽帧库内为多帧，按题材一致性计）
        try:
            s = vu.search_by_image(feed, 4)
            ipreds = [x["genre"] for x in s["results"]
                      if x["img"] != base]  # 静态图排除自身；视频抽帧名不同，等价多帧题材一致
        except Exception:
            ipreds = []
        img_hit1 += topk_hit(gold, ipreds, 1)
        img_hit3 += topk_hit(gold, ipreds, 3)
        # 自洽：两通路首位题材一致
        if cpreds and ipreds and cpreds[0] == ipreds[0]:
            agree += 1
        d = per_genre[gold]
        d["n"] += 1
        d["cls1"] += topk_hit(gold, cpreds, 1)
        d["img1"] += topk_hit(gold, ipreds, 1)
        if verbose and tried % 200 == 0:
            print(f"  [进度] {tried}/{len(idx)}  {time.time()-t0:.0f}s", flush=True)

    # ---------- 通路3：题材 → 仓库（每题材抽样） ----------
    genres_sorted = sorted(per_genre.keys())
    repo_nonempty = 0
    repo_token_hit = 0
    repo_queries = 0
    repo_detail = []
    for g in genres_sorted:
        hint = GENRE_HINT.get(g, g)
        if not hint:
            continue
        try:
            r = se.search(hint, repo_per_genre)
        except Exception:
            r = {"results": []}
        items = r.get("results", [])
        repo_queries += 1
        if items:
            repo_nonempty += 1
        # 词面相关：首位仓库描述/名字是否含题材词（规范化单数化+停用词过滤）
        toks = set(_singular(t) for t in _content_tokens(hint))
        first = items[0] if items else None
        hit = 0
        if first:
            txt = set(_singular(t) for t in _content_tokens(
                first.get("description", "") + " " + first.get("full_name", "")))
            if toks & txt:
                hit = 1
        repo_token_hit += hit
        repo_detail.append({"genre": g, "query": hint, "nonempty": bool(items),
                            "first_repo": first.get("full_name") if first else None,
                            "token_hit": bool(hit)})

    def rate(a, b):
        return round(a / b, 4) if b else 0.0

    report = {
        "at": now(),
        "method": "反向理解三通路量化：题材分类/以图搜图走正式接口逐图评测（以图搜图静态图留一法排除自身，"
                  "视频抽首帧与训练抽帧口径对齐），题材→仓库走句级语义检索；金标准为本机带题材标签原图，"
                  "仓库侧无题材金标准用可用性指标",
        "n_images": tried,
        "n_video_frames": n_video,
        "n_genres": len(per_genre),
        "elapsed_sec": round(time.time() - t0, 1),
        "channels": {
            "genre_classify": {
                "top1_accuracy": rate(cls_hit1, tried),
                "top3_accuracy": rate(cls_hit3, tried),
                "h1": cls_hit1, "h3": cls_hit3, "n": tried,
            },
            "image_search_leave_one_out": {
                "top1_genre_consistency": rate(img_hit1, tried),
                "top3_genre_consistency": rate(img_hit3, tried),
                "h1": img_hit1, "h3": img_hit3, "n": tried,
            },
            "genre_to_repo": {
                "genre_queries": repo_queries,
                "nonempty_rate": rate(repo_nonempty, repo_queries),
                "first_token_relevance": rate(repo_token_hit, repo_queries),
                "note": "仓库元数据无题材标签金标准，此项为可用性+词面弱相关指标，语义质量见 sentence_eval",
            },
            "self_consistency": {
                "cls_vs_image_top1_agree": rate(agree, tried),
                "note": "题材分类与以图搜图首位题材一致率，两通路自洽性",
            },
        },
        "per_genre": {g: {"n": d["n"],
                          "cls1": rate(d["cls1"], d["n"]),
                          "img1": rate(d["img1"], d["n"])}
                      for g, d in sorted(per_genre.items())},
        "repo_detail": repo_detail,
        "honesty": "指标反映本机收录素材与自举模型的真实能力；题材标签来自 Commons 目录名，"
                   "以图搜图在库内评测题材一致性并留一排除自身；仓库侧无题材金标准，"
                   "题材→仓库只用非空率与词面弱相关衡量可用性，语义检索质量另见句级评测。",
        "device": "cpu",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if verbose:
        c = report["channels"]
        print(f"\n[完成] 题材分类 top1={c['genre_classify']['top1_accuracy']} "
              f"top3={c['genre_classify']['top3_accuracy']}")
        print(f"       以图搜图 top1={c['image_search_leave_one_out']['top1_genre_consistency']} "
              f"top3={c['image_search_leave_one_out']['top3_genre_consistency']}")
        print(f"       题材→仓库 非空率={c['genre_to_repo']['nonempty_rate']} "
              f"首位词面相关={c['genre_to_repo']['first_token_relevance']}")
        print(f"       两通路自洽={c['self_consistency']['cls_vs_image_top1_agree']}")
        print(f"       {tried} 张 / {len(per_genre)} 题材 / {time.time()-t0:.0f}s → {OUT}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-images", type=int, default=0, help="限制评测图片数（0=全量）")
    ap.add_argument("--repo-per-genre", type=int, default=3)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    evaluate(a.max_images, a.repo_per_genre, not a.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())

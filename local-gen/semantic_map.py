#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语义地图可视化：把大脑的理解空间降维到 2D，直观呈现。
- 图1：图片语义地图 —— 976 张真实图片的 64 维视觉特征经 t-SNE 降到 2D，按题材着色。
- 图2：词汇语义地图 —— word2vec 高频词的 128 维向量经 t-SNE 降到 2D，标注代表词。

宪法 v4.5：纯本机 CPU、零外部模型、零积分；只读取本机已落盘的权重/特征/词表，
产出 PNG 与 report.json 可审计。素材与语料留本机，零外传。

诚实边界（正面陈述）：
- 地图是降维投影的二维视图，点间距离反映本机特征空间中的相对关系；
- 图片特征来自卷积自编码器重构学习，词汇向量来自语料共现学习；
- 可视化帮助观察题材/词语的聚散结构，规模与泛化以各引擎报告实测指标为准。
"""
import os, json, argparse
import numpy as np
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "semantic-map")
os.makedirs(OUT, exist_ok=True)


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def tsne_2d(x, seed=42, perplexity=30):
    from sklearn.manifold import TSNE
    n = x.shape[0]
    p = min(perplexity, max(2, n // 4))
    red = TSNE(n_components=2, perplexity=p, random_state=seed, init="pca",
               learning_rate="auto").fit_transform(x)
    return red


def image_map():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    feats = np.load(os.path.join(HERE, "output", "vision-brain", "features.npy"))
    meta = json.load(open(os.path.join(HERE, "output", "vision-brain", "meta.json")))
    paths = meta["paths"]
    genres = meta["meta"]["genres"]
    n_img = len(paths)
    n_aug = meta.get("n_aug", feats.shape[0])
    views = n_aug // n_img
    # 对每张图的多个增强视图取平均，得到单图 64 维特征
    f = feats.reshape(n_img, views, -1).mean(axis=1)
    labels = []
    for p in paths:
        labels.append(os.path.basename(os.path.dirname(p)))
    print(f"[图片地图] {n_img} 张 / {views} 视图 → {f.shape[1]} 维 → 2D")

    red = tsne_2d(f, seed=42)
    uniq = sorted(set(labels))
    cmap = plt.get_cmap("tab20")
    color = {g: cmap(i % 20) for i, g in enumerate(uniq)}
    fig, ax = plt.subplots(figsize=(15, 11), dpi=110)
    for g in uniq:
        idx = [i for i, l in enumerate(labels) if l == g]
        ax.scatter(red[idx, 0], red[idx, 1], s=18, alpha=0.75,
                   color=color[g], label=f"{g} ({len(idx)})", edgecolors="none")
    ax.set_title("Brain Image Semantic Map — t-SNE of visual features by genre",
                 fontsize=14, fontweight="bold")
    ax.set_xlabel("t-SNE dim 1"); ax.set_ylabel("t-SNE dim 2")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=7, ncol=2, framealpha=0.9)
    ax.grid(alpha=0.15)
    plt.tight_layout()
    png = os.path.join(OUT, "image_semantic_map.png")
    plt.savefig(png, bbox_inches="tight")
    plt.close()
    return {"images": n_img, "dim": int(f.shape[1]), "genres": len(uniq),
            "png": os.path.relpath(png, HERE)}


def word_map():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vec = np.load(os.path.join(HERE, "output", "semantic-brain", "vectors.npy"))
    vocab = json.load(open(os.path.join(HERE, "output", "semantic-brain", "vocab.json")))
    # vocab: 词列表，下标即词向量 id（兼容 dict 形式）
    if isinstance(vocab, list):
        items = [(w, i) for i, w in enumerate(vocab) if 0 <= i < vec.shape[0]]
    else:
        if "token2id" in vocab:
            vocab = vocab["token2id"]
        items = [(w, int(i)) for w, i in vocab.items() if 0 <= int(i) < vec.shape[0]]
    # 取频次/长度适中的常见英文词做展示（过滤过长过短与低频符号）
    cand = [(w, i) for w, i in items if 3 <= len(w) <= 14 and w.isalpha()]
    cand = cand[:600]  # 词表顺序按频次，取前 600 高频词
    words = [w for w, i in cand]
    x = vec[[i for w, i in cand]]
    print(f"[词汇地图] {len(words)} 个高频词 / {x.shape[1]} 维 → 2D")

    red = tsne_2d(x, seed=7, perplexity=30)
    fig, ax = plt.subplots(figsize=(16, 12), dpi=110)
    ax.scatter(red[:, 0], red[:, 1], s=8, alpha=0.5, color="#5b8ff9")
    # 标注一批代表性词（语义锚点）
    anchors = ["neural", "network", "deep", "learning", "image", "game", "web",
               "data", "computer", "graph", "learning", "api", "render", "audio",
               "science", "model", "training", "robot", "vision", "color"]
    shown = 0
    for w in anchors:
        if w in words:
            j = words.index(w)
            ax.annotate(w, (red[j, 0], red[j, 1]), fontsize=9, fontweight="bold",
                        color="#d62728",
                        arrowprops=dict(arrowstyle="-", color="#d62728", alpha=0.4, lw=0.6))
            shown += 1
    ax.set_title("Brain Word Semantic Map — t-SNE of word2vec vectors",
                 fontsize=14, fontweight="bold")
    ax.set_xlabel("t-SNE dim 1"); ax.set_ylabel("t-SNE dim 2")
    ax.grid(alpha=0.15)
    plt.tight_layout()
    png = os.path.join(OUT, "word_semantic_map.png")
    plt.savefig(png, bbox_inches="tight")
    plt.close()
    return {"words": len(words), "dim": int(x.shape[1]), "anchors_labeled": shown,
            "png": os.path.relpath(png, HERE)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-images", action="store_true")
    ap.add_argument("--skip-words", action="store_true")
    a = ap.parse_args()
    rep = {"at": now(), "method": "t-SNE(n_components=2, init=pca) 本机 CPU 降维投影",
           "honesty": ("地图是降维投影的二维视图，点间距离反映本机特征空间中的相对关系；"
                       "图片特征来自卷积自编码器重构学习，词汇向量来自语料共现学习，"
                       "规模与泛化以各引擎报告实测指标为准。")}
    if not a.skip_images:
        rep["image_map"] = image_map()
    if not a.skip_words:
        rep["word_map"] = word_map()
    p = os.path.join(OUT, "semantic_map_report.json")
    json.dump(rep, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[完成] 语义地图落盘:", p)


if __name__ == "__main__":
    main()

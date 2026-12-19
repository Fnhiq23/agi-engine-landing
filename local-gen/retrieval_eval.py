#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检索质量量化评测：以文搜图 / 以图搜图 / 题材识别 的真实指标

把过去只做定性 demo 的三条通路量化成可审计指标（在收录素材上评测）：
  · 以文搜图 recall@1 / recall@3：题材词检索，Top-N 图片题材命中该词的比例
  · 以图搜图 recall@1 / recall@3：每张图视觉近邻中同题材图片占比
  · 题材分类 Top1 准确率：CNN 分类头在收录素材上的预测一致率

宪法 v4.5：纯本机 CPU 自举，零外部模型/预训练权重/积分，指标落盘可审计。
诚实边界：评测在【本机收录素材】内进行（含训练集内样本），反映模型对已收录内容的理解一致性，
不代表开放世界泛化精度；素材规模与题材分布见各引擎训练报告。

用法：
  python3.11 retrieval_eval.py
  python3.11 retrieval_eval.py --out output/eval/retrieval_eval_report.json
"""
import os, sys, json, argparse
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import torch
import torch.nn.functional as F

TZ = timezone(timedelta(hours=8))
OUT = os.path.join(HERE, "output", "eval")
REPORT = os.path.join(OUT, "retrieval_eval_report.json")

# 以文搜图评测词：用题材名（这些词在 word2vec 词表内且对应收录题材）
EVAL_QUERIES = ["cat", "dog", "flower", "mountain", "bird", "ocean", "food", "forest",
                "car", "painting", "brain", "network", "cathedral", "snow", "fractal",
                "data", "chart", "graph", "diagram", "circuit", "microscope", "lab",
                "computer", "chip", "book", "insect", "waterfall", "castle", "bridge",
                "ship", "airplane", "fish", "city", "moon", "sunset"]


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _load_models():
    import crossmodal_understanding as cu
    import vision_understanding as vu
    vecs = np.load(os.path.join(cu.SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(cu.SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    feats = np.load(os.path.join(vu.FEAT))
    vmeta = json.load(open(vu.META, encoding="utf-8"))
    amodel = cu._load_model()
    return cu, vu, vecs, w2i, feats, vmeta, amodel


def eval_text2image(vecs, w2i, feats, vmeta, amodel):
    """以文搜图：题材词→投影查询→Top-N 图片题材命中率。"""
    n = len(vmeta["paths"])
    genres = vmeta["meta"]["genres"][:n]
    with torch.no_grad():
        vproj = F.normalize(amodel.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    hits1 = hits3 = total = 0
    detail = {}
    for q in EVAL_QUERIES:
        tv = cu_text_vec(q, vecs, w2i)
        if np.linalg.norm(tv) < 1e-6:
            continue
        with torch.no_grad():
            tp = F.normalize(amodel.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
        sim = vproj @ tp
        top = np.argsort(-sim)
        h1 = 1 if genres[int(top[0])] == q else 0
        h3 = 1 if any(genres[int(i)] == q for i in top[:3]) else 0
        hits1 += h1; hits3 += h3; total += 1
        detail[q] = {"top1": genres[int(top[0])], "hit@1": h1, "hit@3": h3}
    return {"metric": "以文搜图题材命中率", "n_queries": total,
            "recall@1": round(hits1 / total, 4) if total else 0.0,
            "recall@3": round(hits3 / total, 4) if total else 0.0,
            "hits@1": hits1, "hits@3": hits3, "detail": detail}


def cu_text_vec(word, vecs, w2i):
    parts = [p for p in word.split("_") if p]
    vs = [vecs[w2i[p]] for p in parts if p in w2i]
    if not vs:
        vs = [vecs[w2i[c]] for c in word if c in w2i]
    if not vs:
        return np.zeros(vecs.shape[1], dtype=np.float32)
    return np.mean(vs, axis=0).astype(np.float32)


def eval_image_search(vu, vmeta, feats, model=None):
    """以图搜图：每张图融合特征近邻 Top-N 同题材占比，并按题材细分（细化口径）。

    检索特征 = enc 视觉纹理（L2归一化）+ CNN 题材分类头概率，内容驱动、纯本机。
    """
    n = len(vmeta["paths"])
    if model is None:
        model, _ = vu._load_model()
    # 检索期二级维度：原图簇内视觉子型硬标签（若有），提供正交细粒度信号
    sub_lab = vu._load_subtype_labels(n)
    bank = vu.retrieval_vector(model, feats[:n], sub_lab)
    bn = bank / (np.linalg.norm(bank, axis=1, keepdims=True) + 1e-9)
    sim = bn @ bn.T
    np.fill_diagonal(sim, -1)
    genres = vmeta["meta"]["genres"]
    # 全局
    hit1 = hit3 = 0
    # 按题材细分：{g: [h1, h3, total]}
    per = {}
    for i in range(n):
        g = genres[i]
        order = np.argsort(-sim[i])
        h1 = 1 if genres[int(order[0])] == g else 0
        h3 = 1 if any(genres[int(j)] == g for j in order[:3]) else 0
        hit1 += h1; hit3 += h3
        per.setdefault(g, [0, 0, 0])
        per[g][0] += h1; per[g][1] += h3; per[g][2] += 1
    per_genre = {g: {"n": v[2], "recall@1": round(v[0]/v[2], 4),
                     "recall@3": round(v[1]/v[2], 4)}
                 for g, v in sorted(per.items(), key=lambda kv: kv[1][0]/kv[1][2])}
    method = "enc视觉纹理+CNN题材分类头概率融合（内容驱动）"
    if sub_lab is not None:
        method += "+簇内视觉子型硬标签（检索期二级头）"
    return {"n_images": n, "method": method,
            "recall@1": round(hit1 / n, 4), "recall@3": round(hit3 / n, 4),
            "hits1": int(hit1), "hits3": int(hit3), "per_genre": per_genre}


def eval_image_search_heldout(vu, vmeta, feats, model=None, ratio=0.7, seed=42):
    """留出集泛化评测：按题材分层切分 gallery/query，查询图不在库中。

    与库内 self-match 的区别：查询图是库外新图，自己的子型标签不可用，
    借用题材一致的最近邻库图子型（与 search_by_image 线上口径一致）。
    这样量化的是"拿一张库外新图查库"的真实能力，避免 self-match 虚高。
    """
    n = len(vmeta["paths"])
    if model is None:
        model, _ = vu._load_model()
    genres = np.array(vmeta["meta"]["genres"][:n])
    f = feats[:n]
    sub_lab = vu._load_subtype_labels(n)

    rng = np.random.RandomState(seed)
    gal, qry = [], []
    for gg in sorted(set(genres)):
        idx = np.where(genres == gg)[0]
        idx = idx[rng.permutation(len(idx))]
        k = max(1, int(len(idx) * ratio))
        if len(idx) - k < 1:
            k = len(idx) - 1
        gal.extend(idx[:k]); qry.extend(idx[k:])
    gal = np.array(gal); qry = np.array(qry)

    # 借子型：统一用无子型口径找最近邻，题材一致才借（线上同款策略）
    gal_base = vu.retrieval_vector(model, f[gal], None)
    gbn = gal_base / (np.linalg.norm(gal_base, axis=1, keepdims=True) + 1e-9)
    q_base = vu.retrieval_vector(model, f[qry], None)
    qbn = q_base / (np.linalg.norm(q_base, axis=1, keepdims=True) + 1e-9)
    with torch.no_grad():
        q_prob = torch.softmax(model.cls(torch.tensor(f[qry].astype(np.float32))), dim=1).numpy()
    q_top1 = [vu.GENRES[int(t)] for t in np.argmax(q_prob, axis=1)]
    q_lab = np.full(len(qry), -1, dtype=np.int64)
    if sub_lab is not None:
        order = np.argsort(-(qbn @ gbn.T), axis=1)
        for j in range(len(qry)):
            for k in order[j]:
                if genres[gal[k]] == q_top1[j]:
                    q_lab[j] = sub_lab[gal[k]]
                    break

    bank = vu.retrieval_vector(model, f[gal], sub_lab[gal] if sub_lab is not None else None)
    bn = bank / (np.linalg.norm(bank, axis=1, keepdims=True) + 1e-9)
    qb = vu.retrieval_vector(model, f[qry], q_lab)
    qn = qb / (np.linalg.norm(qb, axis=1, keepdims=True) + 1e-9)
    sim = qn @ bn.T

    hit1 = hit3 = 0
    per = {}
    borrowed_ok = int((q_lab >= 0).sum())
    for j in range(len(qry)):
        o = np.argsort(-sim[j]); g = genres[qry[j]]
        h1 = int(genres[gal[o[0]]] == g)
        h3 = int(any(genres[gal[k]] == g for k in o[:3]))
        hit1 += h1; hit3 += h3
        per.setdefault(g, [0, 0, 0]); per[g][0] += h1; per[g][1] += h3; per[g][2] += 1
    per_genre = {g: {"n": v[2], "recall@1": round(v[0]/v[2], 4),
                     "recall@3": round(v[1]/v[2], 4)}
                 for g, v in sorted(per.items(), key=lambda kv: kv[1][0]/kv[1][2])}
    return {"metric": "留出集泛化以图搜图（查询图不在库中）", "split_ratio": ratio, "seed": seed,
            "n_gallery": len(gal), "n_query": len(qry), "borrowed_subtype": borrowed_ok,
            "recall@1": round(hit1/len(qry), 4), "recall@3": round(hit3/len(qry), 4),
            "hits1": int(hit1), "hits3": int(hit3), "per_genre": per_genre,
            "method": "enc视觉纹理+CNN题材概率+簇内子型（题材一致过滤借用最近邻）"}


def eval_classify(vu, feats, vmeta):
    """题材分类 Top1 准确率：CNN 分类头在收录素材上的预测一致率（训练集内）。"""
    model, genres = vu._load_model()
    n = len(vmeta["paths"])
    # enc 已把增强内嵌在 features；这里对原始 n 张重新过 enc→cls
    with torch.no_grad():
        # features 已是 enc 输出，直接接分类头
        logits = model.cls(torch.tensor(feats[:n].astype(np.float32)))
        pred = torch.argmax(logits, dim=1).numpy()
    truth_genres = vmeta["meta"]["genres"][:n]
    gi = {g: i for i, g in enumerate(genres)}
    truth = np.array([gi.get(g, len(genres)-1) for g in truth_genres])
    acc = float((pred == truth).mean())
    return {"top1_accuracy": round(acc, 4), "n_images": n, "n_classes": len(genres)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=REPORT)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    cu, vu, vecs, w2i, feats, vmeta, amodel = _load_models()

    print("[评测] 以文搜图...")
    t2i = eval_text2image(vecs, w2i, feats, vmeta, amodel)
    print(f"  recall@1={t2i['recall@1']} recall@3={t2i['recall@3']} ({t2i['hits@1']}/{t2i['n_queries']})")
    print("[评测] 以图搜图（库内 self-match）...")
    i2i = eval_image_search(vu, vmeta, feats)
    print(f"  recall@1={i2i['recall@1']} recall@3={i2i['recall@3']} ({i2i['hits1']}/{i2i['n_images']})")
    print("[评测] 以图搜图（留出集泛化，查询图在库外）...")
    i2i_ho = eval_image_search_heldout(vu, vmeta, feats)
    print(f"  recall@1={i2i_ho['recall@1']} recall@3={i2i_ho['recall@3']} "
          f"({i2i_ho['hits1']}/{i2i_ho['n_query']}, gallery={i2i_ho['n_gallery']})")
    print("[评测] 题材识别...")
    cls = eval_classify(vu, feats, vmeta)
    print(f"  top1={cls['top1_accuracy']} ({cls['n_images']} 张 / {cls['n_classes']} 类)")

    report = {
        "at": now(), "method": "本机收录素材内评测，纯 torch CPU，零外部模型",
        "scope": "image_to_image 为库内 self-match（查询图=库图）；image_to_image_heldout 为留出集泛化"
                 "（查询图在库外，按题材分层切分，子型借题材一致的最近邻），后者更贴近真实以图搜图场景。",
        "text_to_image": t2i, "image_to_image": i2i,
        "image_to_image_heldout": i2i_ho, "genre_classify": cls,
        "sources": {"word_vectors": "semantic_word2vec", "vision_features": "vision_understanding",
                    "crossmodal_align": "crossmodal_understanding"},
    }
    json.dump(report, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[落盘] {a.out}")


if __name__ == "__main__":
    main()

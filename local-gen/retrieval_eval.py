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


def eval_synonym_generalization(cu_text_vec_fn, vecs, w2i, feats, vmeta, amodel):
    """语义泛化评测：题材名 / 训练同义词 / 词典外迁移词 三档以文搜图命中率。

    口径修正（v210）：SYN_HELD 从未进词向量共现注入、从未进 crossmodal 对齐正对，
    是真正的"词典外迁移词"；v209 的 transfer 词（kitten/canine 等）其实在训练词典内，
    口径不纯。本版迁移档 = SYN_HELD + 形态变体，并给出多策略对比（形态还原有效）。
    """
    import crossmodal_understanding as cu
    from synonym_lexicon import SYN_TRAIN, SYN_HELD, MORPH_VARIANTS, GENRE_SYNONYMS
    n = len(vmeta["paths"])
    genres = vmeta["meta"]["genres"][:n]
    with torch.no_grad():
        vproj = F.normalize(amodel.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()

    # v214：评测口径收敛到 QueryTemplate 单一真相源，与正式 search() 完全一致。
    # 主口径含：形态还原+词典语义锚定(auto) → 题材名条件自校正 → 题材视觉质心二次校正。
    # norm_fn 仅用于策略对比（直查/形态还原基线），跳过所有校正。
    tpl = cu._get_template(vecs, w2i)
    centroid = cu._get_centroids(feats, vmeta)

    def txt_project_fn(v):
        with torch.no_grad():
            return F.normalize(amodel.txt(torch.tensor(np.asarray(v, dtype=np.float32)).unsqueeze(0)), dim=1).numpy()[0]

    def probe(word, target, norm_fn=None):
        if norm_fn is None:
            tv = cu.anchored_text_vec(word, vecs, w2i)
        else:
            tv = norm_fn(word)
        if np.linalg.norm(tv) < 1e-6:
            return 0, 0
        with torch.no_grad():
            tp = F.normalize(amodel.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
        sim = vproj @ tp
        top = np.argsort(-sim)
        if norm_fn is None:
            # 题材名条件自校正（QueryTemplate 单一真相源）
            sim, top = tpl.genre_correct([word], tp, vproj, genres,
                                         txt_project_fn, top_k=3)
            # v214：题材视觉质心二次校正（单词查询落错时）
            sim, top = tpl.centroid_correct([word], sim, top, vproj,
                                            genres, centroid, top_k=3)
        return int(genres[int(top[0])] == target), int(any(genres[int(i)] == target for i in top[:3]))

    # 档1：题材名本身
    base = {g: g.replace("_", " ") for g in ["cat", "dog", "flower", "ocean", "car", "bird", "moon", "sunset"]}
    b1 = sum(probe(w, g)[0] for w, g in base.items())
    b3 = sum(probe(w, g)[1] for w, g in base.items())
    # 档2：训练同义词（SYN_TRAIN，进过对齐正对）
    in_words = [(w, g) for g, ws in SYN_TRAIN.items() for w in ws if w in w2i]
    s1 = sum(probe(w, g)[0] for w, g in in_words)
    s3 = sum(probe(w, g)[1] for w, g in in_words)
    # 档3：词典外迁移词（SYN_HELD，从未训练，诚实边界）
    transfer = [(w, g) for g, ws in SYN_HELD.items() for w in ws if w in w2i]
    t1 = sum(probe(w, g)[0] for w, g in transfer)
    t3 = sum(probe(w, g)[1] for w, g in transfer)

    # 多策略对比：形态变体词（词根在 train，变体未见）直查 vs 形态还原
    root2genre = {}
    for g, ws in GENRE_SYNONYMS.items():
        for w in ws:
            root2genre[w] = g
    morph = [(v, root2genre[root]) for root, vs in MORPH_VARIANTS.items()
             for v in vs if root in root2genre]
    morph_all = transfer + morph
    def raw_vec(word):
        # 裸查询：跳过形态还原，直接词表/字符回退（对照基线）
        return cu_text_vec_fn(word, vecs, w2i)
    def lemma_vec(word):
        # 形态还原：变体→词根后取词向量（正式接口策略）
        return cu_text_vec_fn(cu.lemmatize(word, w2i), vecs, w2i)
    d1 = sum(probe(w, g, norm_fn=raw_vec)[0] for w, g in morph_all)       # 裸查询基线
    d3 = sum(probe(w, g, norm_fn=raw_vec)[1] for w, g in morph_all)
    l1 = sum(probe(w, g, norm_fn=lemma_vec)[0] for w, g in morph_all)     # 形态还原
    l3 = sum(probe(w, g, norm_fn=lemma_vec)[1] for w, g in morph_all)
    a1 = sum(probe(w, g)[0] for w, g in morph_all)                          # 词典语义锚定（正式接口）
    a3 = sum(probe(w, g)[1] for w, g in morph_all)
    strategies = {
        "direct": {"n": len(morph_all), "recall@1": round(d1/len(morph_all), 4), "recall@3": round(d3/len(morph_all), 4)},
        "lemmatize": {"n": len(morph_all), "recall@1": round(l1/len(morph_all), 4), "recall@3": round(l3/len(morph_all), 4)},
        "lexicon_anchor": {"n": len(morph_all), "recall@1": round(a1/len(morph_all), 4), "recall@3": round(a3/len(morph_all), 4)},
    }
    return {
        "genre_name": {"n": len(base), "recall@1": round(b1/len(base), 4), "recall@3": round(b3/len(base), 4)},
        "synonym_trained": {"n": len(in_words), "recall@1": round(s1/len(in_words), 4), "recall@3": round(s3/len(in_words), 4)},
        "synonym_transfer": {"n": len(transfer), "recall@1": round(t1/len(transfer), 4), "recall@3": round(t3/len(transfer), 4)},
        "transfer_strategies": strategies,
        "transfer_best": max(strategies.items(), key=lambda kv: kv[1]["recall@1"])[0],
        "method": "三档以文搜图（v214 起评测口径收敛到 QueryTemplate 单一真相源，与正式 search 完全一致）："
                  "形态还原+词典语义锚定(auto, alpha_held=1.0 去raw噪声) → 题材名条件自校正 → "
                  "题材视觉质心二次校正；题材名对齐 / 训练同义泛化 / SYN_HELD词典外迁移；"
                  "迁移档含直查/形态还原/词典语义锚定三策略对比；词典外真OOV仍为诚实边界",
        "centroid_correct": {
            "enabled": True,
            "note": "v214：单词查询锚定后 top1 落错题材时，用题材视觉质心（本机库图投影均值）"
                    "在共享空间重排；训练词/题材名/范围外词零副作用。题材级语义导航，非细粒度实例检索。",
        },
    }


def eval_image_search_heldout_multiseed(vu, vmeta, feats, seeds=(1, 7, 42, 123, 2024)):
    """留出集多 seed 均值评测：消除单次切分的随机性，指标更稳健。"""
    runs = [eval_image_search_heldout(vu, vmeta, feats, seed=s) for s in seeds]
    r1 = np.mean([r["recall@1"] for r in runs])
    r3 = np.mean([r["recall@3"] for r in runs])
    return {"metric": "留出集泛化以图搜图（多seed均值）", "seeds": list(seeds),
            "recall@1": round(float(r1), 4), "recall@3": round(float(r3), 4),
            "recall@1_std": round(float(np.std([r["recall@1"] for r in runs])), 4),
            "recall@3_std": round(float(np.std([r["recall@3"] for r in runs])), 4),
            "per_seed": [{"seed": r["seed"], "recall@1": r["recall@1"], "recall@3": r["recall@3"]}
                         for r in runs],
            "method": "5 seed 分层切分，查询图在库外，子型借题材一致最近邻（线上同款）"}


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
    print("[评测] 以图搜图（留出集泛化，查询图在库外，多seed均值）...")
    i2i_ho = eval_image_search_heldout(vu, vmeta, feats, seed=42)
    i2i_hm = eval_image_search_heldout_multiseed(vu, vmeta, feats)
    print(f"  seed42 recall@1={i2i_ho['recall@1']} recall@3={i2i_ho['recall@3']} "
          f"({i2i_ho['hits1']}/{i2i_ho['n_query']}, gallery={i2i_ho['n_gallery']})")
    print(f"  5seed均值 recall@1={i2i_hm['recall@1']}±{i2i_hm['recall@1_std']} "
          f"recall@3={i2i_hm['recall@3']}±{i2i_hm['recall@3_std']}")
    print("[评测] 语义泛化（题材名/训练同义词/词典外迁移）...")
    syn = eval_synonym_generalization(cu_text_vec, vecs, w2i, feats, vmeta, amodel)
    print(f"  题材名 r@1={syn['genre_name']['recall@1']} "
          f"训练同义词 r@1={syn['synonym_trained']['recall@1']} "
          f"迁移词 r@1={syn['synonym_transfer']['recall@1']}")
    print(f"  迁移策略对比: " + ", ".join(
        f"{k}={v['recall@1']}/{v['recall@3']}" for k, v in syn['transfer_strategies'].items())
        + f" (最优={syn['transfer_best']})")
    print("[评测] 题材识别...")
    cls = eval_classify(vu, feats, vmeta)
    print(f"  top1={cls['top1_accuracy']} ({cls['n_images']} 张 / {cls['n_classes']} 类)")

    report = {
        "at": now(), "method": "本机收录素材内评测，纯 torch CPU，零外部模型",
        "scope": "image_to_image 为库内 self-match（查询图=库图）；image_to_image_heldout 为留出集泛化"
                 "（查询图在库外，按题材分层切分，子型借题材一致的最近邻），后者更贴近真实以图搜图场景。",
        "text_to_image": t2i, "image_to_image": i2i,
        "image_to_image_heldout": i2i_ho, "image_to_image_heldout_multiseed": i2i_hm,
        "synonym_generalization": syn, "genre_classify": cls,
        "sources": {"word_vectors": "semantic_word2vec", "vision_features": "vision_understanding",
                    "crossmodal_align": "crossmodal_understanding"},
        "honesty": "以文搜图/以图搜图为库内和留出集口径；题材名/训练同义词/迁移词三档含词典外迁移，OOV 真词表外样本保持原生，属诚实边界。",
        "boundary_and_handling": [
            {"defect": "词典外真 OOV 查询无题材可锚",
             "handling": "保持原生词向量，记为数据本质边界（见 synonym_generalization）"},
            {"defect": "image_to_image 为库内 self-match，与真实库外查询有差距",
             "handling": "补 image_to_image_heldout 留出集口径，5 seed 均值更贴近真实场景"},
        ],
    }
    json.dump(report, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[落盘] {a.out}")


if __name__ == "__main__":
    main()

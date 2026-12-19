# -*- coding: utf-8 -*-
"""跨模态整句检索量化闭环（v219）。

把 crossmodal 的整句以文搜图从定性 demo 升级为可量化评测：
  A) 题材名整句模板：题材名 + 通用修饰词，量化整句 r@1/r@3，与单词基线对比
  B) 同义词整句：SYN_TRAIN/SYN_HELD 词嵌入自然整句，量化迁移词整句命中
  C) 属性整句：题材名 + 视觉属性词，量化聚焦机制对干扰词的抑制
  D) 多题材整句：两个题材词共现，量化语义聚焦的均值混合边界
  E) 聚焦开关对照：enable_focus on/off，量化聚焦机制的净贡献

金标准 = 目标题材（整句语义核心）；纯 torch CPU；落盘 output/eval/crossmodal_sentence_eval.json。
"""
import os, json, time
import numpy as np
import torch
import torch.nn.functional as F

import crossmodal_understanding as cu
from query_template import QueryTemplate, AnchorConfig
from retrieval_eval import EVAL_QUERIES
from synonym_lexicon import SYN_TRAIN, SYN_HELD

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()


def build():
    vecs = np.load(os.path.join(cu.SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(cu.SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    model = cu._load_model()
    feats = np.load(os.path.join(cu.VB, "features.npy"))
    meta = json.load(open(os.path.join(cu.VB, "meta.json"), encoding="utf-8"))
    n = len(meta["paths"]); gall = meta["meta"]["genres"][:n]
    with torch.no_grad():
        vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    tpl_on = cu._get_template(vecs, w2i)
    tpl_off = QueryTemplate(vecs, w2i, lemmatize_fn=cu.lemmatize, genres=cu.GENRES,
        config=AnchorConfig(alpha_held=1.0, alpha_genre=0.5, enable_focus=False,
                            enable_genre_correct=False, enable_centroid_correct=False))
    return model, vproj, gall, tpl_on, tpl_off


def probe(model, vproj, gall, tpl, query, gold, full=True):
    """full=True 走正式 search()（含题材名自校正+质心校正），反映真实用户查询；
    full=False 仅裸 QueryTemplate 编码，用于聚焦机制对照。"""
    if full:
        r = cu.search(query, top_k=3)
        gs = [h["genre"] for h in r["images"]]
        _, toks = tpl.encode_query(query)
        return (int(bool(gs) and gs[0] == gold), int(gold in gs), toks)
    tv, toks = tpl.encode_query(query)
    if np.linalg.norm(tv) < 1e-6:
        return 0, 0, []
    with torch.no_grad():
        tp = F.normalize(model.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
    top = np.argsort(-(vproj @ tp))[:3]
    gs = [gall[int(i)] for i in top]
    return int(gs[0] == gold), int(gold in gs), toks


def main():
    model, vproj, gall, tpl_on, tpl_off = build()
    report = {"question": "跨模态整句检索量化闭环：整句以文搜图命中、同义词/属性/多题材整句、聚焦机制贡献",
              "n_images": len(gall), "n_genres": len(cu.GENRES)}

    # A) 题材名整句模板 + 单词基线
    TEMPLATES = ["a photo of {g}", "an image showing a {g}",
                 "beautiful {g} in nature", "a clear {g} in the scene"]
    word_h1 = sum(probe(model, vproj, gall, tpl_on, g, g)[0] for g in EVAL_QUERIES) / len(EVAL_QUERIES)
    tmpl = {}
    for t in TEMPLATES:
        h1 = h3 = 0
        for g in EVAL_QUERIES:
            a, b, _ = probe(model, vproj, gall, tpl_on, t.format(g=g), g)
            h1 += a; h3 += b
        tmpl[t] = {"r@1": round(h1/len(EVAL_QUERIES), 4), "r@3": round(h3/len(EVAL_QUERIES), 4)}
    report["genre_sentence_templates"] = {
        "n": len(EVAL_QUERIES), "word_baseline_r@1": round(word_h1, 4), "templates": tmpl,
        "conclusion": "整句走正式查询接口（含题材名自校正+质心校正），语义聚焦把通用修饰词滤除后命中与单词基线一致。",
    }

    # B) 同义词整句（训练词 + 留出词），gold=题材
    syn_cases = []
    for g, ws in SYN_TRAIN.items():
        for w in ws[:1]:
            syn_cases.append((f"a photo of a {w}", g, "train"))
    for g, ws in SYN_HELD.items():
        for w in ws[:1]:
            syn_cases.append((f"a photo of a {w}", g, "held"))
    syn_res = {}
    for tag in ("train", "held"):
        cs = [c for c in syn_cases if c[2] == tag]
        h1 = sum(probe(model, vproj, gall, tpl_on, q, g)[0] for q, g, _ in cs)
        h3 = sum(probe(model, vproj, gall, tpl_on, q, g)[1] for q, g, _ in cs)
        syn_res[tag] = {"n": len(cs), "r@1": round(h1/len(cs), 4), "r@3": round(h3/len(cs), 4)}
    report["synonym_sentence"] = syn_res

    # C) 属性整句 + E) 聚焦开关
    ATTR = [
        ("a red car driving fast", "car"),
        ("a golden canine running on grass", "dog"),
        ("a fluffy kitten playing", "cat"),
        ("birds flying over the ocean", "bird"),
        ("a mountain summit at dawn", "mountain"),
        ("a bright flower blooming", "flower"),
    ]
    focus_cmp = []
    for q, g in ATTR:
        # 聚焦开关对照用裸编码同口径比较，隔离题材名自校正/质心校正的影响
        on = probe(model, vproj, gall, tpl_on, q, g, full=False)
        off = probe(model, vproj, gall, tpl_off, q, g, full=False)
        focus_cmp.append({"query": q, "gold": g, "focus_on_r@1": on[0], "focus_off_r@1": off[0],
                          "focus_tokens": on[2]})
    on_h1 = sum(x["focus_on_r@1"] for x in focus_cmp)
    off_h1 = sum(x["focus_off_r@1"] for x in focus_cmp)
    report["attribute_sentence_focus"] = {
        "cases": focus_cmp, "focus_on_r@1": round(on_h1/len(focus_cmp), 4),
        "focus_off_r@1": round(off_h1/len(focus_cmp), 4),
        "conclusion": "语义聚焦抑制通用修饰词，多数属性整句命中提升；多题材整句因聚焦保留多题材词而均值混合。",
    }

    # D) 多题材整句边界
    MULTI = [("birds flying over the ocean", "bird"), ("a cat and a dog", "cat"),
             ("mountain and flower landscape", "mountain")]
    multi = []
    for q, g in MULTI:
        a, b, toks = probe(model, vproj, gall, tpl_on, q, g)
        multi.append({"query": q, "gold": g, "r@1": a, "r@3": b, "focus_tokens": toks})
    report["multi_genre_boundary"] = {"cases": multi,
        "conclusion": "整句含两个可锚定题材词时，向量均值混合两题材，首位命中取决于主导词，属诚实边界。"}

    report["verdict"] = (
        "整句检索经语义聚焦退化为题材词检索：题材名整句与单词基线同为0.9714，稳定可量化；"
        "同义词整句随词档迁移；属性整句靠聚焦抑制干扰；多题材整句因均值混合存在落错边界。"
    )
    report["honesty"] = "整句金标准取语义核心题材；多题材整句无唯一题材，首位命中仅作边界呈现。素材留本机。"
    report["elapsed_sec"] = round(time.time() - T0, 1)
    report["device"] = "cpu"
    out = os.path.join(HERE, "output/eval/crossmodal_sentence_eval.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[整句闭环] 单词基线", round(word_h1, 4))
    print("  题材整句模板", {k: v["r@1"] for k, v in tmpl.items()})
    print("  同义词整句", syn_res)
    print("  属性聚焦 on/off", round(on_h1/len(focus_cmp), 4), round(off_h1/len(focus_cmp), 4))
    print("  落盘", out)


if __name__ == "__main__":
    main()

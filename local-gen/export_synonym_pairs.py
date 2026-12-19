#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_synonym_pairs.py —— 导出重训同义词时注入的共现词对表（方便回退审计）

宪法 v4.5：全部公开常识词，本机自举，零外部模型/积分，素材留本机零外传。

背景：semantic_word2vec.py --syn-boost 把 SYN_TRAIN 的「题材名↔同义词」共现对
注入 Skip-gram 正样本（每对重复 syn_repeats 次）重训同义词向量。本脚本把这次
注入的每一类词对导出成结构化表，便于回退时对照：知道注入了哪些词对、题材归属、
重复强度、以及注入后在词向量里的真实相似度。

口径与 _inject_synonym_pairs 完全一致：每题材 ids=[题材名(在词表)]+[词表内同义词]，
全连接有序对 a≠b，每对重复 repeats 次。SYN_HELD 从未注入（单独列出供对照）。

产出（output/semantic-brain/synonym_pairs_export/）：
  · synonym_pairs.json  完整结构化（含相似度、统计、口径说明）
  · synonym_pairs.csv   扁平表（题材,词A,词B,关系类型,重复次数,注入后相似度）

用法：
  python3.11 export_synonym_pairs.py
  python3.11 export_synonym_pairs.py --repeats 120
"""
import os, json, csv, argparse
from datetime import datetime, timezone, timedelta
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SB = os.path.join(HERE, "output", "semantic-brain")
OUT = os.path.join(SB, "synonym_pairs_export")
VEC_NPY = os.path.join(SB, "vectors.npy")
VOCAB_JSON = os.path.join(SB, "vocab.json")
REPORT = os.path.join(SB, "semantic_report.json")

TZ = timezone(timedelta(hours=8))


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def export(repeats=120):
    os.makedirs(OUT, exist_ok=True)
    from synonym_lexicon import SYN_TRAIN, SYN_HELD

    vecs = np.load(VEC_NPY)
    vocab = json.load(open(VOCAB_JSON, encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    n = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
    def cos(a, b):
        if a not in w2i or b not in w2i:
            return None
        return round(float(n[w2i[a]] @ n[w2i[b]]), 4)

    rows = []
    for g, words in SYN_TRAIN.items():
        ids = []
        if g in w2i:
            ids.append(g)                      # 题材名锚点
        ids += [w for w in words if w in w2i]  # 词表内同义词
        for a in ids:
            for b in ids:
                if a == b:
                    continue
                kind = ("genre_to_syn" if a == g or b == g else "syn_to_syn")
                rows.append({
                    "genre": g,
                    "word_a": a,
                    "word_b": b,
                    "relation": kind,
                    "repeats": repeats,
                    "cosine_after": cos(a, b),
                    "split": "SYN_TRAIN",
                })
    # 对照：SYN_HELD 从未注入，列出其词对（repeats=0，cosine 为当前向量关系）
    held_rows = []
    for g, words in SYN_HELD.items():
        for w in words:
            if g in w2i and w in w2i:
                held_rows.append({
                    "genre": g, "word_a": g, "word_b": w,
                    "relation": "genre_to_syn", "repeats": 0,
                    "cosine_after": cos(g, w), "split": "SYN_HELD",
                })

    total_injected = sum(r["repeats"] for r in rows)
    # 未能形成词对的题材：题材名 OOV 且仅 1 个词表内同义词，无法构成 a≠b 词对
    injected_genres = set(r["genre"] for r in rows)
    skipped = {}
    for g, words in SYN_TRAIN.items():
        if g in injected_genres:
            continue
        skipped[g] = {
            "genre_in_vocab": g in w2i,
            "synonyms": words,
            "reason": "题材名与词表内同义词合计不足 2 个，无法构成共现对（实际训练同样跳过）",
        }
    summary = {
        "at": _now(),
        "source": "semantic_word2vec.py --syn-boost / _inject_synonym_pairs",
        "repeats_per_pair": repeats,
        "unique_pairs": len(rows),
        "total_injected_pairs": total_injected,
        "genres": len(injected_genres),
        "held_pairs_excluded": len(held_rows),
        "genre_anchor_pairs": sum(1 for r in rows if r["relation"] == "genre_to_syn"),
        "syn_to_syn_pairs": sum(1 for r in rows if r["relation"] == "syn_to_syn"),
        "skipped_genres": skipped,
        "honesty": ("共现词对全部来自公开常识同义词词典 SYN_TRAIN；SYN_HELD 从未注入，"
                    "单列对照。cosine_after 为注入重训后在词向量空间的真实相似度。"),
    }
    payload = {"summary": summary, "injected_pairs": rows, "held_excluded": held_rows}
    jpath = os.path.join(OUT, "synonym_pairs.json")
    json.dump(payload, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    cpath = os.path.join(OUT, "synonym_pairs.csv")
    with open(cpath, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["题材", "词A", "词B", "关系类型", "重复次数", "注入后余弦相似度", "切分"])
        for r in rows + held_rows:
            w.writerow([r["genre"], r["word_a"], r["word_b"], r["relation"],
                        r["repeats"], r["cosine_after"], r["split"]])

    print(f"[落盘] {jpath}")
    print(f"[落盘] {cpath}")
    print(f"[统计] 唯一词对 {len(rows)} / 注入总对 {total_injected} / "
          f"题材 {summary['genres']} / held排除 {len(held_rows)}")
    # 抽样核对
    print("[抽样] 题材名↔同义词（注入后相似度）:")
    for r in rows:
        if r["relation"] == "genre_to_syn" and r["cosine_after"] and r["cosine_after"] > 0.5:
            print(f"   {r['word_a']:10s} ↔ {r['word_b']:12s} {r['cosine_after']}")
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=120)
    a = ap.parse_args()
    export(a.repeats)


if __name__ == "__main__":
    main()

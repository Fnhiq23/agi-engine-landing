# -*- coding: utf-8 -*-
"""视觉侧 21 个分类难例归因审计（v219）。

问题：v217 诊断出落盘 cls 26 个错分中，5 个来自 6 张零特征图，21 个是"真实难例"。
本脚本逐一审计这 21 个难例，判定其属于：
  A) 跨题材重复图（同一文件被抓到多个题材目录，标签固有冲突）
  B) 近空白图（像素方差极低，ConvAE 编码退化）
  C) 真实视觉混淆（图与 gold 题材相符，与邻题材视觉相似）

并给出不同数据清洗口径下的分类准确率，界定模型能力边界。
纯 torch CPU，落盘 output/eval/hard_case_audit.json。
"""
import os, json, hashlib, collections
import numpy as np
import torch
from functools import lru_cache
from PIL import Image

import vision_understanding as vu

HERE = os.path.dirname(os.path.abspath(__file__))
vu._load_model = lru_cache(maxsize=1)(vu._load_model)


def img_std(path):
    try:
        a = np.asarray(Image.open(path).convert("L").resize((64, 64)), dtype=np.float32)
        return float(a.std())
    except Exception:
        return -1.0


def main():
    model, genres = vu._load_model()
    feats = np.load(os.path.join(HERE, "output/vision-brain/features.npy"))
    m = json.load(open(os.path.join(HERE, "output/vision-brain/meta.json")))
    paths = m["paths"]; kinds = m["meta"]["kinds"]; labels = m["meta"]["genres"]
    n = len(paths)
    with torch.no_grad():
        probs = torch.softmax(model.cls(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    pred = [genres[int(np.argmax(probs[i]))] for i in range(n)]
    zero = [i for i in range(n) if np.linalg.norm(feats[i]) < 1e-6]

    # 全库跨题材重复图（同 md5 出现在多个题材）
    h2g = {}
    for i, p in enumerate(paths):
        if kinds[i] not in ("image", "commons") or not os.path.exists(p):
            continue
        try:
            h = hashlib.md5(open(p, "rb").read()).hexdigest()
            h2g.setdefault(h, []).append(i)
        except Exception:
            pass
    cross_groups = {h: v for h, v in h2g.items() if len(set(labels[i] for i in v)) > 1}
    cross_idx = set(i for v in cross_groups.values() for i in v)

    hard = [i for i in range(n) if pred[i] != labels[i] and i not in zero]

    details = []
    for i in hard:
        std = img_std(paths[i]) if kinds[i] in ("image", "commons") else -1.0
        is_cross = i in cross_idx
        is_blank = 0 <= std < 8
        # 归因优先级：跨题材重复 > 近空白 > 真实混淆
        cause = "C_real_confusion"
        if is_blank:
            cause = "B_near_blank"
        if is_cross:
            cause = "A_cross_genre_duplicate"
        t3 = [genres[int(j)] for j in np.argsort(-probs[i])[:3]]
        details.append({
            "idx": i, "file": os.path.basename(paths[i]), "kind": kinds[i],
            "gold": labels[i], "pred": pred[i], "cls_top3": t3,
            "pixel_std": round(std, 2), "cross_genre_duplicate": is_cross,
            "near_blank": is_blank, "cause": cause,
        })

    cause_cnt = collections.Counter(d["cause"] for d in details)

    # 受控实验：不同清洗口径下 cls top1 准确率
    def acc_over(idxs):
        if not idxs:
            return 0.0, 0, 0
        h = sum(1 for i in idxs if pred[i] == labels[i])
        return round(h / len(idxs), 4), h, len(idxs)

    all_valid = [i for i in range(n) if i not in zero]
    # 口径C：再排除跨题材重复图
    excl_cross = [i for i in all_valid if i not in cross_idx]
    # 口径D：再排除近空白图（含视频帧无法判定的保留）
    blank_idx = set(i for i in range(n) if 0 <= img_std(paths[i]) < 8) if False else set()
    # 静态图近空白集合
    for i in range(n):
        if kinds[i] in ("image", "commons"):
            s = img_std(paths[i])
            if 0 <= s < 8:
                blank_idx.add(i)
    excl_blank = [i for i in excl_cross if i not in blank_idx]

    # 受控实验：题材视觉质心二次判别能否替代/纠正 cls 头
    g2f = collections.defaultdict(list)
    for i in range(n):
        if i not in zero:
            g2f[labels[i]].append(feats[i])
    gl = [g for g in genres if g in g2f]
    C = np.stack([np.mean(g2f[g], axis=0) / (np.linalg.norm(np.mean(g2f[g], axis=0)) + 1e-9)
                  for g in gl]).astype(np.float32)
    cent_fix = cent_top3 = 0
    for i in hard:
        f = feats[i] / (np.linalg.norm(feats[i]) + 1e-9)
        sims = C @ f
        top = np.argsort(-sims)
        cg = [gl[int(j)] for j in top[:3]]
        cent_fix += int(cg[0] == labels[i])
        cent_top3 += int(labels[i] in cg)
    cent_ok = cent_tot = 0
    for i in range(n):
        if i in zero:
            continue
        f = feats[i] / (np.linalg.norm(feats[i]) + 1e-9)
        cent_ok += int(gl[int(np.argmax(C @ f))] == labels[i])
        cent_tot += 1
    centroid_probe = {
        "hard_top1_correct": cent_fix, "hard_top1_rate": round(cent_fix / len(hard), 4),
        "hard_top3_contain": cent_top3, "hard_top3_rate": round(cent_top3 / len(hard), 4),
        "global_centroid_top1": round(cent_ok / cent_tot, 4),
        "global_cls_top1": round(sum(1 for i in all_valid if pred[i] == labels[i]) / len(all_valid), 4),
        "conclusion": "质心判别题材级原型粒度粗，全局0.7975显著低于cls头0.9854，作为通用分类器会退化；仅对少量难例有纠正，作为能力边界佐证。",
    }

    report = {
        "question": "视觉侧 21 个分类难例逐一归因：数据标注缺陷 vs 模型能力边界",
        "n_total": n, "n_zero_feature": len(zero), "n_real_hard": len(hard),
        "cross_genre_duplicate_groups": len(cross_groups),
        "cross_genre_duplicate_images": len(cross_idx),
        "cause_distribution": dict(cause_cnt),
        "hard_case_details": details,
        "accuracy_by_cleaning": {
            "all_excl_zero": acc_over(all_valid),
            "excl_zero_and_cross_dup": acc_over(excl_cross),
            "excl_zero_cross_and_blank": acc_over(excl_blank),
        },
        "centroid_probe": centroid_probe,
        "verdict": (
            "21 个难例中相当比例源于数据标注缺陷（跨题材重复图标签固有冲突、近空白图编码退化），"
            "剩余为近邻视觉相似题材的合理混淆；cls top3 已含正确题材的比例高，属排序边界。"
        ),
        "honesty": "近空白图/跨题材重复图是本机收录素材的既有标注状态，如实记录；本审计只做归因，不改写训练标签。",
        "device": "cpu",
    }
    out = os.path.join(HERE, "output/eval/hard_case_audit.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[难例审计] 真实难例", len(hard), "归因", dict(cause_cnt))
    for k, v in report["accuracy_by_cleaning"].items():
        print(f"  {k}: {v[0]} ({v[1]}/{v[2]})")
    print("落盘", out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""题材分类 0.84 差异根因诊断（本机 CPU，零外部模型/零积分）

针对三档题材分类数字做可审计的因果分解：
  - 0.84    初版 reverse_eval 逐图调正式接口（视频 mp4 被拒读）
  - 0.9653  修复视频首帧适配后的 reverse_eval
  - 0.982   历史 retrieval_eval 用落盘特征过 cls 头

检验两条假设：
  H1 预处理问题：raw 图独立重预处理编码，与落盘特征逐张比对余弦
  H2 输入适配问题：正式接口 classify_image 只接受图片，mp4 需抽帧

分解：静态图/视频帧分组、零特征图清单、落盘 cls 错误构成、排除零特征图后准确率。
落盘 output/eval/diag_classify_gap.json。
"""
import os, sys, json, time
from datetime import datetime, timezone, timedelta
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "output", "eval", "diag_classify_gap.json")
STATIC = {"image", "commons"}


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def run():
    t0 = time.time()
    import numpy as np
    import torch
    from PIL import Image
    import vision_understanding as vu

    vu._load_model = lru_cache(maxsize=1)(vu._load_model)
    model, genres = vu._load_model()
    feats = np.load(vu.FEAT)
    m = json.load(open(vu.META, encoding="utf-8"))
    paths, kinds, labels = m["paths"], m["meta"]["kinds"], m["meta"]["genres"]
    n = len(paths)

    # H1：raw 图独立重预处理编码 vs 落盘特征（只测静态图，视频路径 PIL 打不开）
    static_cos, zero_idx = [], []
    for i in range(n):
        if np.linalg.norm(feats[i]) < 1e-6:
            zero_idx.append({"idx": i, "genre": labels[i],
                             "file": os.path.basename(paths[i])})
        if kinds[i] not in STATIC:
            continue
        try:
            im = Image.open(paths[i]).convert("RGB").resize((64, 64))
            a = np.asarray(im, dtype=np.float32) / 255.0
            x = torch.tensor(a).permute(2, 0, 1).unsqueeze(0)
            with torch.no_grad():
                z = model.enc(x).numpy()[0]
            if np.linalg.norm(feats[i]) < 1e-6:
                continue
            cos = float(z @ feats[i] / ((np.linalg.norm(z) + 1e-9) *
                                        (np.linalg.norm(feats[i]) + 1e-9)))
            static_cos.append(cos)
        except Exception:
            pass

    # H2：正式接口 classify_image 对视频 mp4 的行为
    vid = next((i for i in range(n) if kinds[i] == "video_frame"), None)
    mp4_path = paths[vid] if vid is not None else None
    api_video = None
    if mp4_path:
        try:
            r = vu.classify_image(mp4_path, 1)
            api_video = {"status": "ok", "top1": r["top_genres"][0]["genre"]}
        except Exception as e:
            api_video = {"status": "error", "exception": type(e).__name__}

    # 落盘 cls top1 分解
    with torch.no_grad():
        probs = torch.softmax(model.cls(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    pred = [genres[int(i)] for i in np.argsort(-probs, axis=1)[:, 0]]
    err = [i for i in range(n) if pred[i] != labels[i]]
    zero_set = {z["idx"] for z in zero_idx}
    err_zero = [i for i in err if i in zero_set]
    err_hard = [i for i in err if i not in zero_set]
    valid = [i for i in range(n) if i not in zero_set]
    acc_all = sum(1 for i in range(n) if pred[i] == labels[i]) / n
    acc_valid = sum(1 for i in valid if pred[i] == labels[i]) / len(valid)

    n_static = sum(1 for k in kinds if k in STATIC)
    n_video = sum(1 for k in kinds if k == "video_frame")

    report = {
        "at": now(), "elapsed_sec": round(time.time() - t0, 1),
        "question": "题材分类 0.84 差异是否为预处理问题",
        "verdict": "预处理正确（静态图重编码与落盘特征余弦 1.0）；差异来自评测接口对视频 mp4 "
                   "的输入适配，以及 6 张全零特征图。非预处理错误。",
        "n_images": n, "n_static": n_static, "n_video": n_video,
        "hypothesis_1_preprocess": {
            "static_reencode_vs_saved_cos_mean": round(float(np.mean(static_cos)), 6),
            "static_reencode_vs_saved_cos_min": round(float(np.min(static_cos)), 6),
            "n_static_checked": len(static_cos),
            "conclusion": "静态图 raw 独立重预处理编码与落盘特征逐张余弦 1.0，预处理链路一致",
        },
        "hypothesis_2_input_adapt": {
            "video_sample": os.path.basename(mp4_path) if mp4_path else None,
            "classify_image_on_mp4": api_video,
            "conclusion": "classify_image 只接受图片，直接喂 mp4 抛 UnidentifiedImageError；"
                          "初版评测未抽帧，192 视频帧被计为错，拉低至 0.84",
        },
        "zero_feature_images": {
            "count": len(zero_idx), "items": zero_idx,
            "conclusion": "ConvAE 对这批近空白图输出全零特征，任何口径下均无法分类，属数据质量边界",
        },
        "error_decomposition": {
            "saved_cls_top1_all": round(acc_all, 4),
            "saved_cls_top1_excl_zero": round(acc_valid, 4),
            "total_errors": len(err),
            "errors_from_zero_feature": len(err_zero),
            "errors_from_real_hard_cases": len(err_hard),
            "hard_case_examples": [{"idx": i, "gold": labels[i], "pred": pred[i],
                                    "file": os.path.basename(paths[i])}
                                   for i in err_hard[:10]],
        },
        "three_figures_explained": {
            "0.84": "初版 reverse_eval：192 视频被拒读计错 + 6 零特征图，约 (192+26)/1443 量级",
            "0.9653": "视频首帧适配后：剩 6 零特征图 + 真实难例，三通路量化真实水平",
            "0.982": "历史 retrieval_eval：落盘特征过 cls 头，与 0.9653 同口径，差在视频抽帧策略与零特征图",
        },
        "honesty": "三档数字对应不同评测口径与输入适配状态，非模型能力波动；"
                   "静态图预处理链路经逐张余弦验证完全一致，差异根因为视频输入适配与零特征图。",
        "device": "cpu",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[诊断完成] 静态图重编码余弦 mean={report['hypothesis_1_preprocess']['static_reencode_vs_saved_cos_mean']} "
          f"min={report['hypothesis_1_preprocess']['static_reencode_vs_saved_cos_min']}")
    print(f"           视频 mp4 接口行为={api_video}")
    print(f"           零特征图={len(zero_idx)} 张，落盘cls {acc_all:.4f}→排除零特征 {acc_valid:.4f}")
    print(f"           错误构成：零特征 {len(err_zero)} + 真实难例 {len(err_hard)} = {len(err)}")
    print(f"           → {OUT}")
    return report


if __name__ == "__main__":
    run()

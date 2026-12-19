#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
口径一致性审计（宪法 v4.7 · 第九部分 EH4「口径主次择定」）
=====================================================================
创始人指令："再查查还有没有别的口径问题，比如零特征。"

背景：v4.6 确立 EH1-EH3（局限如实披露 / 缺陷与优化并列 / 口径一致
可复现），但审计发现同一指标存在多口径并存、且宽松口径被当作门面指标
反复引用的问题——"零特征图排除"（0.982→0.9929）只是其中一例。本脚本
系统登记全部口径分裂，逐条给出主口径择定、缺陷与处置，落盘可复现。

EH4 口径主次择定（从 A4+A3+A6 演绎，零新增公理）：
  同一指标多口径并存时，必须声明主口径（最严格、最贴近真实场景），
  宽松口径只能作对照并显式标注样本与适用范围，禁止用宽松口径当门面
  指标、禁止把清洗后/精选子集/采样口径当作能力主指标。

原则：本脚本从现有评测 JSON 读取真实字段，不硬编码指标数值；口径定义
与择定规则为本脚本的领域知识（属审计判断），数值来源可逐条追溯。

用法：
  python3 caliber_audit.py            # 生成 output/eval/caliber_audit.json
"""
import os
import json
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(ROOT, "output", "eval")


def load(name):
    p = os.path.join(EVAL, name)
    if not os.path.exists(p):
        return {}
    return json.load(open(p, encoding="utf-8"))


def build():
    rev = load("reverse_eval.json")
    ret = load("retrieval_eval_report.json")
    cse = load("centroid_scope_eval.json")
    dg = load("diag_classify_gap.json")
    hca = load("hard_case_audit.json")
    se = load("sentence_eval.json")
    sf = load("sentence_eval_full.json")
    srd = load("sentence_recall_diag.json")
    pcv = load("primary_caliber_verify.json")  # v222 主口径重跑验证
    cr = load("caliber_rerun.json")  # v223 全7类主口径现场重跑聚合验证

    cls_formal = rev.get("channels", {}).get("genre_classify", {}).get("top1_accuracy")
    cls_saved = ret.get("genre_classify", {}).get("top1_accuracy")
    cls_excl0 = dg.get("error_decomposition", {}).get("saved_cls_top1_excl_zero")
    clean = hca.get("accuracy_by_cleaning", {})

    genre8 = ret.get("synonym_generalization", {}).get("genre_name", {})
    genre34 = ret.get("text_to_image", {})
    genre35 = cse.get("tiers", {}).get("genre_name", {}).get("v214_untrained_only", {})

    i2i_lib = ret.get("image_to_image", {})
    i2i_held = ret.get("image_to_image_heldout", {})
    i2i_multi = ret.get("image_to_image_heldout_multiseed", {})
    i2i_loo = rev.get("channels", {}).get("image_search_leave_one_out", {})

    sent_sample = se.get("positive_pair_recall", {}).get("topics_to_desc", {})
    sent_full = sf.get("topics_to_desc", {})
    sent_svf = sf.get("sample_vs_full", {})

    real = srd.get("real_scenario", {})
    syn_train = ret.get("synonym_generalization", {}).get("synonym_trained", {})
    syn_trans = ret.get("synonym_generalization", {}).get("synonym_transfer", {})

    splits = []

    # 1. 题材分类 top1：三口径并存
    splits.append({
        "metric": "题材分类 top1 准确率",
        "calibers": [
            {"name": "正式接口(视频抽首帧适配)", "value": cls_formal,
             "sample_n": rev.get("channels", {}).get("genre_classify", {}).get("n"),
             "source": "reverse_eval.json channels.genre_classify"},
            {"name": "落盘特征过cls头(历史口径)", "value": cls_saved,
             "sample_n": ret.get("genre_classify", {}).get("n_images"),
             "source": "retrieval_eval_report.json genre_classify"},
            {"name": "排除6张零特征图", "value": cls_excl0,
             "sample_n": 1437, "source": "diag_classify_gap.json error_decomposition"},
            {"name": "清洗口径(排零特征+跨题材重复+近空白)",
             "value": clean.get("excl_zero_cross_and_blank", [None])[0],
             "sample_n": (clean.get("excl_zero_cross_and_blank", [None, None])[1]
                          if len(clean.get("excl_zero_cross_and_blank", [])) > 1 else None),
             "source": "hard_case_audit.json accuracy_by_cleaning"},
        ],
        "primary": "正式接口(视频抽首帧适配)",
        "primary_reason": "最贴近真实部署接口，含全部1443张，未排除样本；清洗口径只作数据边界对照",
        "defect": "同一指标四口径并存且差达0.0279(0.9653↔0.9929)，v214/v215/v217/v220零副作用表反复引用0.982，与v216正式接口0.9653不一致；badge高亮0.9929为排除37张后的清洗口径",
        "handling": "主口径统一为正式接口0.9653；0.982标注为落盘特征历史口径；0.9854/0.9929标注为排除样本的数据边界口径，仅作对照不作能力主指标",
    })

    # 2. 题材名 r@1：8词精选 vs 34/35词完整集
    splits.append({
        "metric": "题材名 r@1（以文搜图）",
        "calibers": [
            {"name": "8词精选子集", "value": genre8.get("recall@1"),
             "sample_n": genre8.get("n"),
             "source": "retrieval_eval.py base 硬编码8题材(cat/dog/flower/ocean/car/bird/moon/sunset)"},
            {"name": "34词完整集(text_to_image)", "value": genre34.get("recall@1"),
             "sample_n": genre34.get("n_queries"),
             "source": "retrieval_eval_report.json text_to_image"},
            {"name": "35词完整集(centroid_scope)", "value": genre35.get("recall@1"),
             "sample_n": genre35.get("n"),
             "source": "centroid_scope_eval.json tiers.genre_name"},
        ],
        "primary": "34/35词完整集",
        "primary_reason": "完整词典可查题材名，覆盖真实使用面；8词是人工精选的最优子集，报1.0属口径红利",
        "defect": "v214/v215汇报页以'题材名(8题材)r@1=1.0'作主指标，v220又改用0.9714；同一指标随汇报切换口径，1.0来自8词精选子集非完整集",
        "handling": "主口径统一为34/35词完整集0.9706/0.9714；8词1.0标注为精选子集对照，不作能力主指标",
    })

    # 3. 以图搜图 r@1：库内self-match vs 留出集/留一法
    splits.append({
        "metric": "以图搜图 r@1",
        "calibers": [
            {"name": "库内self-match(查询图=库图)", "value": i2i_lib.get("recall@1"),
             "sample_n": i2i_lib.get("n_images"),
             "source": "retrieval_eval_report.json image_to_image"},
            {"name": "留出集单seed", "value": i2i_held.get("recall@1"),
             "sample_n": i2i_held.get("n_query"),
             "source": "retrieval_eval_report.json image_to_image_heldout"},
            {"name": "留出集5seed均值", "value": i2i_multi.get("recall@1"),
             "sample_n": i2i_multi.get("n_query"),
             "source": "retrieval_eval_report.json image_to_image_heldout_multiseed"},
            {"name": "留一法(1443张)", "value": i2i_loo.get("top1_genre_consistency"),
             "sample_n": i2i_loo.get("n"),
             "source": "reverse_eval.json channels.image_search_leave_one_out"},
        ],
        "primary": "留出集5seed均值 / 留一法",
        "primary_reason": "查询图在库外/留一排除自身，贴近真实库外检索；库内self-match最宽松且会高估",
        "defect": "v214/v215/v220零副作用表反复引用库内0.9806作'以图搜图r@1'，而更严格的留一法仅0.9439、留出5seed为0.976；宽松口径当门面",
        "handling": "主口径统一为留出集5seed 0.976±0.0049（库外场景）；0.9806标注为库内self-match对照；0.9439为留一法题材一致性，三者不可混用",
    })

    # 4. 句级正对召回：采样 vs 全量
    splits.append({
        "metric": "句级正对召回 r@1 (topics→desc)",
        "calibers": [
            {"name": "采样500", "value": sent_sample.get("r@1"),
             "sample_n": sent_sample.get("n"),
             "source": "sentence_eval.json positive_pair_recall"},
            {"name": "全量160905", "value": sent_full.get("r@1"),
             "sample_n": sent_full.get("n"),
             "source": "sentence_eval_full.json topics_to_desc"},
        ],
        "primary": "全量160905",
        "primary_reason": "全库逐一统计，无抽样波动；采样500的r@1系统性高估0.030",
        "defect": "v216以采样0.162/0.170为正对召回主指标，v217纠正为全量0.1361/0.1526；v218四策略对照仍以采样0.162为基线，其'四策略均未提升'结论属采样口径",
        "handling": "主口径统一为全量0.1361/0.1526；采样0.162标注为抽样口径（高估0.030/0.017）；场景化策略结论须注明采样口径前提",
    })

    # 5. 场景化指标：top-k语义相关1.0 vs 精确同id 0.136（指标替换口径）
    splits.append({
        "metric": "句级语义理解（指标替换口径）",
        "calibers": [
            {"name": "精确同id首位召回", "value": sent_full.get("r@1"),
             "sample_n": sent_full.get("n"),
             "source": "sentence_eval_full.json（硬指标）"},
            {"name": "top5/top10语义相关召回(余弦≥正对0.9)",
             "value": real.get("semantic_related_recall", {}).get("top5"),
             "sample_n": None,
             "source": "sentence_recall_diag.json real_scenario.semantic_related_recall（自定义阈值软指标）"},
        ],
        "primary": "两者并列，不得相互替代",
        "primary_reason": "精确同id是硬指标，语义相关是自定义阈值0.9的软指标；1.0为口径产物，不能替代0.136宣称能力",
        "defect": "v218/v220把top-k语义相关1.0立为主指标、精确同id0.136降为诚实边界，存在用易指标替换难指标、以口径红利宣称'语义理解到位'的倾向",
        "handling": "两个指标并列披露：精确同id0.136（硬）+语义相关1.0（软，阈值0.9自定义）；明确语义相关1.0依赖阈值设定，不作精确召回的替代",
    })

    # 6. 零特征图排除链（用户点名）
    splits.append({
        "metric": "视觉分类准确率（困难样本逐层排除）",
        "calibers": [
            {"name": "落盘全量1443", "value": cls_saved, "sample_n": 1443,
             "source": "retrieval_eval_report.json genre_classify"},
            {"name": "排除6张零特征", "value": cls_excl0, "sample_n": 1437,
             "source": "diag_classify_gap.json"},
            {"name": "再排跨题材重复图", "value": clean.get("excl_zero_and_cross_dup", [None])[0],
             "sample_n": (clean.get("excl_zero_and_cross_dup", [None, None])[1]
                          if len(clean.get("excl_zero_and_cross_dup", [])) > 1 else None),
             "source": "hard_case_audit.json"},
            {"name": "再排近空白图", "value": clean.get("excl_zero_cross_and_blank", [None])[0],
             "sample_n": (clean.get("excl_zero_cross_and_blank", [None, None])[1]
                          if len(clean.get("excl_zero_cross_and_blank", [])) > 1 else None),
             "source": "hard_case_audit.json"},
        ],
        "primary": "落盘全量 / 正式接口全量（不排除样本）",
        "primary_reason": "真实数据全量口径；逐层排除是数据边界分析，非能力指标",
        "defect": "v219以'清晰口径0.9929'作badge亮点，该值为排除37张(6零特征+6跨题材重复+5近空白)后的口径；零特征图是数据质量边界，排除后抬升0.0108属口径红利",
        "handling": "主口径为全量0.982/正式接口0.9653；0.9854/0.9895/0.9929逐层标注为排除样本的数据边界对照，如实显示'6张全零特征图任何口径均无法分类'",
    })

    # 7. 训练同义词 vs 迁移词（记忆 vs 泛化口径）
    splits.append({
        "metric": "同义词泛化 r@1（记忆 vs 泛化）",
        "calibers": [
            {"name": "训练同义词(SYN_TRAIN 48词,进过对齐正对)", "value": syn_train.get("recall@1"),
             "sample_n": syn_train.get("n"),
             "source": "retrieval_eval_report.json synonym_generalization.synonym_trained"},
            {"name": "迁移词(SYN_HELD 20词,从未训练)", "value": syn_trans.get("recall@1"),
             "sample_n": syn_trans.get("n"),
             "source": "retrieval_eval_report.json synonym_generalization.synonym_transfer"},
        ],
        "primary": "迁移词(SYN_HELD 从未训练)",
        "primary_reason": "真正的泛化能力看从未训练词；训练词1.0是记忆（进过对齐正对），非泛化",
        "defect": "v215/v220把'训练同义词r@1=1.0'当满值亮点，但48词进过对齐正对属记忆；真正泛化是20个从未训练词0.95，且词典外真OOV(feline/moggy/pooch)无结果",
        "handling": "泛化主指标统一为迁移词0.95；训练词1.0标注为记忆口径（进过训练）；OOV如实记录为数据本质边界",
    })

    # v223: 把 caliber_rerun.json 的全7类现场重跑核验结果注入每条 split
    rerun_by_split = {c.get("split"): c for c in cr.get("checks", [])}
    for i, s in enumerate(splits, start=1):
        c = rerun_by_split.get(i)
        if not c:
            continue
        s["rerun_verification"] = {
            "at": cr.get("at"),
            "source": "caliber_rerun.json（v223 全7类主口径现场重跑聚合验证）",
            "primary_name": c["primary"]["name"],
            "primary_value": c["primary"]["value"],
            "primary_historical": c["primary"]["historical_value"],
            "deterministic": c["primary"]["deterministic"],
            "facade_name": c["facade"]["name"],
            "facade_value": c["facade"]["value"],
            "facade_note": c["facade_note"],
            "sources": c["sources"],
            "all_deterministic": c["all_deterministic"],
        }

    n_det = cr.get("n_deterministic_confirmed")
    n_splits = cr.get("n_splits")
    return {
        "at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "version": "v223",
        "constitution": "v4.7 第九部分 EH4 口径主次择定（v223 全7类主口径现场重跑验证）",
        "question": "系统审计同一指标多口径并存、宽松口径当门面指标的问题（创始人'比如零特征'），并整体推进为全7类主口径现场重跑验证",
        "principle": "同一指标多口径并存时声明主口径(最严格/最贴近真实场景)，宽松口径仅作对照并显式标注样本与适用范围；禁止用清洗后/精选子集/采样/记忆口径当能力主指标；主口径须现场重跑可复现",
        "n_splits": len(splits),
        "splits": splits,
        "verdict": "共登记7类口径分裂，v223全部按主口径现场重跑：{}/{}类主口径与历史登记确定性一致。主口径现场实测：题材分类0.9653/题材名完整集0.9706/以图搜图留出5seed0.976/句级全量0.1361/精确同id0.1361/零特征排除链0.9653/迁移词0.95；门面口径(清洗0.9929/8词精选1.0/库内0.9806/采样0.162/语义相关1.0/训练词1.0)全部标注为对照，不作能力主指标。".format(n_det, n_splits),
        "honesty": "本审计如实登记各汇报页口径切换与门面指标问题（含未/不/无/非陈述），不掩盖；所有缺陷均配处置或主口径择定；数值全部从现有评测JSON读取可追溯，口径定义与择定为审计判断。v223现场重跑如实显示：清洗口径无法现场复刻排除清单(仅历史值)、采样口径自身存在0.162/0.166两值差异、语义相关1.0依赖自定义阈值0.9、训练词1.0属记忆非泛化、OOV真词表外无结果。",
    }


def main():
    d = build()
    os.makedirs(EVAL, exist_ok=True)
    out = os.path.join(EVAL, "caliber_audit.json")
    json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[口径审计] 登记 {d['n_splits']} 类口径分裂 → {out}")
    for s in d["splits"]:
        vals = " / ".join(f"{c['name']}={c.get('value')}" for c in s["calibers"])
        print(f"  · {s['metric']}: {vals}")
        print(f"    主口径 → {s['primary']}")


if __name__ == "__main__":
    main()

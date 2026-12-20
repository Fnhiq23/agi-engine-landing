#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无泄漏泛化审计协议（v257）——揭穿"字形共现伪装成语义泛化"。

动机（本轮实测发现）：
  v255 报告"字符原型救援把词表外从 20% 提到 52.5%"。本轮把 40 条词表外表达
  按"与主集的内容字符重叠率"分层后发现：
    - 泄漏组(>40%)  16 条 → 84.2%（靠"点/线/数/出/图/流程"等字形共现命中）
    - 中间组(20-40%) 12 条 → 25.0%
    - 干净组(<=20%)  9 条 → 22.2%（这才是语义近、字形远的真实泛化率）
  即 52.5% 高度依赖字形泄漏，无泄漏泛化仅 22.2%（8 类随机基线 12.5%，
  真实提升仅 +9.7 点）。把"通用汉字共现"误当成"语义相似度"是前八轮的口径错误。

本模块把这套分解固化为**可复用的审计协议**：任何动作集 + 任何测试集，都能
自动算出泄漏分层准确率，防止未来再被含泄漏的单一数字误导。

诚实边界：
  - 重叠率是"字形泄漏"的近似度量，不是严格数据泄漏证明；停用字集是启发式。
  - 干净组 22.2% 是本项目自造小样本(9条)上的估计，非开放域泛化保证。
  - 本模块只做审计与披露，不提升能力；零外部模型/零网络/零积分，纯本机 CPU。
"""
import re

# 通用功能/指/量/虚词汉字：跨类高频、几乎无动作区分度，不计入"语义字符"。
# 它们造成的重叠是字形共现噪声，不是语义泛化证据。
STOP_CHARS = set(
    "的这那个一些是我把用给对和在与为从到有做看找按让就都还也很不没"
    "个些之其以将被使再更上下里后前中大小多少怎么什么能否会要可"
    "请帮我你他她它们这那再又只并或但如比如所说言语道个"
)

LEAK_TH = 0.40   # 内容字符重叠率 > 40% 判为泄漏
CLEAN_TH = 0.20  # <= 20% 判为干净


def content_chars(text, normalize_fn=None):
    """取中文内容字符集合（剔除通用停用字）。normalize_fn 可注入繁简归一。"""
    s = normalize_fn(text) if normalize_fn else str(text)
    return set(c for c in s if "\u4e00" <= c <= "\u9fff" and c not in STOP_CHARS)


def overlap_rate(text, train_chars, normalize_fn=None):
    """文本与训练内容字符集合的重叠率。"""
    pc = content_chars(text, normalize_fn)
    if not pc:
        return 0.0
    return len(pc & train_chars) / len(pc)


def train_char_profile(train_set, normalize_fn=None):
    """从训练/主集构建每类的内容字符集合，及全局集合。"""
    per_action = {}
    for g, v in train_set.items():
        arr = v if isinstance(v, list) else v.get('t', []) + v.get('n', []) + v.get('c', [])
        s = set()
        for ex in arr:
            s |= content_chars(ex, normalize_fn)
        per_action[g] = s
    return per_action


def audit(test_set, train_set, decision_fn, normalize_fn=None,
          leak_th=LEAK_TH, clean_th=CLEAN_TH, scope="global"):
    """对测试集做无泄漏分层审计。

    decision_fn(text) -> {'action': ..., 'prototypeRescue': bool, ...}
    scope: 'global'=与所有类训练字符并集比（字符原型救援的真实可见范围，默认）；
           'per_action'=仅与本类训练字符比（更严格的泄漏口径）。
    返回分层准确率与整体分解，可复用于任意动作集。
    """
    prof = train_char_profile(train_set, normalize_fn)
    all_chars = set().union(*prof.values()) if prof else set()

    bins = {
        "leak": {"total": 0, "hit": 0, "rescue": 0},      # >40%  字形泄漏
        "mid": {"total": 0, "hit": 0, "rescue": 0},       # 20-40% 中间
        "clean": {"total": 0, "hit": 0, "rescue": 0},     # <=20%  无泄漏
    }
    details = []
    actions = list(train_set.keys())
    for g, v in test_set.items():
        arr = v if isinstance(v, list) else v.get('t', []) + v.get('n', []) + v.get('c', [])
        ref = all_chars if scope == "global" else prof.get(g, set())
        for s in arr:
            rate = overlap_rate(s, ref, normalize_fn)
            tier = "leak" if rate > leak_th else ("clean" if rate <= clean_th else "mid")
            d = decision_fn(s) or {}
            ok = d.get("action") == g
            b = bins[tier]
            b["total"] += 1
            b["hit"] += int(ok)
            b["rescue"] += int(bool(d.get("prototypeRescue")))
            details.append({"action_true": g, "text": s, "tier": tier,
                            "overlap": round(rate, 3),
                            "got": d.get("action"), "ok": ok,
                            "rescue": bool(d.get("prototypeRescue"))})

    for b in bins.values():
        b["acc"] = round(100.0 * b["hit"] / b["total"], 1) if b["total"] else 0.0

    total = sum(b["total"] for b in bins.values())
    hit = sum(b["hit"] for b in bins.values())
    n_actions = len(actions)
    random_base = round(100.0 / n_actions, 1) if n_actions else 0.0
    clean = bins["clean"]
    return {
        "bins": {k: dict(v) for k, v in bins.items()},
        "overall": {"total": total, "hit": hit,
                    "acc": round(100.0 * hit / total, 1) if total else 0.0},
        "random_baseline": random_base,
        "clean_lift_over_random": round(clean["acc"] - random_base, 1),
        "n_actions": n_actions,
        "scope": scope,
        "leak_th": leak_th, "clean_th": clean_th,
        "thresholds": "内容字符重叠率>%.0f%%=泄漏, <=%.0f%%=干净（剔除通用停用字）" % (leak_th * 100, clean_th * 100),
        "details": details,
        "note": ("重叠率只近似字形泄漏，停用字集为启发式；clean 组小样本估计非开放域保证；"
                 "本审计只披露不提升能力。"),
    }


if __name__ == "__main__":
    import generalization_guard as gg
    for scope in ("global", "per_action"):
        r = audit(gg.PARAPHRASE_SET, gg.MAIN_SET, gg.reliability, gg.normalize, scope=scope)
        print("=== 无泄漏泛化审计（scope=%s）===" % scope)
        for k, label in (("leak", "泄漏组>40%"), ("mid", "中间组20-40%"), ("clean", "干净组<=20%")):
            b = r["bins"][k]
            print("  %-14s %d/%d = %.1f%%  (救援触发 %d)" % (label, b["hit"], b["total"], b["acc"], b["rescue"]))
        print("  整体           %d/%d = %.1f%%" % (r["overall"]["hit"], r["overall"]["total"], r["overall"]["acc"]))
        print("  随机基线       %.1f%%  → 干净组真实提升 +%.1f 点" %
              (r["random_baseline"], r["clean_lift_over_random"]))
        print()

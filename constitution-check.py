#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
宪法话术自动化守卫（第79轮）
=====================================================================
根因：第76/78轮两次人工清理对外话术仍有残留——因为没有机器化检查，
新文案随时可能再次违反宪法第四条。本脚本把"人工记得"升级为"机器拦截"。

扫描对象：真正对用户可见的页面文案（含 i18n 里的中英翻译），
不扫描内部纪律文档（CONSTITUTION.md / AUDIT-*.md / 架构文档）——它们描述红线本身，命中是正常的。

判定逻辑与 app.html 的 K4 诚信门一致：肯定式主张才算违规，
前面有"不是/非/不/无/没有/绝不/..."等否定语境的属合规声明，跳过（标点分隔视为跨短语，不豁免）。

用法：
  python3 constitution-check.py            # 扫描并报告，违规则 exit 1
  python3 constitution-check.py --json     # JSON 输出
"""
import re
import sys
import json
import os

# 对外页面（用户可见）；内部纪律/架构文档不在扫描范围
PAGES = [
    "index.html", "faq.html", "pricing.html", "privacy.html", "terms.html",
    "refund.html", "transparency.html", "promo.html", "verify.html", "app.html",
    "killcriteria.html", "brand/index.html",
]

# 宪法红线：与 K4 规则集对齐（肯定式承诺）
RULES = {
    "brand": {
        "re": re.compile(r"(OrcaRouter|OpenRouter|DeepSeek|Anthropic|Pollinations|KiloCode|Groq|Horde)(?:\s+真|\s+免费|\s+模型)?", re.I),
        "desc": "主界面/营销不得出现第三方模型品牌名（宪法第四条）",
        "allow_in": {"app.html"},  # app.html 的 BYOK 设置区/源码注释允许出现（对内配置需知道服务商）
    },
    "unlimited": {
        # 第82轮补全：原词表只覆盖"无限+用量/记忆/…"，漏掉"无限使用/无限聊/无限 Pro"等肯定式承诺
        # （这些曾真实出现在 app.html，守卫却报零命中——真实漏扫缺口）。补齐词表；"无限续写/无限领奖"
        # 为源码注释里的属实技术描述，不在可见文案，且 visible_text 去 script/style 后不会命中。
        "re": re.compile(r"(?:[^不是非无没绝]\s*)?(无限(?:用量|记忆|存储|对话|托管|容量|额度|次数|AI对话|使用|聊|次|Pro)|无(?:任何)?(?:硬性)?上限|没有(?:任何)?(?:硬性)?上限|不限量|Unlimited\s*(?:memory|usage|chat|storage|use)|unlimited\s+Pro|no\s+(?:hard\s+)?limit)", re.I),
        "desc": "不承诺无限用量/无限记忆（宪法第四条）",
        "allow_in": set(),
    },
    # 说明：宪法第四条"不宣称完全离线/本地推理"高度依赖语境——本机确定性算法的"零网络"
    # 属实且为诚实卖点，谎称的是"AI 模型在本地推理"。机器难以可靠区分，故不纳入自动扫描，
    # 由 K4 诚信门（有完整上下文）与人工审查负责。此处只保留机器可可靠判断的红线。
    "autoswitch": {
        "re": re.compile(r"(已自动为你切换(?:节点|线路|通道)?|已自动切换(?:节点|线路)|have\s+switched\s+for\s+you\s+automatically)", re.I),
        "desc": "不谎称已自动换线（宪法第四条）",
        "allow_in": set(),
    },
    "secret_supply": {
        "re": re.compile(r"(算力来源保密|端点别人看不到|ours?\s+supply\s+is\s+secret)", re.I),
        "desc": "不声称算力保密（宪法第一条 1.1）",
        "allow_in": set(),
    },
    # 第八条 · 项目生存优先红线（2026-12-14）：对外可见面不得裸奔内部机密。
    # 只扫可见文案（visible_text 已去 script/style），app.html 源码常量里的端点属已知技术暴露不在此判。
    "redline_codename": {
        "re": re.compile(r"CORE[\s-]?SUPPLY", re.I),
        "desc": "对外可见面不得出现内部代号（宪法第八条 8.3）",
        "allow_in": set(),
    },
    "redline_endpoint": {
        "re": re.compile(r"https?://[^\s\]\)>】]+(?:pollinations|openrouter|orcarouter|unorouter|groq|horde|kilo[\w.-]*|ovh|generativelanguage\.googleapis)[^\s\]\)>】]*", re.I),
        "desc": "对外可见面不得点名上游端点（宪法第八条 8.3）",
        "allow_in": set(),
    },
    "redline_internal_doc": {
        "re": re.compile(r"(?:CONSTITUTION|AUDIT-\d{4}-\d{2}-\d{2}|SERVER-PROXY-EVAL|BRAIN-ARCHITECTURE|SERVER-PROXY-EVAL)[\w.-]*\.(?:md|html)", re.I),
        "desc": "对外可见面不得链接内部审计文档（宪法第八条 8.3）",
        "allow_in": set(),
    },
    "ownership": {
        "re": re.compile(r"(已确权|可提现|真实支付结算|ownership\s+confirmed|withdrawable)", re.I),
        "desc": "不宣称确权/提现（宪法边界）",
        "allow_in": set(),
    },
    # 说明：宪法第六条（2026-12-13）确立"技术发展与意识涌现"——对真实涌现与自主智能不降级、不贬抑。
    # 宪法第七条（2026-12-13）进一步确立"AGI 是项目目标之一，支持所有模块/技术/服务/执行/运营自主智能化，
    # 人升级为授权与判定节点与主体"。因此"意识/涌现/自主智能/AGI"是受支持的方向词，**不是**红线词，
    # 守卫不得把它们列入（否则会误伤"以 AGI 为目标"这类合规叙事）。
    # 诚信底线仍由第三条"诚实优先"+第六条6.4/第七条7.4真伪判据守住：只拦"谎称已实现/已涌现"，
    # 这属语境判断，由 K4 诚信门与人工审查负责，非本静态守卫可可靠机器判定。
}

NEG = ["不是", "并非", "绝不", "从不", "不会", "不产生", "没有", "非", "不", "无", "未", "never", "not", "no "]
PUNC = re.compile(r"[，,、。；;：:！!？?（）()\[\]【】《》\"']")
# 从 HTML 里提取"可见文本"：去掉 <script>/<style> 标签体，但保留 data-bi/data-i18n 属性里的翻译文案
SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
TAG = re.compile(r"<[^>]+>")


def visible_text(raw):
    """尽量还原用户可见文案：去 script/style，去标签，保留属性中的中英文案。"""
    s = SCRIPT_STYLE.sub(" ", raw)
    # data-bi / data-i18n / data-bi-ph / title 属性里也可能有用户可见文案
    attrs = re.findall(r'(?:data-bi(?:-ph|-title)?|data-i18n|title|placeholder|alt)="([^"]*)"', raw)
    text = TAG.sub(" ", s)
    return text + "\n" + "\n".join(attrs)


def is_negated(line, start):
    pre = line[max(0, start - 8):start]
    parts = PUNC.split(pre)
    pre = parts[-1] if parts else ""
    return any(n in pre for n in NEG)


def scan_file(path):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    text = visible_text(raw)
    findings = []
    lines = text.split("\n")
    for rid, rule in RULES.items():
        if path in rule["allow_in"]:
            continue
        for line_no, line in enumerate(lines, 1):
            for m in rule["re"].finditer(line):
                if is_negated(line, m.start()):
                    continue
                findings.append({"rule": rid, "desc": rule["desc"], "line": line_no,
                                 "matched": m.group(0)[:40], "snippet": line.strip()[:90]})
    return findings


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)
    all_findings = []
    for page in PAGES:
        if not os.path.exists(page):
            continue
        for f in scan_file(page):
            f["file"] = page
            all_findings.append(f)
    # 去重
    seen = set()
    unique = []
    for f in all_findings:
        k = (f["file"], f["rule"], f["matched"], f["line"])
        if k not in seen:
            seen.add(k)
            unique.append(f)

    if "--json" in sys.argv:
        print(json.dumps({"ok": len(unique) == 0, "count": len(unique), "findings": unique},
                         ensure_ascii=False, indent=2))
    else:
        if not unique:
            print("✓ 宪法话术检查通过：%d 个对外页面零红线命中" % len(PAGES))
        else:
            print("✗ 宪法话术检查失败：%d 处红线命中" % len(unique))
            for f in unique:
                print("  [%s] %s:%s  %s  → %s" %
                      (f["rule"], f["file"], f["line"], f["matched"], f["snippet"]))
    sys.exit(0 if not unique else 1)


if __name__ == "__main__":
    main()

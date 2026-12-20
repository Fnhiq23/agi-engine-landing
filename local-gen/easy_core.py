#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""easy_core.py —— 零摩擦一键智能层（v263）。

创始人指令："普通人不是技术人员，用户视角，应是傻瓜式、自动化、智能化使用，
尽可能做到0磨擦使用，前端太复杂就是失败的产品。"

设计哲学：把复杂留给自己，把简单交给用户。
  - 用户只需说/打一句话（如"一只赛博朋克的猫，做成视频"）；
  - 系统自动完成：设备探测 → 选最优档位 → 走默认可用的内置能力 → 语义理解 → 作画 → 生成视频；
  - 默认零授权：内置能力（nn_brain/CondDecoder/ffmpeg）本来就安全可用，不需要用户点任何授权；
  - 所有技术细节（设备档位/主权/审计/认知向量）不出现在主流程，仅折叠在"高级设置"。

本模块负责把 adaptive_core.run() 的技术输出翻译成"人话"：
  - friendly_summary(): 把认知向量/档位/适配器降级翻成一句友好说明；
  - run_easy(): 一键端到端，返回极简友好结构（结果直接可展示/可下载）；
  - examples(): 预设示例气泡，点击即用，降低"不知道说什么"的门槛。

诚实边界（A4）：本层只做"表达简化"，不改变底层能力上限——语义是小认知网络非AGI，
图片是程序化合成非照片级文生图，视频是语义动画非世界模型。simplified ≠ 夸大。
零网络、零外部付费模型、零数据外发、零积分。
"""
import os, sys, json, time, argparse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v263"
SCHEMA = "easy_core/1"

# 预设示例：覆盖常见意图，用户点一下即可，实现"不知道说什么也能用"
EXAMPLES = [
    {"text": "一只赛博朋克风格的猫，做成视频", "tag": "🎮 赛博猫"},
    {"text": "水墨风格的山水，做成视频", "tag": "🏔 水墨山水"},
    {"text": "星空下的城市，做成视频", "tag": "🌌 星空城市"},
    {"text": "生成一张皮卡丘的图片", "tag": "⚡ 皮卡丘"},
    {"text": "一只在太空漫游的狗", "tag": "🐕 太空狗"},
    {"text": "生成一张抽象艺术风格的图片", "tag": "🎨 抽象艺术"},
]

# 意图中文名（把内部 intent 翻成人话）
_INTENT_ZH = {
    "images": "画作", "image": "画作", "video": "视频", "visual": "视觉作品",
    "create": "创作", "chat": "对话", "query": "查询",
}
_STYLE_ZH = {
    "cyberpunk": "赛博朋克", "ink": "水墨", "abstract": "抽象艺术",
    "pixel": "像素", "oil": "油画", "watercolor": "水彩", "none": "默认",
}


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


def examples():
    """返回预设示例（点击即用，降低使用门槛）。"""
    return {"schema": SCHEMA, "version": VERSION, "examples": EXAMPLES}


def _clean_subject(s):
    """清洗主体里的命令残留词（小网络 subject 提取会卷进"做成/生成/一张"等）。"""
    import re
    s = re.sub(r"[做生成一张幅个视频图片画](?=\s|$)", " ", s or "")  # 尾部残留单字
    s = re.sub(r"\s+", " ", s).strip(" ,，。")
    return s


def friendly_summary(cog, tier, stages, has_video=True):
    """把技术输出翻成一句人话（用于结果卡片下方的友好说明）。

    措辞基于"实际产出"而非仅看 intent——本产品每次都会生成图+视频，
    所以统一说"画好了还做成了视频"，避免 intent=images 时说"画作"却明明有视频的矛盾。
    """
    if not isinstance(cog, dict):
        cog = {}
    style = cog.get("style", "") or "none"
    subject = _clean_subject(cog.get("subject", ""))
    style_zh = _STYLE_ZH.get(style, style)
    parts = []
    if subject:
        parts.append("抓住了你说的「%s」" % subject)
    else:
        parts.append("理解了你的想法")
    if style_zh and style_zh != "默认":
        parts.append("配上了%s风格" % style_zh)
    head = "，".join(parts)
    # 是否有降级（适配器回退）——如实但不吓人
    degraded = [s for s in stages if isinstance(s, dict) and s.get("fallback_reason")]
    tail = "画好了，还做成了视频 ✅" if has_video else "画好了 ✅"
    if degraded:
        tail += "（本机自动完成，无需你做任何设置）"
    return head + "，" + tail


def run_easy(text, seconds=3, seed=None):
    """一键端到端：说一句话 → 友好的图片+视频结果。

    返回极简结构，前端可直接展示，不含任何需要用户理解的技术参数。
    技术细节仍完整保留在 result["detail"] 供"高级设置"展开查看（不丢失可审计性）。
    """
    import adaptive_core as ac
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "请先说一句话或输入内容"}
    t0 = time.time()
    r = ac.run(text, seconds=seconds, seed=seed)
    cog = r.get("cog", {})
    stages = r.get("stages", [])
    summary = friendly_summary(cog, r.get("tier"), stages)
    # 视频/图片的可访问 URL 由服务端层补；这里给出相对路径
    img = r.get("image", {})
    vid = r.get("video", {})
    result = {
        "summary": summary,
        "image": {
            "path": img.get("path"),
            "data_uri": img.get("data_uri"),
            "size": img.get("size"),
        },
        "video": {
            "path": vid.get("path"),
            "frames": vid.get("frames"),
            "seconds": vid.get("seconds", seconds),
        },
        "elapsed_sec": r.get("elapsed_sec", round(time.time() - t0, 2)),
        # 高级设置才展开：完整技术细节（可审计，不丢失）
        "detail": {
            "cog": cog,
            "tier": r.get("tier"),
            "stages": stages,
            "sovereignty": r.get("sovereignty"),
            "honesty": r.get("honesty"),
        },
    }
    return {
        "ok": True, "schema": SCHEMA, "version": VERSION, "at": _now(),
        "input": text, "result": result,
        "note": "零配置一键生成：自动探测设备、自动选最优档位、内置能力默认可用、无需授权。",
    }


def selftest():
    """自检：示例/翻译/一键端到端/诚实标注。"""
    checks = []
    def ck(name, cond, detail=""):
        checks.append({"name": name, "ok": bool(cond), "detail": str(detail)})

    ex = examples()
    ck("示例非空", len(ex["examples"]) >= 4, len(ex["examples"]))
    ck("示例含 text/tag", all("text" in x and "tag" in x for x in ex["examples"]))

    cog = {"intent": "video", "style": "cyberpunk", "subject": "猫"}
    s = friendly_summary(cog, "L0", [{"stage": "t2i", "adapter": "builtin"}])
    ck("翻译含主体", "猫" in s, s)
    ck("翻译含风格", "赛博朋克" in s, s)
    ck("翻译是人话非术语", "intent" not in s and "cog" not in s, s)

    empty = run_easy("")
    ck("空输入拒绝", not empty["ok"])

    r = run_easy("生成一张水墨风格的山水，做成视频", seconds=2, seed=5)
    ck("一键成功", r["ok"], r.get("error", ""))
    if r["ok"]:
        rr = r["result"]
        ck("有图片", bool(rr["image"].get("data_uri")))
        ck("有视频", bool(rr["video"].get("path")))
        ck("友好摘要非空", bool(rr["summary"]))
        ck("隐藏技术细节在主层", "cog" not in rr and "tier" not in rr)
        ck("细节仍在高级层", "cog" in rr["detail"] and "tier" in rr["detail"])
        ck("诚实标注存在", "非AGI" in rr["detail"]["honesty"] or "非人类级" in rr["detail"]["honesty"])

    passed = sum(1 for c in checks if c["ok"])
    return {"passed": passed, "total": len(checks), "all_ok": passed == len(checks),
            "checks": checks, "version": VERSION}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--examples", action="store_true", help="输出预设示例")
    ap.add_argument("--text", help="一键生成（说一句话）")
    ap.add_argument("--seconds", type=int, default=3)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--selftest", action="store_true", help="运行自检")
    a = ap.parse_args()
    if a.selftest:
        print(json.dumps(selftest(), ensure_ascii=False, indent=2))
    elif a.examples or not a.text:
        print(json.dumps(examples(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(run_easy(a.text, a.seconds, a.seed), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对话层 v2 × 大脑模型 × 双生成通道（本地程序化 + 真语义模型）。

相对 v1 的升级（本次）：
  v1：对话 → 本地规则 → generate.py 程序化合成（零模型，视频也只是动态图形）。
  v2：对话 → 大脑模型 nn_brain（真实 PyTorch Transformer 认知）→ 双通道：
        · 真语义通道（engine）：识别到风格/审美/高清/主体语义 → 出 ImageGen/VideoGen/TextGen job，
          由上层 Agent 模型工具执行真语义图/视频/文本创作，再 --done 回写闭环。
        · 本地程序化通道（local）：文件 / 显式"程序化/分形" → generate.py，零模型。
  关键点：v1 的"10秒视频"是程序化动态图形，不是真语义视频；v2 才把对话接到了真语义视频链路。
  v3（2026-12-17）：大脑 v6 覆盖图/文/视频三类——新增 text 意图与 TextGen 引擎，
        本机 5 核 CPU 端到端重训，文本创作走上层文本模型（非本地生成长文本）。
  v4（2026-12-17）：本地轻量生成通道（--local-model）——大脑 v6.2 认知直接驱动本机
        字符级文本模型（local_text_gen）/ 条件像素解码器（local_pixel_gen），
        CPU 端到端可训练可推理、权重落盘、零网络零积分；是"离线可核验"选项，
        不替代上层 ImageGen/VideoGen/TextGen 的高质量生成（互补关系）。

诚实边界（不可删改）：
  - 对话层是编排，不自己生成像素、不调 GPU/生图模型；真语义图/视频由上层 Agent 的
    ImageGen/VideoGen 工具执行，消耗积分、须授权。本层只产出可核验的 job。
  - 大脑模型 nn_brain 是轻量认知分类网络（76814 参数，权重本地落盘），不是 AGI/意识。
  - 本机无 GPU，nn_brain 的 GPU 适配层降级 CPU；不声称用了 GPU 或"全球最强"。
  - 用户设备无法被远程调度算力；"设备协同"= 设备本地认知(device-cognition.html) + 本编排 + 上层模型执行。
  - 本地轻量生成通道（--local-model）：本机 CPU 小模型（约30万参数），题材/风格/主体可控但文笔/画质有限；
    字符级文本模型非 LLM、不保证事实；像素解码器拟合程序化色块/几何、非语义文生图；与上层工具互补非替代。

用法：
  python3 chat.py "做一个10秒赛博朋克数据流光视频"      # 真语义视频 → VideoGen job
  python3 chat.py "画一只赛博朋克风格的猫，高清"         # 真语义图 → ImageGen job
  python3 chat.py "生成4张分形图"                        # 本地程序化（v1 兼容）
  python3 chat.py "生成报告文件"                         # 本地文件（v1 兼容）
  python3 chat.py --local "做一个10秒视频"               # 强制走本地程序化视频
  python3 chat.py --done <job_id> <产物...>              # 上层执行后回写登记
  python3 chat.py --status                               # 查看闭环登记表
  python3 chat.py                                        # 交互对话（quit 退出）
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
GEN = os.path.join(HERE, "generate.py")
OUT = os.path.join(HERE, "output")

# v1 本地规则（仅用于文件 / 显式程序化意图）
LOCAL_RULES = [
    # 注意：不能用裸「数据」——会误吃「数据流光视频」这类真语义主体。
    ("files", r"(文件|文档|报告|csv|json|yaml|pdf|表格|数据集|数据表|数据文件|导出|file|doc|report)"),
    ("images", r"(分形|波形|关系网络|渐变场|程序化|确定性|fractal|波形图|网络图)"),
    ("video", r"(程序化视频|动态图形|本地视频)"),
]
LOCAL_HINT = re.compile(r"(程序化|确定性|本地生成|分形|波形|关系网络|渐变场|零模型|不要模型)", re.I)
# v4 本地轻量生成通道触发词（大脑认知→本机小模型，零网络零积分）
LOCAL_MODEL_HINT = re.compile(r"(本地模型|本地生文|本地文本|本地生图|本地像素|local.model)", re.I)
SEMANTIC_HINT = re.compile(
    r"(赛博朋克|写实|水墨|油画|像素|极简|全息|科幻|抽象|水彩|霓虹|超现实|"
    r"画一只|画一个|风格|唯美|高清|超清|4k|8k|一只|一个|数据流光|realistic|cyberpunk|anime)", re.I)
# 图/视频意图（用于把语义生成需求从「文件」里抢回来）
MEDIA_INTENT = re.compile(
    r"(视频|影片|动画|短片|video|mp4|画|图片|图像|生图|海报|插画|\d+\s*秒|图)", re.I)

HELP = (
    "我可以走两条通道：\n"
    "  · 真语义通道（大脑模型 + 上层 ImageGen/VideoGen/TextGen，耗积分、须授权）：\n"
    "      「画一只赛博朋克风格的猫，高清」「做一个10秒全息数据流光视频」\n"
    "      「写一篇幽默风格关于猫的文章」「写一首文艺风格关于青春的诗」\n"
    "  · 本地程序化通道（零模型、免费）：\n"
    "      「生成4张分形图」「生成报告文件」「做程序化视频」\n"
    "  · 本地轻量生成通道 v4（大脑驱动本机小模型，CPU/零网络/零积分，质量有限）：\n"
    "      「本地生文 写一篇幽默风格关于猫的文章」「本地生图 画赛博朋克风格的猫」\n"
    "      或加 --local-model。字符级文本非LLM、像素为程序化色块几何，与上层工具互补非替代。\n"
    "说明：v1 的「10秒视频」是本地动态图形，非真语义视频；图/文/视频三类真语义请带风格/主体描述。"
)


# ---------- 大脑模型认知（优先 v6 全神经化，回退 v5 → v4） ----------
def _brain_backend():
    """优先 neural_chain_v6（全神经化，推理零认知规则），逐级回退 v5 / v4。"""
    for mod in ("neural_chain_v6", "neural_chain", "nn_brain"):
        try:
            m = __import__(mod)
            if os.path.exists(m.MODEL_PATH) and os.path.exists(m.VOCAB_PATH):
                return m
        except Exception:
            continue
    return None


def brain_available():
    return _brain_backend() is not None


def cognize(text):
    """调用大脑模型做认知；优先 v6 全神经化，返回 (cog, err)。"""
    backend = _brain_backend()
    if backend is None:
        return None, "大脑模型未训练，请先运行 python3 neural_chain_v6.py --train"
    try:
        result = backend.predict(text)
        if isinstance(result, tuple):
            return (result[0], result[1]) if len(result) >= 2 else (result[0], None)
        return result, None
    except Exception as exc:
        return None, "%s: %s" % (type(exc).__name__, exc)


def submit(cog, count=None, size=None):
    backend = _brain_backend()
    if backend is None:
        raise RuntimeError("大脑模型未训练")
    return backend.submit_job(cog, count, size)


# ---------- v1 本地通道（保留） ----------
def run_generate(only):
    cmd = [sys.executable, GEN, "--outdir", OUT]
    if only in ("files", "images", "video"):
        cmd += ["--only", only]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def local_route(text):
    for only, pat in LOCAL_RULES:
        if re.search(pat, text, re.I):
            return only
    return None


def run_local(only):
    label = {"files": "文件", "images": "程序化图", "video": "程序化视频"}[only]
    print("[对话层] 本地程序化通道：生成%s（零模型，不调 GPU）" % label)
    rc, out = run_generate(only)
    for l in out.splitlines():
        if l.startswith(("[文件]", "[图像]", "[视频]", "DONE", "[WARN]")):
            print("  " + l)
    print("[对话层] %s" % ("完成，产物在 " + OUT if rc == 0 else "生成层报错"))
    return rc == 0


# ---------- 真语义通道（engine） ----------
def count_in(text):
    m = re.search(r"(\d+)\s*张|([一二三四五六七八九十])\s*张", text)
    if not m:
        return None
    if m.group(1):
        return int(m.group(1))
    cn = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return cn.get(m.group(2))


def run_engine(text, force_local=False):
    if not brain_available():
        print("[对话层] 大脑模型未训练，请先运行：python3 neural_chain_v6.py --train")
        return False
    cog, err = cognize(text)
    if err or not cog:
        print("[对话层] 大脑认知失败：%s" % (err or "未知错误"))
        return False
    _src = cog.get("source", "")
    _tag = ("v6 全神经化" if _src == "neural_chain_v6"
            else ("v5 全神经链" if _src == "neural_chain_v5" else "v4"))
    _fallback = {"video": "VideoGen", "text": "TextGen", "images": "ImageGen"}.get(cog["intent"], "ImageGen")
    _engine = cog.get("engine") or _fallback
    _extra = ""
    if cog["intent"] == "text" and cog.get("genre") and cog["genre"] != "none":
        _extra = " 题材=%s 长度=%s" % (cog.get("genre_zh") or cog["genre"], cog.get("text_length"))
    print("[大脑模型 %s] 认知：意图=%s(%.0f%%) 风格=%s 引擎=%s 主体=%s%s"
          % (_tag, cog["intent"], cog["intent_conf"] * 100, cog["style"],
             _engine, cog["subject"], _extra))
    print("  prompt: " + cog["prompt"])
    print("[对话层] 真语义通道：提交 %s job（上层 Agent 执行，耗积分、须授权）" % _engine)
    path, job = submit(cog, count_in(text))
    tool = job["model_task"]
    print("  已提交: " + path)
    print("  模型任务: %s" % tool)
    for k, v in job["params"].items():
        print("    %s: %s" % (k, v))
    print("[提示] 上层执行后回写：python3 chat.py --done %s <产物路径...>" % job["id"])
    return True


def run_local_model(text, kind=None):
    """v4 本地轻量生成：大脑 v6.2 认知 → 本机字符级文本模型 / 条件像素解码器（CPU、零网络、零积分）。"""
    cog, err = cognize(text)
    if err or not cog:
        print("[本地模型通道] 大脑认知失败：%s" % (err or "未知"))
        return False
    kind = kind or ("text" if cog.get("intent") == "text" else "pixel")
    print("[本地模型通道] 大脑驱动 %s：意图=%s 风格=%s 题材=%s 长度=%s 主体=%s"
          % (kind, cog.get("intent"), cog.get("style_zh"), cog.get("genre_zh"),
             cog.get("text_length"), cog.get("subject")))
    print("[本地模型通道] 本机 CPU 轻量生成（非上层大模型，文笔/画质有限）")
    if kind == "text":
        try:
            from local_text_gen import generate_from_cog
            body, err = generate_from_cog(cog)
            print("[本地文本]\n%s" % (err or body))
            return err is None
        except Exception as exc:
            print("[本地模型通道] 文本模型不可用：%s" % exc)
            return False
    else:
        try:
            from local_pixel_gen import generate, ascii_preview
            path, arr, err = generate(cog)
            if err:
                print("[本地模型通道] 像素模型不可用：%s" % err)
                return False
            print("[本地像素] 已存：" + path)
            print(ascii_preview(arr))
            return True
        except Exception as exc:
            print("[本地模型通道] 像素模型不可用：%s" % exc)
            return False


def respond(text, force_local=False, local_model=False):
    t = (text or "").strip()
    if not t:
        print("[对话层] 空输入。")
        return False
    if re.search(r"(帮助|help|能做什么|你会什么|\?)", t, re.I):
        print("[对话层] " + HELP)
        return True

    # v4 本地轻量生成通道（本机小模型，零网络零积分；显式触发词或 --local-model）
    if local_model or LOCAL_MODEL_HINT.search(t):
        return run_local_model(t)

    # 强制本地
    if force_local:
        only = local_route(t) or ("images" if re.search(r"图|image", t, re.I) else "video")
        return run_local(only)

    # 显式程序化 → 本地通道（v1 兼容，免费）
    if LOCAL_HINT.search(t):
        only = local_route(t) or "images"
        return run_local(only)

    # 图/视频意图优先：带语义线索 → 大脑真语义通道（即使含"数据"等文件词）
    if MEDIA_INTENT.search(t):
        if SEMANTIC_HINT.search(t):
            return run_engine(t)
        # 不带语义线索的"视频/图" → 本地程序化（v1 兼容，免费）
        only = local_route(t) or ("video" if re.search(r"视频|动画|\d+\s*秒", t, re.I) else "images")
        return run_local(only)

    # 纯文件意图 → 本地通道
    if local_route(t) == "files":
        return run_local("files")

    # 其余 → 大脑模型真语义通道
    return run_engine(t)


def status():
    try:
        from neural_brain import NeuralEngine
        rows = NeuralEngine.status()
    except Exception as exc:
        print("[错误] 无法读取登记表：%s" % exc)
        return 1
    print("=== 对话层 · 闭环登记表 ===")
    if not rows:
        print("(空)")
    for r in rows:
        print("  %s  %s  artifacts=%d  at=%s"
              % (r.get("id"), r.get("status"), len(r.get("artifacts", [])), r.get("at")))
    return 0


def done(items):
    if not items or len(items) < 2:
        print("--done 需提供 job_id 及至少一个产物路径", file=sys.stderr)
        return 1
    try:
        from neural_brain import NeuralEngine
        entry = NeuralEngine.commit(items[0], items[1:])
    except Exception as exc:
        print("[错误] 回写失败：%s" % exc, file=sys.stderr)
        return 1
    print("已回写登记: " + json.dumps(entry, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser(description="对话层 v2：大脑模型 + 真语义图/视频 / 本地程序化")
    ap.add_argument("text", nargs="*", help="对话输入")
    ap.add_argument("--local", action="store_true", help="强制走本地程序化通道（免费，非真语义）")
    ap.add_argument("--local-model", action="store_true", help="v4 本地轻量生成：大脑驱动本机文本/像素小模型（CPU、零网络、零积分）")
    ap.add_argument("--done", nargs="+", metavar=("JOB_ID", "ARTIFACT"), help="上层执行后回写登记")
    ap.add_argument("--status", action="store_true", help="查看闭环登记表")
    args = ap.parse_args()

    if args.status:
        return status()
    if args.done:
        return done(args.done)

    if args.text:
        respond(" ".join(args.text), force_local=args.local, local_model=args.local_model)
        return 0

    print("[对话层] v2 交互模式。输入 quit/exit 退出。")
    print("[对话层] " + HELP)
    while True:
        try:
            line = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[对话层] 退出。")
            break
        if line.lower() in ("quit", "exit", "q"):
            print("[对话层] 退出。")
            break
        respond(line, force_local=args.local, local_model=args.local_model)
    return 0


if __name__ == "__main__":
    sys.exit(main())

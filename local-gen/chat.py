#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对话层 × 本地生成层 协同编排（零外部算力/模型/网络）。

架构：
  用户对话(自然语言) → 本地意图解析(纯规则/正则，无模型) → 编排 generate.py → 产物

"两种方式协同"的含义：
  - 对话层：听懂用户要什么（文件/图/视频/全部），可追问、可确认、可解释边界；
  - 生成层：generate.py 纯本地程序化合成，不调用任何外部模型。
  意图解析也完全本地，因此整条链路在"不调用外部算力与模型"约束下成立。

用法：
  python3 chat.py "生成4张图"          # 单次命令
  python3 chat.py "做一个10秒视频"
  python3 chat.py "全部生成"
  python3 chat.py                      # 进入交互对话（输入 quit 退出）
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "generate.py")
OUT = os.path.join(HERE, "output")

# 对话 → 意图 的本地规则表（顺序敏感：先具体后宽泛）
RULES = [
    ("all",   r"(全部|所有|都生成|一键|全套|all|everything)"),
    ("images", r"(4\s*张|四张|图|图片|生图|图像|image|picture|fractal|分形|波形|网络图|渐变|海报|插画)"),
    ("video", r"(10\s*秒|十秒|视频|影片|video|mp4|动画|短片)"),
    ("files", r"(文件|文档|报告|csv|json|yaml|pdf|表格|数据|导出|file|doc|report)"),
]

HELP = (
    "我可以纯本地生成（不调用外部算力/模型/网络）：\n"
    "  · 各种文件：md / csv / json / yaml / txt / svg / html / pdf\n"
    "  · 4 张程序化图（分形 / 波形 / 网络 / 渐变）\n"
    "  · 10 秒动态视频（mp4）\n"
    "直接说，例如「生成4张图」「做一个10秒视频」「生成报告文件」「全部生成」。"
)


def parse_intent(text):
    """本地规则解析：返回 (only, 说明)。纯正则，无模型。"""
    t = (text or "").strip()
    if not t:
        return None, "空输入"
    if re.search(r"(帮助|help|能做什么|你会什么|\?)", t, re.I):
        return "help", "帮助"
    for only, pat in RULES:
        if re.search(pat, t, re.I):
            return only, pat
    return None, "未识别"


def run_generate(only):
    cmd = [sys.executable, GEN, "--outdir", OUT]
    if only in ("files", "images", "video"):
        cmd += ["--only", only]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


def respond(text):
    only, why = parse_intent(text)
    if only == "help":
        print("[对话层] " + HELP)
        return True
    if only is None:
        print("[对话层] 没听懂「%s」。%s" % (text, HELP))
        return False
    label = {"all": "全部", "files": "文件", "images": "4张图", "video": "10秒视频"}[only]
    print("[对话层] 识别意图：生成%s → 交给本地生成层（不调用外部模型）" % label)
    rc, out = run_generate(only)
    line = [l for l in out.splitlines() if l.startswith(("[文件]", "[图像]", "[视频]", "DONE", "[WARN]"))]
    for l in line:
        print("  " + l)
    print("[对话层] %s" % ("完成，产物在 " + OUT if rc == 0 else "生成层报错，请检查上方输出"))
    return rc == 0


def main():
    args = sys.argv[1:]
    if args:
        respond(" ".join(args))
        return 0
    print("[对话层] 本地协同模式。输入 quit/exit 退出。")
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
        respond(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

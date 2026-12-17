#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端统一编排入口 · 对话语义化 → 真实高清图（编排层，不是生图器）。

诚实边界（不可删改）：
  - 本脚本只做编排：NN 认知 → 提交 engine job → 打印上层可执行的生图参数清单 →
    --done 回写登记。它本身不生成任何图片、不直调 GPU、不调用任何生图模型工具。
  - 真生图由上层 Agent 的 ImageGen 工具执行，消耗积分，须用户授权后在上层完成。
    本脚本产出的只是 job 与参数清单，供上层解析后调用 ImageGen。
  - nn_brain 是轻量认知分类网络（PyTorch Transformer + 双分类头，权重本地落盘），
    不是 AGI / 意识 / 最强模型；其 GPU 适配层在本机无 GPU 时降级 CPU，
    本机不声称使用 GPU。
  - neural_brain.NeuralEngine 只负责闭环登记（commit / status），不执行模型。

用法：
  python3.11 dialog2image.py "画一只赛博朋克风格的猫，高清" --count 2 --size 1536x1024
  python3.11 dialog2image.py "..." --json                       # 纯 JSON job，供上层解析后调 ImageGen
  python3.11 dialog2image.py --done <job_id> <图片路径...>       # 上层生图后回写登记
  python3.11 dialog2image.py --status                            # 查看登记表
  python3.11 dialog2image.py --demo                              # 3 示例：认知→job 流程（不真生图）
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# 复用已有模块（脚本在 local-gen 目录内运行，HERE 已入 sys.path）。
# 大脑后端优先 v6 全神经化 neural_chain_v6，回退 v5 / v4。
try:
    import nn_brain
    import neural_chain
    import neural_chain_v6
    from neural_brain import NeuralEngine
except Exception as exc:
    sys.stderr.write("[错误] 无法加载依赖模块 neural_chain_v6 / neural_chain / nn_brain / neural_brain：%s: %s\n"
                     % (type(exc).__name__, exc))
    sys.exit(2)


def _backend():
    """优先 v6 全神经链，逐级回退 v5 / v4（模型文件存在才用）。"""
    for m in (neural_chain_v6, neural_chain, nn_brain):
        if os.path.exists(m.MODEL_PATH) and os.path.exists(m.VOCAB_PATH):
            return m
    return nn_brain


COG_SUMMARY_KEYS = ("intent", "intent_conf", "style", "style_conf", "subject",
                    "engine", "engine_conf", "quality", "count", "source", "device")


def _emit(msg, as_json=False):
    """诊断信息：--json 模式走 stderr，保证 stdout 是纯 JSON。"""
    (sys.stderr if as_json else sys.stdout).write(str(msg) + "\n")


def _predict(text):
    """调用大脑模型 predict（优先 v5 全神经链），兼容 (cog, err) 或单独 cog。"""
    result = _backend().predict(text)
    if isinstance(result, tuple):
        return (result[0], result[1]) if len(result) >= 2 else (result[0], None)
    return result, None


def _model_ready():
    for m in (neural_chain_v6, neural_chain, nn_brain):
        if os.path.exists(m.MODEL_PATH) and os.path.exists(m.VOCAB_PATH):
            return True
    return False


def _require_model(as_json=False):
    if _model_ready():
        return True
    _emit("[提示] 模型文件不存在或未训练，请先训练大脑 v6 全神经链（纯本地、无网络）：", as_json)
    _emit("       python3.11 neural_chain_v6.py --train", as_json)
    return False


def _cognition_summary(cog):
    parts = []
    for key in COG_SUMMARY_KEYS:
        val = cog.get(key)
        if val is None:
            continue
        if key in ("intent_conf", "style_conf"):
            val = "%.0f%%" % (val * 100)
        parts.append("%s=%s" % (key, val))
    return "  ".join(parts)


def _run_one(text, count=None, size=None, as_json=False):
    """NN 认知 → 提交 job → 输出；返回 job dict 或 None。不生成图片。"""
    cog, err = _predict(text)
    if err or not cog:
        _emit("[错误] NN 认知失败：%s" % (err or "未知错误"), as_json)
        return None

    job_path, job = _backend().submit_job(cog, count, size)

    if job_path is None:
        _emit("[神经引擎路由] %s（无需上层模型工具）"
              % job.get("reason", "神经引擎路由到本地程序化通道"), as_json)
        if as_json:
            print(json.dumps(job, ensure_ascii=False, indent=2))
        return job

    if as_json:
        # 纯 JSON：上层 Agent 解析 params 后调用 ImageGen。
        print(json.dumps(job, ensure_ascii=False, indent=2))
        return job

    _emit("[NN 认知] " + _cognition_summary(cog))
    _emit("  prompt: " + cog.get("prompt", ""))
    tool = "VideoGen" if job["model_task"] == "VideoGen" else "ImageGen"
    kind = "视频" if tool == "VideoGen" else "生图"
    _emit("\n[引擎 job] 已提交: " + job_path)
    _emit("  模型任务: " + job["model_task"])
    _emit("  %s参数清单（供上层 Agent 调用 %s 工具）:" % (kind, tool))
    for key, val in job["params"].items():
        _emit("    %s: %s" % (key, val))
    _emit("\n[提示] 本脚本不生图、不调 GPU；真%s由上层 Agent 的 %s 工具执行，" % (kind, tool))
    _emit("       消耗积分，须用户授权。执行后用下面的命令回写登记：")
    _emit("       python3.11 dialog2image.py --done %s <图片路径...>" % job["id"])
    return job


def _demo():
    if not _require_model():
        return 1
    print("=== 云端统一编排入口 · 演示（认知→job，不真生图）===")
    samples = [
        ("画一只赛博朋克风格的猫，霓虹逆光，高清", 2, "1536x1024"),
        ("科幻风格的全息城市，8k", 1, "1920x1080"),
        ("水墨风格的山水画，三张", 3, None),
    ]
    for i, (text, count, size) in enumerate(samples, 1):
        print("\n--- 示例 %d / %d ---" % (i, len(samples)))
        _run_one(text, count=count, size=size)
    print("\n[诚实边界] 演示仅产出认知与 job 清单；未生成图片、未调用 GPU 或任何生图模型工具。")
    print("真生图由上层 Agent 的 ImageGen 执行（消耗积分，须授权）。")
    return 0


def _status():
    rows = NeuralEngine.status()
    print("=== 神经引擎登记表 ===")
    if not rows:
        print("(空) 尚无已登记的执行结果")
    for r in rows:
        print("  %s  %s  artifacts=%d  at=%s"
              % (r.get("id"), r.get("status"), len(r.get("artifacts", [])), r.get("at")))
    return 0


def _done(items):
    job_id, artifacts = items[0], items[1:]
    if not artifacts:
        print("--done 需提供 job_id 及至少一个图片路径", file=sys.stderr)
        return 1
    entry = NeuralEngine.commit(job_id, artifacts)
    print("已回写登记: " + json.dumps(entry, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser(description="云端统一编排入口：对话语义 → 真实高清图（编排层）")
    ap.add_argument("text", nargs="*", help="对话/语义需求")
    ap.add_argument("--count", type=int, help="生成张数（覆盖语义解析结果）")
    ap.add_argument("--size", help="分辨率，如 1536x1024")
    ap.add_argument("--demo", action="store_true", help="跑 3 个示例展示认知→job 流程（不真生图）")
    ap.add_argument("--done", nargs="+", metavar=("JOB_ID", "ARTIFACT"),
                    help="上层生图完成后回写登记")
    ap.add_argument("--status", action="store_true", help="打印登记表")
    ap.add_argument("--json", action="store_true", help="以纯 JSON 输出 job，供上层解析后调 ImageGen")
    args = ap.parse_args()

    if args.demo:
        return _demo()
    if args.status:
        return _status()
    if args.done:
        return _done(args.done)

    text = " ".join(args.text).strip()
    if not text:
        print("用法: dialog2image.py \"语义需求\" [--count N] [--size WxH] [--json]", file=sys.stderr)
        print("      dialog2image.py --demo | --status | --done <job_id> <图片路径...>", file=sys.stderr)
        return 1

    if not _require_model(args.json):
        return 1
    return 0 if _run_one(text, args.count, args.size, as_json=args.json) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.stderr.write("\n已中断\n")
        sys.exit(130)
    except Exception as exc:
        sys.stderr.write("[错误] 编排失败：%s: %s\n" % (type(exc).__name__, exc))
        sys.exit(1)

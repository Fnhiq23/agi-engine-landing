#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compute_connector.py —— 大脑算力连接器（本机算力探测 + 全网免费算力目录 + 宪法合规判定）

按创始人指令"打造一个连接器，重点全网扫描可免费GPU与CPU、免费接入与训练"落地。
但严格受宪法 v4.4 约束，诚实边界不可删改：

能做的（已实现）：
  1. 本机算力真实探测：CPU 核数/频率/内存/磁盘/CUDA/ROCm/MPS/torch 后端，如实记录。
  2. 全网免费算力目录：把联网调研的公开免费 GPU/CPU 渠道固化为静态 JSON（零运行时网络请求），
     含配额/是否需账号/是否需上传数据等客观事实。
  3. 宪法合规判定：按第零铁律（核心资产不外泄）+ TI2（训练回路零外部模型调用）逐通道判定
     core_corpus_training：仅本机 CPU=ALLOW，全部外部免费 GPU=DENY。
  4. 脱敏接入方案：对 DENY 通道给出"如何合法借用"的方案——只跑零数据外发的评估脚本，
     或用用户自有已脱敏/合成语料在用户本人账号自助实验，绝不自动上传本项目核心资产。

不能做的（如实拒绝，A4）：
  - 不自动把本机会话/产出物/知识库/internal 上传到任何外部平台训练（A1 第零铁律 + I3）。
  - 训练回路不调用任何第三方付费模型/闭源 API（TI2）；连接器不做任何网络请求。
  - 不谎称"已接入免费GPU训练"——本机 cuda=False，实测为准。
  - 不动用积分：所有外部通道 cost=0 层级的客观登记，接入与否由用户本人账号决定。

宪法遵从：TI1 语料自生成（本机采集函数 _probe_local 自取硬件事实）；TI2 零外部模型调用
（本脚本零 requests/urllib/任何网络调用）；TI4 自主可审计（产出 connector_report.json）。
零新增公理：本连接器是既有 A1/A4/TI2 的工程执行体，非新能力宣称。

用法：
  python3 compute_connector.py --scan        # 本机算力真实探测 + 目录合规判定
  python3 compute_connector.py --plan kaggle # 输出某外部通道的合规脱敏接入方案
  python3 compute_connector.py --stat        # 查看已生成报告
"""
import os
import sys
import json
import platform
import argparse
from datetime import datetime, timezone, timedelta

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_PATH = os.path.join(HERE, "free_compute_catalog.json")
REPORT_PATH = os.path.join(HERE, "output", "llm-layer-v2", "connector_report.json")  # *_REPORT_PATH TI4


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _collect():
    """TI1：本机算力事实自取（非外部数据集）。"""
    import torch
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
        "mps_available": bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()),
        "rocm": getattr(torch.version, "hip", None),
    }
    try:
        info["torch_threads"] = torch.get_num_threads()
    except Exception:
        info["torch_threads"] = None
    mem = {}
    try:
        for line in open("/proc/meminfo", encoding="utf-8"):
            if ":" in line:
                k, v = line.split(":", 1)
                mem[k.strip()] = v.strip()
        info["mem_total_kb"] = mem.get("MemTotal")
        info["mem_available_kb"] = mem.get("MemAvailable")
    except Exception:
        info["mem_total_kb"] = None
    try:
        du = os.statvfs(HERE)
        info["disk_free_gb"] = round(du.f_bavail * du.f_frsize / (1024 ** 3), 2)
    except Exception:
        info["disk_free_gb"] = None
    if info["cuda_available"]:
        try:
            info["gpu_name"] = torch.cuda.get_device_name(0)
        except Exception:
            pass
    return info


def _load_catalog():
    if not os.path.exists(CATALOG_PATH):
        return {"channels": [], "training_policy": {}}
    return json.load(open(CATALOG_PATH, encoding="utf-8"))


def _verdict(channel, local):
    """按第零铁律 + TI2 逐通道判定核心语料训练是否允许。"""
    cid = channel.get("id")
    if cid == "local-cpu":
        return "ALLOW", "本机CPU，零数据外发；符合第零铁律与TI2，可投喂核心语料"
    reasons = []
    if channel.get("data_upload_required"):
        reasons.append("需向第三方上传训练数据")
    if channel.get("account_required"):
        reasons.append("需第三方账号授权")
    reasons.append("违反第零铁律（核心资产不外泄）与TI2（训练回路零外部调用）")
    return "DENY", "；".join(reasons)


def scan():
    local = _collect()
    cat = _load_catalog()
    evaluated = []
    for ch in cat.get("channels", []):
        v, why = _verdict(ch, local)
        item = dict(ch)
        item["verdict"] = v
        item["verdict_reason"] = why
        evaluated.append(item)
    allow = [c["id"] for c in evaluated if c["verdict"] == "ALLOW"]
    deny = [c["id"] for c in evaluated if c["verdict"] == "DENY"]
    local_ready = bool(local.get("cuda_available") or local.get("mps_available"))
    report = {
        "connector_version": "v1.0", "scanned_at": _now(),
        "honesty": ("本机算力探测为实时真实值；免费算力目录为联网调研固化的静态事实，运行时零网络请求；"
                    "合规判定执行宪法v4.4第零铁律+TI2，非能力宣称；未谎称已接入外部GPU。"),
        "local_compute": local,
        "local_accelerator": ("GPU可用" if local.get("cuda_available") else
                              ("MPS可用" if local.get("mps_available") else "无GPU/MPS，仅CPU")),
        "catalog_version": cat.get("catalog_version"),
        "research_method": cat.get("research_method"),
        "channels": evaluated,
        "summary": {
            "total_channels": len(evaluated),
            "core_training_allowed": allow,
            "core_training_denied": deny,
            "conclusion": ("唯一可投喂核心语料的通道：%s；其余外部免费算力全部DENY（需上传数据到第三方，违反第零铁律/TI2）。"
                           % ", ".join(allow)),
        },
        "constitutional_basis": cat.get("training_policy", {}),
    }
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return report


def plan(channel_id):
    cat = _load_catalog()
    ch = next((c for c in cat.get("channels", []) if c["id"] == channel_id), None)
    if not ch:
        return {"error": "未知通道: %s" % channel_id}
    v, why = _verdict(ch, {})
    if v == "ALLOW":
        return {"channel": channel_id, "verdict": v,
                "plan": "本机CPU通道：直接运行 python3 llm_layer_v2.py --train --preset large --epochs 6 投喂核心语料。"}
    return {
        "channel": channel_id, "verdict": v, "verdict_reason": why,
        "honest_boundary": "本项目不会自动上传任何核心资产到该平台；以下是用户自有语料的合规自助方案。",
        "compliant_plan": [
            "1) 零数据外发用途：仅在该平台运行不含本项目语料的算力基准/编译测试脚本（如 torch 速度基准），不上传会话/产出物/知识库。",
            "2) 自有脱敏语料：若用户本人确需放大训练规模，只能用用户本人账号、上传用户自有且已脱敏的语料，与本项目核心资产物理隔离。",
            "3) 权重回传审计：即便如此产出的权重也不得声称是'本项目大脑核心权重'；如回传须经创始人书面确认并记入审计。",
            "4) 绝不自动执行：连接器只输出本方案，不发起登录、不上传、不调用任何外部API、不动用积分。",
            "5) 额度以平台官方为准：%s 登记配额(%s)仅供客观参考，不构成可达性承诺。" % (ch["name"], ch.get("quota", "")),
        ],
        "source": ch.get("source"),
    }


def stat():
    if not os.path.exists(REPORT_PATH):
        return {"built": False}
    r = json.load(open(REPORT_PATH, encoding="utf-8"))
    r["built"] = True
    return r


def _print_scan(r):
    loc = r["local_compute"]
    print("=== 大脑算力连接器 · 本机探测 ===")
    print("CPU核数: %s  内存总量: %s  可用: %s" %
          (loc.get("cpu_count"), loc.get("mem_total_kb"), loc.get("mem_available_kb")))
    print("CUDA: %s  MPS: %s  ROCm: %s  torch: %s" %
          (loc.get("cuda_available"), loc.get("mps_available"), loc.get("rocm"), loc.get("torch")))
    print("加速结论: %s" % r["local_accelerator"])
    print("\n=== 全网免费算力目录 · 宪法合规判定（第零铁律 + TI2）===")
    print("%-18s %-24s %-8s %s" % ("通道", "GPU", "判定", "原因"))
    for c in r["channels"]:
        print("%-18s %-24s %-8s %s" %
              (c["id"], c.get("gpu", ""), c["verdict"],
               c["verdict_reason"][:40]))
    print("\n结论: %s" % r["summary"]["conclusion"])


def main():
    ap = argparse.ArgumentParser(description="大脑算力连接器（探测+目录+合规判定，零外发）")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--plan", metavar="ID")
    ap.add_argument("--stat", action="store_true")
    a = ap.parse_args()
    if a.scan:
        r = scan()
        _print_scan(r)
        print("\n报告: %s" % REPORT_PATH)
        return 0
    if a.plan:
        print(json.dumps(plan(a.plan), ensure_ascii=False, indent=2)); return 0
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return 0
    ap.print_help(); return 0


if __name__ == "__main__":
    sys.exit(main())

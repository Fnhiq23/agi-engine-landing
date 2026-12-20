#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""device_capability.py —— 设备能力探测与分级（v261，权力归用户）。

核心思路（创始人指令）："以用户的设备性能决定"能力上限；"权力应给到用户"。
本机 CPU 只能跑项目内置小模型；用户设备若有 GPU/MPS 并自备开源模型权重，
则可本地加载真实大模型。**是否下载/加载/覆盖档位/用哪个模型，决定权归用户**
（见 user_sovereignty.py），项目默认安全(default-deny)、只提供机制与透明审计。

v261 关键修正：v260 把"绝不下载/必须自备"写成项目硬规则=替用户做主；
本版改为读取用户主权策略——档位以用户覆盖优先，加载/下载以用户授权为准，
撤销前向失效。项目不再替用户预置任何选择。

宪法合规（关键）：
  - 探测零网络、零外部调用；只读本机硬件与已装库。
  - 项目默认不下载/不加载外部权重；仅当用户显式授权时，才在其自有设备上、
    由用户自己的网络与资源执行；零数据外发、零外部付费模型、零积分。
  - 宪法 TI2 禁的是"第三方付费/闭源 API/外部商用数据集/需外部下载的权重"；
    用户自有设备、用户授权、用户自担资源下本地运行的开源模型属用户自身算力资产。

诚实边界（A4）：档位是"设备能否承载"的工程判断，不是能力承诺；
实际模型加载/推理是否成功以适配器现场检测为准；本机实测档位由 scan() 给出，不预设。

用法：
  python3 device_capability.py --scan    # 探测本机设备与能力档位
  python3 device_capability.py --plan    # 给出当前设备可落地的模型方案
"""
import os, sys, json, argparse, importlib.util, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v261"
SCHEMA = "device_capability/1"
SOVEREIGNTY_NOTE = ("权力归用户：下载/加载/档位/模型选择由用户显式授权，默认安全(default-deny)，"
                    "项目只提供机制与审计，不替用户预置选择；撤销前向失效。")


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


def _has(mod):
    """只检测库是否可 import，不触发下载、不加载大模型。"""
    try:
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


def _mem_info():
    """读 /proc/meminfo（Linux）取总内存 kB；其它平台返回 None。"""
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1])
    except Exception:
        pass
    return None


def scan():
    """探测本机硬件与已装推理栈，零网络、零外部调用。"""
    info = {
        "at": _now(), "version": VERSION, "schema": SCHEMA,
        "cpu_count": os.cpu_count(),
        "mem_total_kb": _mem_info(),
        "cuda_available": False, "gpu_name": None, "vram_gb": None,
        "mps_available": False, "rocm": None,
        "torch_version": None,
        "libs": {},
    }
    # torch 与加速后端
    if _has("torch"):
        try:
            import torch
            info["torch_version"] = torch.__version__
            info["cuda_available"] = bool(torch.cuda.is_available())
            if info["cuda_available"]:
                info["gpu_name"] = torch.cuda.get_device_name(0)
                try:
                    total, _ = torch.cuda.mem_get_info(0)
                    info["vram_gb"] = round(total / (1024 ** 3), 1)
                except Exception:
                    info["vram_gb"] = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            info["mps_available"] = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
        except Exception:
            pass
    info["rocm"] = None  # 本机不主动探测 ROCm，避免误报；由用户 env 声明时可覆盖
    # 推理栈库（只检测存在，不加载模型）
    for lib in ("torch", "transformers", "diffusers", "accelerate", "safetensors",
                "whisper", "faster_whisper", "torchaudio", "soundfile", "cv2", "PIL"):
        info["libs"][lib] = _has(lib)
    # 能力分级：自动探测档位 + 用户覆盖优先（权力归用户）
    info["auto_tier"] = _tier(info)
    import user_sovereignty as us
    info["tier"] = us.effective_tier(info["auto_tier"])
    info["user_override_tier"] = info["tier"] != info["auto_tier"]
    info["capabilities"] = _capabilities(info["tier"], info)
    # 用户主权状态（决定权在用户）
    info["sovereignty"] = {
        "owner": "user", "note": SOVEREIGNTY_NOTE,
        "guards": {a: us.guard(a)["decision"] for a in us.ACTIONABLE},
        "can_download": us.can_download(),
        "can_local_load": us.can_local_load(),
        "consent_informed": bool(us.load().get("consent", {}).get("informed")),
    }
    return info


def _tier(info):
    """根据硬件给出能力档位：
       L0 仅CPU（内置小模型）
       L1 有加速但显存有限（<=8GB）或 Apple MPS（本地中小开源模型）
       L2 显存充足（>8GB）的大 GPU（本地大模型 + 文生图/视频）
    """
    if info.get("cuda_available"):
        vram = info.get("vram_gb") or 0
        return "L2" if vram > 8 else "L1"
    if info.get("mps_available"):
        return "L1"
    return "L0"


def _capabilities(tier, info):
    """声明每档位下四类能力的可用适配器来源（真实加载以 model_adapters 现场检测为准）。"""
    libs = info.get("libs", {})
    base = {
        "semantic": {"L0": "builtin:nn_brain", "L1": "local:transformers-llm", "L2": "local:transformers-llm-large"},
        "asr":      {"L0": "browser:web-speech", "L1": "local:whisper", "L2": "local:whisper-large"},
        "t2i":      {"L0": "builtin:cond_decoder", "L1": "local:diffusers-sd", "L2": "local:diffusers-sdxl"},
        "t2v":      {"L0": "builtin:ffmpeg-anim", "L1": "local:diffusers-animate", "L2": "local:video-diffusion"},
    }
    out = {}
    for cap, tiers in base.items():
        primary = tiers[tier]
        ready = _adapter_ready(primary, libs)
        out[cap] = {
            "tier": tier, "primary": primary, "primary_ready": ready,
            "builtin_fallback": tiers["L0"],
            "fallback_ready": _adapter_ready(tiers["L0"], libs),
            "effective": primary if ready else tiers["L0"],
        }
    return out


def _adapter_ready(adapter, libs):
    """判断适配器的依赖库是否齐备（权重仍需用户自备，现场检测在 model_adapters）。"""
    if adapter.startswith("builtin:"):
        return True  # 项目内置，模型权重随项目落盘
    if adapter.startswith("browser:"):
        return True  # 浏览器能力，前端现场检测
    if adapter.startswith("local:"):
        name = adapter.split(":", 1)[1]
        need = {
            "transformers-llm": ["transformers", "torch"],
            "transformers-llm-large": ["transformers", "torch", "accelerate"],
            "whisper": ["whisper", "torch"],
            "whisper-large": ["whisper", "torch", "faster_whisper"],
            "diffusers-sd": ["diffusers", "torch", "safetensors"],
            "diffusers-sdxl": ["diffusers", "torch", "safetensors", "accelerate"],
            "diffusers-animate": ["diffusers", "torch"],
            "video-diffusion": ["diffusers", "torch", "accelerate"],
        }.get(name, [])
        return all(libs.get(x) for x in need) and bool(need)
    return False


def plan(info=None):
    """给出当前设备可落地方案：每类能力用哪一档、还需用户自备什么。"""
    info = info or scan()
    out = {
        "at": _now(), "tier": info["tier"], "device": {
            "cpu_count": info.get("cpu_count"), "gpu": info.get("gpu_name"),
            "vram_gb": info.get("vram_gb"), "mps": info.get("mps_available"),
        },
        "capabilities": info["capabilities"],
        "prerequisites": {},
        "sovereignty": info.get("sovereignty"),
        "honesty": ("档位是设备承载力的工程判断,非能力承诺;是否下载/加载/覆盖档位/选模型"
                    "决定权归用户,默认安全(default-deny),用户显式授权后在其自有设备执行;"
                    "项目只提供机制与审计、不替用户预置选择、不下载/不联网/不消耗积分;"
                    "本地推理零数据外发/零外部付费模型;实际加载成功与否以适配器现场检测为准。"),
    }
    sov = info.get("sovereignty", {})
    for cap, c in info["capabilities"].items():
        if c["primary"] != c["effective"]:
            out["prerequisites"][cap] = (
                "当前设备未就绪 %s（缺库/缺权重/用户未授权），已用 %s 兜底；"
                "设备就绪且用户显式授权后可切换到 %s（决定权在你）" % (
                    c["primary"], c["effective"], c["primary"]))
        else:
            out["prerequisites"][cap] = "已就绪 %s（外部权重加载须用户授权，默认关闭）" % c["primary"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()
    if a.plan:
        print(json.dumps(plan(), ensure_ascii=False, indent=2))
    elif a.scan:
        print(json.dumps(scan(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(scan(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

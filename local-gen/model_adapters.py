#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""model_adapters.py —— 四类能力的本地模型适配器层（v260）。

四个能力接口：
  SemanticAdapter  语义理解（文本→认知向量 cog）
  ASRAdapter       语音识别（音频→文本）
  T2IAdapter       文生图（cog→图片 ndarray）
  T2VAdapter       图生视频（图片+cog→mp4）

每个能力有多个适配器实现，按设备档位自动择优：
  - builtin/browser 适配器：项目内置/浏览器能力，随项目可用（L0）。
  - local 适配器：用户设备【自备】开源模型权重（transformers/diffusers/whisper），
    在本机本地加载推理。项目【不下载任何权重】——无权重则诚实降级到 builtin。

设计要点：
  - 统一 resolve(capability) 返回当前最优"可用"适配器（现场检测库+权重）。
  - local 适配器加载失败（缺库/缺权重/推理异常）一律回退 builtin，并标注降级原因。
  - 零外部模型调用、零数据外发、零积分。用户设备上的开源模型是用户自身资产。

诚实边界：local 适配器只是"标准加载接口 + 现场检测"，不是项目自带大模型；
是否真的能跑取决于用户设备是否安装了对应库并自备了权重文件。
"""
import os, sys, json, glob, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v260"
SCHEMA = "model_adapters/1"
# 用户自备权重的本机搜索目录（只读检测，不下载、不联网）
USER_MODEL_DIRS = [
    os.environ.get("LOCAL_LLM_DIR"),
    os.environ.get("LOCAL_SD_DIR"),
    os.environ.get("LOCAL_WHISPER_DIR"),
    os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub"),
    os.path.join(os.path.expanduser("~"), "models"),
    os.path.join(HERE, "user_models"),  # 用户可把权重放这里
]
USER_MODEL_DIRS = [d for d in USER_MODEL_DIRS if d]


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


def _find_weights(extensions=(".safetensors", ".bin", ".pt", ".gguf", ".onnx")):
    """只读扫描用户自备权重目录，返回找到的权重文件列表（不下载）。"""
    found = []
    for d in USER_MODEL_DIRS:
        if not os.path.isdir(d):
            continue
        try:
            for ext in extensions:
                for p in glob.glob(os.path.join(d, "**", "*" + ext), recursive=True):
                    found.append(p)
                    if len(found) >= 20:
                        return found
        except Exception:
            pass
    return found


def _lib(mod):
    import importlib.util
    try:
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


# ---------------- 语义理解适配器 ----------------
class SemanticAdapter:
    cap = "semantic"

    def builtin(self, text):
        import neural_core as nc
        return {"ok": True, "adapter": "builtin:nn_brain", "cog": nc.understand(text)}

    def local(self, text, model_dir=None):
        """用户设备自备 transformers 因果语言模型时的本地语义推理接口。"""
        if not (_lib("transformers") and _lib("torch")):
            return {"ok": False, "reason": "缺 transformers/torch"}
        weights = _find_weights()
        if not weights:
            return {"ok": False, "reason": "用户设备未检测到自备权重（不下载）"}
        # 有库有权重：给出可执行加载方案（真正加载需 model_dir 指向具体 HF 目录）
        # 这里不擅自加载未知权重（避免误加载/越权），返回就绪信号让调用方显式指定。
        return {"ok": False, "reason": "检测到权重但需显式 model_dir 指定（避免误加载）",
                "weights_found": [os.path.basename(w) for w in weights[:5]]}

    def resolve(self, text):
        loc = self.local(text)
        if loc["ok"]:
            return loc
        b = self.builtin(text)
        b["fallback_reason"] = loc.get("reason")
        return b


# ---------------- 语音识别适配器 ----------------
class ASRAdapter:
    cap = "asr"

    def browser(self, audio_text):
        """浏览器 Web Speech API 已在前端转写，后端接收文本即完成。"""
        return {"ok": True, "adapter": "browser:web-speech", "text": audio_text}

    def local(self, audio_path):
        """用户设备自备 whisper 权重时的本地语音识别接口。"""
        if not (_lib("whisper") and _lib("torch")):
            return {"ok": False, "reason": "缺 whisper/torch"}
        weights = _find_weights()
        if not weights:
            return {"ok": False, "reason": "用户设备未检测到自备 whisper 权重（不下载）"}
        # 真正加载：whisper.load_model(name, device=...) 由调用方在明确授权下执行
        return {"ok": False, "reason": "检测到权重；本地 whisper 推理需调用方显式 load_model（避免误加载）",
                "weights_found": [os.path.basename(w) for w in weights[:5]]}

    def resolve(self, audio_text):
        # 本项目链路里语音转文字走浏览器，后端收到的是文本
        return self.browser(audio_text)


# ---------------- 文生图适配器 ----------------
class T2IAdapter:
    cap = "t2i"

    def builtin(self, cog, seed=None):
        import neural_core as nc
        path, arr = nc.generate_image(cog, seed=seed)
        return {"ok": True, "adapter": "builtin:cond_decoder", "path": path, "arr": arr}

    def local(self, cog, model_dir=None):
        if not (_lib("diffusers") and _lib("torch") and _lib("safetensors")):
            return {"ok": False, "reason": "缺 diffusers/torch/safetensors"}
        weights = _find_weights()
        if not weights:
            return {"ok": False, "reason": "用户设备未检测到自备文生图权重（不下载）"}
        return {"ok": False, "reason": "检测到权重；本地 Stable Diffusion 推理需显式 model_dir（避免误加载）",
                "weights_found": [os.path.basename(w) for w in weights[:5]]}

    def resolve(self, cog, seed=None):
        loc = self.local(cog)
        if loc["ok"]:
            return loc
        b = self.builtin(cog, seed=seed)
        b["fallback_reason"] = loc.get("reason")
        return b


# ---------------- 图生视频适配器 ----------------
class T2VAdapter:
    cap = "t2v"

    def builtin(self, cog, img_arr, seconds=4):
        import neural_core as nc
        path, frames = nc.generate_video(cog, img_arr, seconds=seconds)
        return {"ok": True, "adapter": "builtin:ffmpeg-anim", "path": path, "frames": frames}

    def local(self, cog, img_arr):
        if not (_lib("diffusers") and _lib("torch")):
            return {"ok": False, "reason": "缺 diffusers/torch"}
        weights = _find_weights()
        if not weights:
            return {"ok": False, "reason": "用户设备未检测到自备视频模型权重（不下载）"}
        return {"ok": False, "reason": "检测到权重；本地视频扩散推理需显式 model_dir（避免误加载）",
                "weights_found": [os.path.basename(w) for w in weights[:5]]}

    def resolve(self, cog, img_arr, seconds=4):
        loc = self.local(cog, img_arr)
        if loc["ok"]:
            return loc
        b = self.builtin(cog, img_arr, seconds=seconds)
        b["fallback_reason"] = loc.get("reason")
        return b


ADAPTERS = {
    "semantic": SemanticAdapter(),
    "asr": ASRAdapter(),
    "t2i": T2IAdapter(),
    "t2v": T2VAdapter(),
}


def detect(capability):
    """检测某能力当前可用的最优适配器（不执行推理）。"""
    a = ADAPTERS[capability]
    local_method = getattr(a, "local", None)
    info = {"capability": capability, "user_weight_dirs": USER_MODEL_DIRS,
            "weights_found": [os.path.basename(w) for w in _find_weights()[:10]]}
    if local_method:
        # 用空输入探测依赖/权重（local 方法不依赖具体输入）
        probe_args = {"semantic": (""), "t2i": ({}), "t2v": ({}, None)}.get(capability, ())
        try:
            info["local"] = local_method(*probe_args) if isinstance(probe_args, tuple) else local_method(probe_args)
        except Exception as e:
            info["local"] = {"ok": False, "reason": f"探测异常: {e}"}
    else:
        info["local"] = {"ok": False, "reason": "该能力走浏览器/内置，无 local 适配器"}
    info["builtin_adapter"] = {
        "semantic": "builtin:nn_brain", "asr": "browser:web-speech",
        "t2i": "builtin:cond_decoder", "t2v": "builtin:ffmpeg-anim",
    }[capability]
    info["effective"] = info["local"].get("source") if info["local"].get("ok") else info["builtin_adapter"]
    return info


def detect_all():
    return {cap: detect(cap) for cap in ADAPTERS}


def main():
    print(json.dumps(detect_all(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

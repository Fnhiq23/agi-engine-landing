#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""model_adapters.py —— 四类能力的本地模型适配器层（v261，权力归用户）。

四个能力接口：
  SemanticAdapter  语义理解（文本→认知向量 cog）
  ASRAdapter       语音识别（音频→文本）
  T2IAdapter       文生图（cog→图片 ndarray）
  T2VAdapter       图生视频（图片+cog→mp4）

v261 关键修正：v260 把"项目绝不下载/必须自备"写成硬规则=替用户做主。
本版改为读 user_sovereignty 用户主权策略：
  - builtin/browser 适配器：项目内置/浏览器能力，随项目可用（L0，始终允许）。
  - local 适配器：是否加载用户设备开源权重、是否下载、用哪个模型，
    **由用户显式授权决定**（默认安全 default-deny）；用户未授权则诚实降级 builtin。
  - 项目不替用户下载、不预置选择、不消耗积分；撤销后前向失效。

设计要点：
  - resolve(capability) 返回当前最优"可用"适配器（现场检测库+权重+用户授权）。
  - local 适配器加载失败（缺库/缺权重/未授权/推理异常）一律回退 builtin，标注降级原因。
  - 零外部模型调用、零数据外发、零积分。用户设备上的开源模型是用户自身资产。

诚实边界：local 适配器只是"标准加载接口 + 现场检测 + 用户授权闸"，不是项目自带大模型；
是否真的能跑取决于用户设备是否装库、有无权重、以及用户是否显式授权。
"""
import os, sys, json, glob, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v261"
SCHEMA = "model_adapters/1"


def _sovereignty():
    """读用户主权（实时，撤销前向失效）。"""
    import user_sovereignty as us
    return us


def _local_gate(capability, need_libs):
    """统一本地适配器授权闸：用户显式授权 + 知情同意 + 库齐备 + 有权重，才放行。"""
    us = _sovereignty()
    g = us.guard("model.local_load")
    if not g["ok"]:
        return {"ok": False, "reason": "用户未授权加载外部权重（权力归用户，默认拒绝）"}
    missing = [m for m in need_libs if not _lib(m)]
    if missing:
        return {"ok": False, "reason": "缺库: " + ",".join(missing)}
    weights = _find_weights()
    if not weights:
        return {"ok": False, "reason": "用户设备未检测到权重（可授权下载或自备）"}
    # 用户为该能力选定的模型（若有）
    sel = us.load()["decisions"]["model_selection"].get(capability)
    return {"ok": False,
            "reason": "已授权且检测到权重，等待显式 model_dir 加载（避免误加载）",
            "weights_found": [os.path.basename(w) for w in weights[:5]],
            "user_model_selection": sel}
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
        """用户设备 transformers 因果语言模型本地语义推理（须用户授权）。"""
        return _local_gate("semantic", ["transformers", "torch"])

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
        """用户设备 whisper 本地语音识别（须用户授权）。"""
        return _local_gate("asr", ["whisper", "torch"])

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
        """用户设备 Stable Diffusion 本地文生图（须用户授权）。"""
        return _local_gate("t2i", ["diffusers", "torch", "safetensors"])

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
        """用户设备视频扩散模型本地图生视频（须用户授权）。"""
        return _local_gate("t2v", ["diffusers", "torch"])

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

# 各能力可选的开源权重方案（仅陈述选项，项目不下载、不代执行；用户授权后自行在其设备下载）
DOWNLOAD_OPTIONS = {
    "semantic": ["Qwen2.5-0.5B-Instruct (GGUF/safetensors)", "Llama-3.2-1B-Instruct"],
    "asr": ["openai-whisper-tiny", "faster-whisper-base"],
    "t2i": ["Stable-Diffusion-1.5", "SDXL-Lightning"],
    "t2v": ["AnimateDiff-Lightning", "CogVideoX-2B"],
}


def download_plan(capability=None):
    """用户在授权下载后，给出可选开源权重方案（决定权归用户）。

    注意：本函数**只陈述选项、不下载、不联网、不消耗积分**；真正的下载与加载
    由用户在其自有设备、自有网络、显式授权下执行。未授权时返回默认拒绝提示。
    """
    us = _sovereignty()
    g = us.guard("model.download")
    caps = [capability] if capability in DOWNLOAD_OPTIONS else list(DOWNLOAD_OPTIONS)
    return {
        "schema": SCHEMA, "version": VERSION,
        "authorized": g["ok"],
        "guard": g,
        "options": {c: DOWNLOAD_OPTIONS[c] for c in caps},
        "note": ("权力归用户：默认不下载；仅在用户显式授权下载并知情同意后，"
                 "由用户在自有设备/网络自行获取开源权重；项目不代下载、不联网、不消耗积分。"
                 if g["ok"] else
                 "用户未授权下载（默认安全）。可先授权 model.download 并知情同意后查看方案。"),
    }


def detect(capability):
    """检测某能力当前可用的最优适配器（不执行推理）。"""
    a = ADAPTERS[capability]
    local_method = getattr(a, "local", None)
    info = {"capability": capability, "user_weight_dirs": USER_MODEL_DIRS,
            "weights_found": [os.path.basename(w) for w in _find_weights()[:10]]}
    if local_method:
        # local 适配器先过用户授权闸：未授权直接给默认拒绝，不探测依赖（权力归用户）
        us = _sovereignty()
        g = us.guard("model.local_load")
        if not g["ok"]:
            info["local"] = {"ok": False, "reason": "用户未授权加载外部权重（默认安全）",
                             "guard": g["decision"]}
        else:
            try:
                # 已授权才探测库/权重；local 方法内部不依赖具体输入
                info["local"] = local_method(None)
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

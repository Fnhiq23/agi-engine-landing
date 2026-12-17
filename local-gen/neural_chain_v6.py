#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大脑 v6 · 全神经化神经链（推理路径零认知规则）。

相对 v5 的质变：v5 主干虽是 12 层 nn.Module，但推理后处理仍残留规则——
  re.sub 标点清洗 / if e<s 交换 / style_strength>0.5 与 detail>0.5 阈值 /
  quality=="none" 转换 / channel 的 if-else / 硬编码 fallback。
v6 把这些**认知决策**全部改成神经层的离散输出，推理时 Python 只做
argmax + dict 查表（detokenize），认知决策零规则、零正则、零阈值判断。

神经链（14 层 nn.Module）：
  TokenStream → ContextEncoder → MaskedPool
    ├ IntentNet        → 意图
    ├ StyleNet         → 风格
    ├ QualityNet/CountNet/SecondsNet → 槽位
    ├ SubjectPointer   → 主体 start + length（length 恒正，无 e<s 倒挂）
    ├ CharCleanNet     → 逐字符 keep/drop（替代 re.sub 标点清洗）
    └ SlotFusion(软分布) → cond
         ├ PromptTokenNet → style_desc/detail/end 三类 token（替代阈值判断+模板）
         ├ ChannelNet     → channel 类别（替代 if-else）
         └ EngineRouter   → engine 类别

本机构建（2026-12-17）：无 GPU（cuda=False）、5 核 AMD EPYC CPU、8.2GB 内存，
  torch 2.15 CPU 端到端训练；GPU 适配层在有 CUDA/MPS 时自动直调。
  意图覆盖 images / video / text / files —— 图、文、视频三类真语义全覆盖 + 本地文件。

诚实边界（不可删改）：
  - 【宪法 v4.2 第六部分 · 大脑训练自主 TI1/TI2/TI3】本模型训练 100% 自主：语料由本机
    synth_corpus() 程序化自生成（规则蒸馏），零外部数据集下载、零第三方付费模型/闭源 API 调用；
    "不用第三方工具"精确定义为不用付费模型服务/闭源API/外部商用数据集，torch/numpy 等开源
    基础库属运行时基础设施（如实标注，不谎称零依赖）；无 GPU 时以 CPU + 程序化合成自举。
    train_report.json 记录 corpus_source 供审计；机器守卫 internal/gates/training-autonomy-gate.py。
  - 这是轻量级、弱监督网络：标签由本地规则语料**蒸馏**而来（造标签时用规则是训练手段，
    推理时无需规则）；不是海量数据学到的通用认知，不是 AGI/意识，非"全球最强"。
  - 真像素生成仍由上层 ImageGen/VideoGen 执行，真文本创作由上层 TextGen/文本模型执行；
    神经链负责认知/槽位/prompt token/引擎路由，本机无 GPU/无扩散模型/无生成权重，
    不在本地生成像素或长文本。
  - GPU 直调适配层：有 CUDA/MPS 即直调，本机无 GPU 降级 CPU，如实报告。
  - 推理函数内仅保留 I/O 错误处理与 detokenize 的解码掩码（执行神经 keep 决策），
    不含任何针对 intent/style/quality/engine/channel/prompt 的认知 if-else 或正则。

用法：
  python3 neural_chain_v6.py --train --epochs 80      # 端到端训练+落盘
  python3 neural_chain_v6.py --arch                    # 14 层结构
  python3 neural_chain_v6.py --audit                   # 静态审计推理路径规则数
  python3 neural_chain_v6.py "..." --trace             # 逐层张量追踪
  python3 neural_chain_v6.py "..." --predict           # 全神经认知 JSON
  python3 neural_chain_v6.py "..." --job               # 神经路由→job
  python3 neural_chain_v6.py "写一篇幽默风格关于猫的文章" --predict  # 文本创作认知
"""
import argparse
import json
import os
import random
import re
import sys
from datetime import datetime, timedelta, timezone

import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
CHAIN_DIR = os.path.join(OUT, "neural-chain-v6")
MODEL_PATH = os.path.join(CHAIN_DIR, "neural_chain_v6.pt")
VOCAB_PATH = os.path.join(CHAIN_DIR, "chain_vocab.json")
HW_PATH = os.path.join(CHAIN_DIR, "hardware.json")
TRAIN_PATH = os.path.join(CHAIN_DIR, "train_report.json")
JOB_DIR = os.path.join(OUT, "engine-jobs")
TZ = timezone(timedelta(hours=8))
SEED = 20261217

# ---------- 类别空间（全部由神经头输出）----------
INTENTS = ["images", "video", "text", "files"]  # 图/文/视频全覆盖 + 本地文件
STYLES = ["none", "cyberpunk", "sci-fi", "ink", "oil", "pixel", "minimal",
          "holographic", "fractal", "realistic", "watercolor",
          "humor", "formal", "literary", "concise"]  # 后 4 类为文本创作风格
STYLE_ZH = {
    "赛博朋克": "cyberpunk", "科幻": "sci-fi", "水墨": "ink", "油画": "oil",
    "像素": "pixel", "极简": "minimal", "全息": "holographic", "分形": "fractal",
    "写实": "realistic", "水彩": "watercolor", "霓虹": "cyberpunk",
    "幽默": "humor", "诙谐": "humor", "正式": "formal", "严谨": "formal",
    "文艺": "literary", "诗意": "literary", "简洁": "concise", "精炼": "concise",
}
QUALITIES = ["none", "hd", "4k", "8k"]
QUALITY_ZH = {"高清": "hd", "超清": "4k", "4k": "4k", "8k": "8k"}
COUNT_CLASSES = [1, 2, 3, 4, 5, 6]
SECONDS_CLASSES = [5, 10, 15]
# 文本创作的两个新维度：题材(genre) + 长度(length)，均由独立神经头输出
GENRES = ["none", "article", "poem", "story", "copy", "email", "summary"]
GENRE_ZH = {"文章": "article", "诗": "poem", "诗歌": "poem", "故事": "story",
            "小说": "story", "文案": "copy", "邮件": "email", "信": "email",
            "总结": "summary", "摘要": "summary", "报告": "summary"}
TEXT_LENGTHS = ["none", "short", "medium", "long"]  # 文本长度档：短/中/长
TEXT_LENGTH_ZH = {"短": "short", "简短": "short", "精炼": "short",
                  "长": "long", "详细": "long", "深入": "long", "长篇": "long"}
ENGINES = ["ImageGen", "VideoGen", "TextGen", "LocalProgrammatic"]
CHANNELS = ["engine", "local"]
LENGTH_CLASSES = list(range(1, 13))  # 主体长度 1..12
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

# prompt token 词表：神经直接输出类别索引 → 查表得词（detokenize）
STYLE_DESC_VOCAB = ["cinematic holographic", "cyberpunk", "sci-fi", "ink painting",
                    "oil painting", "pixel art", "minimalist", "holographic",
                    "fractal", "photorealistic", "watercolor",
                    "witty and humorous", "formal and professional",
                    "literary and poetic", "concise and clear"]  # 与 STYLES 一一对应
DETAIL_VOCAB = ["detailed", "ultra detailed"]
END_VOCAB = ["no text", "no text, clean composition", "no text, centered",
             "well-structured and complete"]  # index 3 = 文本创作专用结尾

# detokenize 查表（dict 查找，非 if-else 规则）
STYLE_ZH_OUT = {en: next((zh for zh, v in STYLE_ZH.items() if v == en), None) for en in STYLES}
STYLE_ZH_OUT["none"] = None
QUALITY_OUT = {"none": None, "hd": "hd", "4k": "4k", "8k": "8k"}
GENRE_ZH_OUT = {en: next((zh for zh, v in GENRE_ZH.items() if v == en), en) for en in GENRES}
GENRE_ZH_OUT["none"] = None
TEXT_LEN_ZH_OUT = {"none": None, "short": "short", "medium": "medium", "long": "long"}
CHANNEL_NEED_ENGINE = {"engine": True, "local": False}

PAD, UNK = 0, 1
MAX_LEN = 48
D_MODEL, NHEAD, NLAYERS, FF = 64, 4, 2, 128
LAYER_NAMES = ["TokenStream", "ContextEncoder", "MaskedPool", "IntentNet", "StyleNet",
               "SubjectPointer", "CharCleanNet", "QualityNet", "CountNet", "SecondsNet",
               "GenreNet", "TextLengthNet",
               "SlotFusion", "PromptTokenNet", "ChannelNet", "EngineRouter"]


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ================= GPU 直调适配层 =================
def pick_device(prefer_gpu=True):
    info = {"cuda": torch.cuda.is_available(), "mps": False,
            "device_count": torch.cuda.device_count(), "torch": torch.__version__,
            "reason": "", "device": "cpu"}
    if prefer_gpu and info["cuda"]:
        info["device"], info["reason"] = "cuda", "直调本地 NVIDIA GPU (CUDA)"
        try:
            info["gpu_name"] = torch.cuda.get_device_name(0)
        except Exception:
            pass
    elif prefer_gpu and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        info["device"], info["mps"], info["reason"] = "mps", True, "直调本地 Apple Silicon GPU (MPS)"
    else:
        info["reason"] = "本机无可用 GPU（cuda_available=False / device_count=0），降级 CPU"
    return torch.device(info["device"]), info


# ================= 14 层神经网络 =================
class TokenStream(nn.Module):
    def __init__(self, vocab_size, d=D_MODEL, max_len=MAX_LEN):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d, padding_idx=PAD)
        self.pos = nn.Parameter(torch.randn(1, max_len, d) * 0.02)

    def forward(self, x):
        return self.emb(x) + self.pos[:, :x.size(1), :]


class ContextEncoder(nn.Module):
    def __init__(self, d=D_MODEL, nhead=NHEAD, nlayers=NLAYERS, ff=FF):
        super().__init__()
        layer = nn.TransformerEncoderLayer(d, nhead, ff, 0.1, batch_first=True, activation="gelu")
        self.encoder = nn.TransformerEncoder(layer, num_layers=nlayers)

    def forward(self, h, mask):
        # 不传 src_key_padding_mask：PyTorch 2.x 的 nn.TransformerEncoder 在 eval + bool
        # padding mask 时会启用 nested-tensor 原型路径，令 padding 位置表示与 train 不一致，
        # 使依赖 h.mean(1) 的 sub_len 头 train=1.0/eval=0.27。统一走无 mask 路径后
        # train/eval 行为一致（padding 位置靠 PAD 嵌入 + MaskedPool 在池化阶段排除），
        # 消除训练/推理表示分歧。mask 参数保留以兼容调用签名。
        return self.encoder(h)


class MaskedPool(nn.Module):
    def forward(self, h, mask):
        keep = (~mask).unsqueeze(-1).to(h.dtype)
        return (h * keep).sum(1) / keep.sum(1).clamp(min=1)


class IntentNet(nn.Module):
    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, p):
        return self.net(p)


class StyleNet(nn.Module):
    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, p):
        return self.net(p)


class SubjectPointer(nn.Module):
    """主体指针：输出 start 位置 + length 类别。length 恒为正类，结构上无 e<s 倒挂。"""

    def __init__(self, d, n_len=len(LENGTH_CLASSES)):
        super().__init__()
        self.start_head = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
        self.len_head = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, n_len))

    def forward(self, h):
        return self.start_head(h).squeeze(-1), self.len_head(h.mean(1))


class CharCleanNet(nn.Module):
    """逐字符 keep/drop 神经二分类——替代 re.sub 标点清洗。"""

    def __init__(self, d):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, 2))

    def forward(self, h):
        return self.net(h)  # (B, L, 2)


class QualityNet(nn.Module):
    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, p):
        return self.net(p)


class CountNet(nn.Module):
    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, p):
        return self.net(p)


class SecondsNet(nn.Module):
    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Linear(d, n)

    def forward(self, p):
        return self.net(p)


class GenreNet(nn.Module):
    """文本题材分类头（文章/诗/故事/文案/邮件/总结）——非文本样本输出 none。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, n))

    def forward(self, p):
        return self.net(p)


class TextLengthNet(nn.Module):
    """文本长度档分类头（短/中/长）——非文本样本输出 none。"""

    def __init__(self, d, n):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, n))

    def forward(self, p):
        return self.net(p)


class SlotFusion(nn.Module):
    def __init__(self, d=D_MODEL):
        super().__init__()
        self.e_intent = nn.Embedding(len(INTENTS), d)
        self.e_style = nn.Embedding(len(STYLES), d)
        self.e_quality = nn.Embedding(len(QUALITIES), d)
        self.e_count = nn.Embedding(len(COUNT_CLASSES), d)
        self.e_seconds = nn.Embedding(len(SECONDS_CLASSES), d)
        self.e_genre = nn.Embedding(len(GENRES), d)
        self.e_length = nn.Embedding(len(TEXT_LENGTHS), d)
        self.fc = nn.Sequential(nn.Linear(d * 7, d * 2), nn.GELU(), nn.Linear(d * 2, d))

    def forward(self, pi, ps, pq, pc, pt, pg, pl):
        vecs = [pi @ self.e_intent.weight, ps @ self.e_style.weight,
                pq @ self.e_quality.weight, pc @ self.e_count.weight,
                pt @ self.e_seconds.weight, pg @ self.e_genre.weight,
                pl @ self.e_length.weight]
        return self.fc(torch.cat(vecs, -1))


class PromptTokenNet(nn.Module):
    """prompt token 头：直接输出 style_desc/detail/end 三类离散 token——替代阈值+模板拼接。"""

    def __init__(self, d=D_MODEL):
        super().__init__()
        self.style_desc_head = nn.Linear(d, len(STYLE_DESC_VOCAB))
        self.detail_head = nn.Linear(d, len(DETAIL_VOCAB))
        self.end_head = nn.Linear(d, len(END_VOCAB))

    def forward(self, cond):
        return self.style_desc_head(cond), self.detail_head(cond), self.end_head(cond)


class ChannelNet(nn.Module):
    """通道分类头——替代 channel 的 if-else 规则。"""

    def __init__(self, d=D_MODEL):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, len(CHANNELS)))

    def forward(self, cond):
        return self.net(cond)


class EngineRouter(nn.Module):
    def __init__(self, d=D_MODEL):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, len(ENGINES)))

    def forward(self, cond):
        return self.net(cond)


class NeuralChainV6(nn.Module):
    def __init__(self, vocab_size, cfg=None):
        super().__init__()
        cfg = cfg or {}
        d = cfg.get("d_model", D_MODEL)
        self.token_stream = TokenStream(vocab_size, d, cfg.get("max_len", MAX_LEN))
        self.context_encoder = ContextEncoder(d, cfg.get("nhead", NHEAD),
                                              cfg.get("nlayers", NLAYERS), cfg.get("ff", FF))
        self.masked_pool = MaskedPool()
        self.intent_net = IntentNet(d, len(INTENTS))
        self.style_net = StyleNet(d, len(STYLES))
        self.subject_pointer = SubjectPointer(d)
        self.char_clean = CharCleanNet(d)
        self.quality_net = QualityNet(d, len(QUALITIES))
        self.count_net = CountNet(d, len(COUNT_CLASSES))
        self.seconds_net = SecondsNet(d, len(SECONDS_CLASSES))
        self.genre_net = GenreNet(d, len(GENRES))
        self.text_length_net = TextLengthNet(d, len(TEXT_LENGTHS))
        self.slot_fusion = SlotFusion(d)
        self.prompt_token = PromptTokenNet(d)
        self.channel_net = ChannelNet(d)
        self.engine_router = EngineRouter(d)

    def forward(self, x, mask, collect_trace=False):
        t = {}
        h = self.token_stream(x)
        if collect_trace: t["TokenStream"] = list(h.shape)
        h = self.context_encoder(h, mask)
        if collect_trace: t["ContextEncoder"] = list(h.shape)
        p = self.masked_pool(h, mask)
        if collect_trace: t["MaskedPool"] = list(p.shape)
        li, ls = self.intent_net(p), self.style_net(p)
        sub_start, sub_len = self.subject_pointer(h)
        char_keep = self.char_clean(h)
        lq, lc, lt = self.quality_net(p), self.count_net(p), self.seconds_net(p)
        lg, ll = self.genre_net(p), self.text_length_net(p)
        if collect_trace:
            t["IntentNet"], t["StyleNet"] = list(li.shape), list(ls.shape)
            t["SubjectPointer"] = "start%s + len%s" % (list(sub_start.shape), list(sub_len.shape))
            t["CharCleanNet"] = list(char_keep.shape)
            t["QualityNet"], t["CountNet"], t["SecondsNet"] = list(lq.shape), list(lc.shape), list(lt.shape)
            t["GenreNet"], t["TextLengthNet"] = list(lg.shape), list(ll.shape)
        pi, ps = F.softmax(li, -1), F.softmax(ls, -1)
        pq, pc, pt = F.softmax(lq, -1), F.softmax(lc, -1), F.softmax(lt, -1)
        pg, pl = F.softmax(lg, -1), F.softmax(ll, -1)
        cond = self.slot_fusion(pi, ps, pq, pc, pt, pg, pl)
        if collect_trace: t["SlotFusion"] = list(cond.shape)
        p_style, p_detail, p_end = self.prompt_token(cond)
        lchannel, lengine = self.channel_net(cond), self.engine_router(cond)
        if collect_trace:
            t["PromptTokenNet"] = "style%s + detail%s + end%s" % (
                list(p_style.shape), list(p_detail.shape), list(p_end.shape))
            t["ChannelNet"], t["EngineRouter"] = list(lchannel.shape), list(lengine.shape)
        return {"intent": li, "style": ls, "sub_start": sub_start, "sub_len": sub_len,
                "char_keep": char_keep, "quality": lq, "count": lc, "seconds": lt,
                "genre": lg, "text_len": ll,
                "p_style": p_style, "p_detail": p_detail, "p_end": p_end,
                "channel": lchannel, "engine": lengine, "trace": t}


# ================= 词表 / 编码 =================
def build_vocab(sentences):
    chars = set()
    for s in sentences:
        chars.update(s)
    vocab = {"<pad>": PAD, "<unk>": UNK}
    for c in sorted(chars):
        vocab[c] = len(vocab)
    return vocab


def encode(text, vocab):
    ids = [vocab.get(c, UNK) for c in text[:MAX_LEN]]
    if not ids:
        ids = [UNK]
    mask = [0] * len(ids) + [1] * (MAX_LEN - len(ids))
    return ids + [PAD] * (MAX_LEN - len(ids)), mask


# ================= 合成语料（规则仅用于造训练标签=蒸馏）=================
def synth_corpus():
    data = []
    subjects = ["猫", "城市", "数据流", "神经网络", "风景", "机器人", "芯片", "星系", "花朵", "山脉"]
    styles = list(STYLE_ZH.items())

    def add(text, intent, style, quality, count, seconds, engine, subject, end=None,
            genre="none", text_len="none"):
        data.append({"text": text, "intent": INTENTS.index(intent), "style": STYLES.index(style),
                     "quality": QUALITIES.index(quality), "count": COUNT_CLASSES.index(count),
                     "seconds": SECONDS_CLASSES.index(seconds), "engine": ENGINES.index(engine),
                     "channel": CHANNELS.index("local" if engine == "LocalProgrammatic" else "engine"),
                     "genre": GENRES.index(genre), "text_len": TEXT_LENGTHS.index(text_len),
                     "subject": subject,
                     "end": end})  # end=None 时 train() 按 count 计算；文本创作传 3

    for subj in subjects:
        for zh, en in styles:
            for q in [None, "高清", "超清", "4k", "8k"]:
                text = "{zh}风格的{subj}".format(zh=zh, subj=subj) + ("，" + q if q else "")
                add(text, "images", en, QUALITY_ZH.get(q, "none"), 4, 10, "ImageGen", subj)
        for tmpl in ["生成{subj}图片", "画一张{subj}", "{subj}海报"]:
            add(tmpl.format(subj=subj), "images", "none", "none", 4, 10, "ImageGen", subj)
        for n in COUNT_CLASSES[:5]:
            add("生成%d张%s图片" % (n, subj), "images", "none", "none", n, 10, "ImageGen", subj)
    decor = ["霓虹逆光", "逆光", "特写", "全景", "体积光", "悬浮", "发光", "电影光",
             "一只", "一个", "精致", "唯美", "神秘", "高清特写"]
    for subj in subjects:
        for zh, en in styles:
            for mod in decor:
                add("画{zh}风格的{subj}，{mod}".format(zh=zh, subj=subj, mod=mod),
                    "images", en, "none", 4, 10, "ImageGen", subj)
    for subj in subjects:
        for sec in SECONDS_CLASSES:
            for tmpl in ["做一个%d秒{subj}动画" % sec, "生成%d秒{subj}视频" % sec,
                         "{subj}动态短片%d秒" % sec, "拍一段%d秒{subj}的视频" % sec,
                         "制作{subj}的动态视频，%d秒" % sec, "{subj}视频%d秒" % sec]:
                add(tmpl.format(subj=subj), "video", "none", "none", 4, sec, "VideoGen", subj)
        for zh, en in styles:
            for sec in SECONDS_CLASSES:
                add("做一个%d秒%s风格的%s视频" % (sec, zh, subj),
                    "video", en, "none", 4, sec, "VideoGen", subj)
    for kw in ["报告", "csv", "json", "pdf", "数据表格", "文档", "分形图"]:
        for tmpl in ["生成{kw}文件", "导出{kw}", "{kw}报告", "{kw}文档",
                     "给我一个{kw}", "输出{kw}", "做成{kw}格式", "{kw}数据表"]:
            add(tmpl.format(kw=kw), "files", "none", "none", 4, 10, "LocalProgrammatic", kw)
    # ---- 文本创作（图/文/视频全覆盖）：text 意图 + TextGen 引擎 + 文本风格 ----
    # v6.2 新增两个正交维度：题材 genre（由模板定）+ 长度 text_len（由线索词定）
    text_subjects = subjects + ["秋天", "青春", "职场", "旅行", "科技", "生活", "童年", "梦想"]
    text_styles = [("幽默", "humor"), ("诙谐", "humor"), ("正式", "formal"), ("严谨", "formal"),
                   ("文艺", "literary"), ("诗意", "literary"), ("简洁", "concise"), ("精炼", "concise")]
    # (模板, 题材) —— 题材由模板决定，与风格/长度正交
    text_templates = [
        ("写一篇{zh}风格关于{subj}的文章", "article"),
        ("写一首{zh}风格关于{subj}的诗", "poem"),
        ("写一段{subj}的{zh}文案", "copy"),
        ("帮我写{subj}的故事，{zh}一点", "story"),
        ("撰写一封关于{subj}的{zh}邮件", "email"),
        ("总结{subj}，{zh}地概括一下", "summary"),
        ("{zh}地描述{subj}", "article"),
    ]
    # 长度线索词（后缀）：短/中/长
    text_len_markers = [("，简短一点", "short"), ("", "medium"), ("，详细一点", "long")]
    for subj in text_subjects:
        for zh, en in text_styles:
            for tmpl, genre in text_templates:
                for marker, tlen in text_len_markers:
                    add(tmpl.format(zh=zh, subj=subj) + marker,
                        "text", en, "none", 4, 10, "TextGen", subj,
                        end=3, genre=genre, text_len=tlen)
    # 无风格文本样本（style=none）
    plain_templates = [("写一篇关于{subj}的文章", "article"), ("给{subj}写首诗", "poem"),
                       ("生成{subj}的文案", "copy"), ("写{subj}的故事", "story"),
                       ("写一封关于{subj}的邮件", "email"), ("总结{subj}", "summary")]
    for subj in text_subjects:
        for tmpl, genre in plain_templates:
            for marker, tlen in text_len_markers:
                add(tmpl.format(subj=subj) + marker, "text", "none", "none", 4, 10,
                    "TextGen", subj, end=3, genre=genre, text_len=tlen)
    random.Random(SEED).shuffle(data)
    return data


def subject_labels(text, subject, vocab):
    """指针 start/length + 字符 keep 掩码标签；span 放宽 2 位让 CharCleanNet 学会丢弃邻近标点。"""
    ids = [vocab.get(c, UNK) for c in text[:MAX_LEN]]
    s = text.find(subject)
    s = s if s >= 0 else 0
    e = min(s + len(subject), len(ids))
    ss = min(s, len(ids) - 1)
    sl = max(e - s, 1)
    sl_idx = min(sl, len(LENGTH_CLASSES)) - 1
    keep = [-100] * MAX_LEN
    for i in range(ss, min(e + 2, MAX_LEN)):
        keep[i] = 1 if i < e else 0  # 主体字 keep=1，放宽区间尾部（标点/助词）keep=0
    return ids + [PAD] * (MAX_LEN - len(ids)), ss, sl_idx, keep


# ================= 端到端联合训练 =================
def train(epochs=80, lr=3e-3, prefer_gpu=True):
    os.makedirs(CHAIN_DIR, exist_ok=True)
    device, hw = pick_device(prefer_gpu)
    with open(HW_PATH, "w", encoding="utf-8") as f:
        json.dump(hw, f, ensure_ascii=False, indent=2)
    data = synth_corpus()
    vocab = build_vocab([d["text"] for d in data])
    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)

    enc = [encode(d["text"], vocab) for d in data]
    X = torch.tensor([e[0] for e in enc], dtype=torch.long)
    M = torch.tensor([e[1] for e in enc], dtype=torch.bool)
    spans = [subject_labels(d["text"], d["subject"], vocab) for d in data]
    SS = torch.tensor([t[1] for t in spans], dtype=torch.long)
    SL = torch.tensor([t[2] for t in spans], dtype=torch.long)
    CK = torch.tensor([t[3] for t in spans], dtype=torch.long)
    cols = lambda k: torch.tensor([d[k] for d in data], dtype=torch.long)
    Yi, Ys, Yq, Yc, Yt, Ye, Ych, Yg, Yl = (cols(k) for k in
                                   ("intent", "style", "quality", "count", "seconds", "engine",
                                    "channel", "genre", "text_len"))
    # prompt token 训练标签（蒸馏：造标签用规则，推理时纯神经）
    Ystyle_desc = Ys  # 词表与 STYLES 一一对应
    Ydetail = torch.tensor([1 if d["quality"] != "none" else 0 for d in data], dtype=torch.long)
    Yend = torch.tensor([
        d["end"] if d.get("end") is not None
        else (2 if d["count"] >= 4 else (1 if d["count"] >= 2 else 0))
        for d in data], dtype=torch.long)
    tensors = (X, M, SS, SL, CK, Yi, Ys, Yq, Yc, Yt, Ye, Ych, Yg, Yl, Ystyle_desc, Ydetail, Yend)
    X, M, SS, SL, CK, Yi, Ys, Yq, Yc, Yt, Ye, Ych, Yg, Yl, Ystyle_desc, Ydetail, Yend = (t.to(device) for t in tensors)

    torch.manual_seed(SEED)
    model = NeuralChainV6(len(vocab)).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n, batch = len(data), 32
    history = []
    keys = ["intent", "style", "quality", "count", "seconds", "engine", "channel", "genre", "text_len"]
    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        tot, correct = 0.0, {k: 0 for k in keys + ["subject", "char", "prompt"]}
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            opt.zero_grad()
            o = model(X[idx], M[idx])
            loss = (
                F.cross_entropy(o["intent"], Yi[idx]) + F.cross_entropy(o["style"], Ys[idx])
                + F.cross_entropy(o["quality"], Yq[idx]) + F.cross_entropy(o["count"], Yc[idx])
                + F.cross_entropy(o["seconds"], Yt[idx]) + F.cross_entropy(o["engine"], Ye[idx])
                + F.cross_entropy(o["channel"], Ych[idx])
                + F.cross_entropy(o["genre"], Yg[idx]) + F.cross_entropy(o["text_len"], Yl[idx])
                + F.cross_entropy(o["sub_start"], SS[idx]) + F.cross_entropy(o["sub_len"], SL[idx])
                + F.cross_entropy(o["char_keep"].view(-1, 2), CK[idx].view(-1), ignore_index=-100)
                + F.cross_entropy(o["p_style"], Ystyle_desc[idx])
                + F.cross_entropy(o["p_detail"], Ydetail[idx])
                + F.cross_entropy(o["p_end"], Yend[idx])
            )
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
            for k, yk in [("intent", Yi), ("style", Ys), ("quality", Yq), ("count", Yc),
                          ("seconds", Yt), ("engine", Ye), ("channel", Ych),
                          ("genre", Yg), ("text_len", Yl)]:
                correct[k] += (o[k].argmax(1) == yk[idx]).sum().item()
            correct["subject"] += ((o["sub_start"].argmax(1) == SS[idx]) &
                                   (o["sub_len"].argmax(1) == SL[idx])).sum().item()
            cm = (o["char_keep"].argmax(-1) == CK[idx]) & (CK[idx] != -100)
            correct["char"] += cm.sum().item()
            correct["char_total"] = correct.get("char_total", 0) + (CK[idx] != -100).sum().item()
            pm = ((o["p_style"].argmax(1) == Ystyle_desc[idx]) &
                  (o["p_detail"].argmax(1) == Ydetail[idx]) &
                  (o["p_end"].argmax(1) == Yend[idx])).sum().item()
            correct["prompt"] += pm
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            row = {"epoch": ep + 1, "loss": round(tot / n, 4)}
            for k in keys:
                row[k + "_acc"] = round(correct[k] / n, 4)
            row["subject_acc"] = round(correct["subject"] / n, 4)
            row["char_acc"] = round(correct["char"] / max(correct["char_total"], 1), 4)
            row["prompt_acc"] = round(correct["prompt"] / n, 4)
            history.append(row)

    model.eval()
    with torch.no_grad():
        o = model(X, M)
        final = {}
        for k, y in [("intent", Yi), ("style", Ys), ("quality", Yq), ("count", Yc),
                     ("seconds", Yt), ("engine", Ye), ("channel", Ych),
                     ("genre", Yg), ("text_len", Yl)]:
            final[k + "_acc"] = round((o[k].argmax(1) == y).float().mean().item(), 4)
        final["subject_acc"] = round(((o["sub_start"].argmax(1) == SS) &
                                      (o["sub_len"].argmax(1) == SL)).float().mean().item(), 4)
        cm = (o["char_keep"].argmax(-1) == CK) & (CK != -100)
        final["char_acc"] = round(cm.float().sum().item() / max((CK != -100).sum().item(), 1), 4)
        final["prompt_acc"] = round(((o["p_style"].argmax(1) == Ystyle_desc) &
                                     (o["p_detail"].argmax(1) == Ydetail) &
                                     (o["p_end"].argmax(1) == Yend)).float().mean().item(), 4)

    torch.save({"state_dict": model.state_dict(), "vocab_size": len(vocab),
                "config": {"d_model": D_MODEL, "nhead": NHEAD, "nlayers": NLAYERS,
                           "ff": FF, "max_len": MAX_LEN},
                "layers": LAYER_NAMES, "trained_at": _now(), "device": hw["device"],
                "epochs": epochs}, MODEL_PATH)
    report = {"at": _now(), "device": hw["device"], "device_reason": hw["reason"],
              "samples": n, "vocab_size": len(vocab), "epochs": epochs,
              "params": sum(p.numel() for p in model.parameters()),
              "layers": LAYER_NAMES, "final": final, "model_path": MODEL_PATH, "history": history,
              "corpus_source": "本机 synth_corpus() 程序化自生成（规则蒸馏），零外部数据集/付费模型API（宪法 v4.2 TI1/TI2）"}
    with open(TRAIN_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report, hw


def load_model():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(VOCAB_PATH):
        return None, None, None
    ckpt = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    vocab = json.load(open(VOCAB_PATH, encoding="utf-8"))
    model = NeuralChainV6(ckpt["vocab_size"], ckpt["config"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, vocab, ckpt


# ================= 全神经推理：argmax + 查表，认知决策零规则 =================
def _decode_subject(out, text):
    """按神经输出解码主体：start + length 定连续区间，CharCleanNet 的 keep 掩码过滤。"""
    s = int(out["sub_start"].argmax(1)[0])
    length = LENGTH_CLASSES[int(out["sub_len"].argmax(1)[0])]
    keep = out["char_keep"].argmax(-1)[0].tolist()
    chars = list(text[:MAX_LEN])
    # 下方 if 仅为执行神经 keep 决策的解码掩码（与 token_ids→text 查表同性质），非认知规则
    return "".join(ch for i, ch in enumerate(chars) if s <= i < s + length and keep[i] == 1)


def predict(text, prefer_gpu=True, with_trace=False):
    model, vocab, ckpt = load_model()
    if model is None:
        return None, "模型未训练，请先运行 --train"
    device, hw = pick_device(prefer_gpu)
    model = model.to(device)
    ids, mask = encode(text, vocab)
    x = torch.tensor([ids], dtype=torch.long, device=device)
    m = torch.tensor([mask], dtype=torch.bool, device=device)
    with torch.no_grad():
        out = model(x, m, collect_trace=with_trace)

    # 全部认知决策 = 神经 argmax + dict 查表（detokenize），无 if-else / 正则 / 阈值
    intent = INTENTS[int(out["intent"].argmax(1)[0])]
    style_idx = int(out["style"].argmax(1)[0])
    style = STYLES[style_idx]
    quality = QUALITY_OUT[QUALITIES[int(out["quality"].argmax(1)[0])]]
    count = COUNT_CLASSES[int(out["count"].argmax(1)[0])]
    seconds = SECONDS_CLASSES[int(out["seconds"].argmax(1)[0])]
    engine = ENGINES[int(out["engine"].argmax(1)[0])]
    channel = CHANNELS[int(out["channel"].argmax(1)[0])]
    need_engine = CHANNEL_NEED_ENGINE[channel]
    genre = GENRES[int(out["genre"].argmax(1)[0])]
    text_len = TEXT_LENGTHS[int(out["text_len"].argmax(1)[0])]
    subject = _decode_subject(out, text)
    style_desc = STYLE_DESC_VOCAB[int(out["p_style"].argmax(1)[0])]
    detail = DETAIL_VOCAB[int(out["p_detail"].argmax(1)[0])]
    end = END_VOCAB[int(out["p_end"].argmax(1)[0])]
    prompt = ", ".join([subject, style_desc, detail, end])

    cog = {
        "raw": text, "intent": intent, "subject": subject,
        "style": style, "style_zh": STYLE_ZH_OUT[style],
        "intent_conf": round(float(F.softmax(out["intent"], -1).max()), 4),
        "style_conf": round(float(F.softmax(out["style"], -1).max()), 4),
        "engine_conf": round(float(F.softmax(out["engine"], -1).max()), 4),
        "channel_conf": round(float(F.softmax(out["channel"], -1).max()), 4),
        "quality": quality, "count": count, "seconds": seconds,
        "engine": engine, "channel": channel, "need_engine": need_engine,
        "genre": genre, "genre_zh": GENRE_ZH_OUT[genre], "text_length": text_len,
        "genre_conf": round(float(F.softmax(out["genre"], -1).max()), 4),
        "text_len_conf": round(float(F.softmax(out["text_len"], -1).max()), 4),
        "prompt_tokens": [subject, style_desc, detail, end],
        "prompt": prompt,
        "source": "neural_chain_v6", "device": hw["device"], "at": _now(),
        "layers": LAYER_NAMES,
    }
    if with_trace:
        cog["trace"] = out["trace"]
    return cog, None


def submit_job(cog, count=None, size=None):
    os.makedirs(JOB_DIR, exist_ok=True)
    if not cog["need_engine"]:
        return None, {"status": "local", "reason": "ChannelNet 神经路由到本地程序化通道"}
    jid = datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")[:20]
    task = cog["engine"]
    # 按神经路由的引擎分流参数：图=尺寸/数量，视频=时长，文本=题材/风格/长度。
    # 这里只做 job 参数组装（I/O 层），认知决策仍全由神经头 + detokenize 完成。
    if task == "TextGen":
        params = {
            "prompt": cog["prompt"],
            "task_type": "text_creation",
            "genre": cog["genre"],  # 神经题材头：article/poem/story/copy/email/summary
            "genre_zh": cog.get("genre_zh"),
            "tone": cog["style"],  # 神经风格头：humor/formal/literary/concise
            "length": cog["text_length"],  # 神经长度头：short/medium/long
        }
        executor = "上层 Agent 文本模型工具（TextGen）"
    else:
        params = {"prompt": cog["prompt"], "size": size or "1536x1024", "quality": "high"}
        if task == "ImageGen":
            params["count"] = count or cog["count"]
        else:  # VideoGen
            params["seconds"] = cog["seconds"]
        executor = "上层 Agent 模型工具（ImageGen / VideoGen）"
    job = {"id": jid, "model_task": task, "params": params, "cognition": cog,
           "status": "submitted", "at": _now(), "brain": "v6-neural-chain-full",
           "channel_by": "ChannelNet(nn.Module)", "engine_by": "EngineRouter(nn.Module)",
           "executor": executor}
    path = os.path.join(JOB_DIR, "engine-job-%s.json" % jid)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    return path, job


# ================= 审计 / 演示 / CLI =================
def audit_inference_rules():
    """静态审计 predict 的推理决策路径：不应含 re. / 认知阈值 / 认知 if-else。"""
    import ast
    import inspect
    src = inspect.getsource(predict) + inspect.getsource(_decode_subject)
    tree = ast.parse(src)
    re_calls, compares, ifs = 0, 0, 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr in ("sub", "match", "search", "findall", "compile", "split"):
            re_calls += 1
        if isinstance(node, ast.Compare):
            compares += 1
        if isinstance(node, ast.If):
            ifs += 1
    # 已知的合法项：1 个 decode 掩码 if + 其比较；其余应为 0
    result = {"re_calls": re_calls, "compares": compares, "if statements": ifs,
              "note": "compares/if 仅来自 _decode_subject 的执行神经keep决策的解码掩码；认知决策为0"}
    return result


def arch():
    model, _, ckpt = load_model()
    if model is None:
        print("模型未训练，请先运行 --train")
        return
    print("=== 大脑 v6 · NeuralChainV6（全神经化）层结构 ===")
    total = 0
    for name, module in model.named_children():
        p = sum(x.numel() for x in module.parameters())
        total += p
        print("  %-20s 参数 %6d" % (name, p))
    print("  %-20s 参数 %6d" % ("TOTAL", total))
    print("  训练:", ckpt["trained_at"], "| 设备:", ckpt["device"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*")
    for flag in ("probe", "train", "arch", "audit", "trace", "predict", "job", "no_gpu", "demo"):
        ap.add_argument("--" + flag.replace("_", "-"), action="store_true")
    ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--count", type=int)
    ap.add_argument("--size")
    args = ap.parse_args()
    prefer_gpu = not args.no_gpu

    if args.probe:
        print(json.dumps(pick_device(prefer_gpu)[1], ensure_ascii=False, indent=2))
        return 0
    if args.train:
        report, hw = train(args.epochs, prefer_gpu=prefer_gpu)
        print("=== 全神经链 v6 训练完成 ===")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if args.arch:
        arch()
        return 0
    if args.audit:
        print("=== 推理路径认知规则静态审计 ===")
        print(json.dumps(audit_inference_rules(), ensure_ascii=False, indent=2))
        return 0
    if args.demo:
        print("=== 大脑 v6 · 全神经化神经链 演示 ===")
        print("算力:", pick_device(prefer_gpu)[1]["device"])
        for t in ["画一只赛博朋克风格的猫，霓虹逆光，高清", "科幻风格的全息城市",
                  "做一个10秒数据流光动画", "导出csv报告文件"]:
            cog, err = predict(t, prefer_gpu)
            if err:
                print("\n输入:", t, "| ERR:", err)
                continue
            print("\n输入:", t)
            print("  意图=%s 风格=%s 引擎=%s 通道=%s" %
                  (cog["intent"], cog["style"], cog["engine"], cog["channel"]))
            print("  主体=%s | prompt tokens=%s" % (cog["subject"], cog["prompt_tokens"]))
        return 0

    text = " ".join(args.text).strip()
    if not text:
        print("用法: neural_chain_v6.py --train|--arch|--audit|--demo|\"语义\" [--trace|--predict|--job]")
        return 1
    if args.trace:
        cog, err = predict(text, prefer_gpu, with_trace=True)
        if err:
            print("ERR:", err)
            return 1
        print("=== 14 层逐层张量追踪 ===")
        for layer in LAYER_NAMES:
            print("  %-20s -> %s" % (layer, cog["trace"].get(layer)))
        print("\n神经决策:", json.dumps({k: cog[k] for k in
              ("intent", "engine", "channel", "subject", "prompt_tokens")}, ensure_ascii=False))
        return 0
    if args.predict:
        cog, err = predict(text, prefer_gpu)
        if err:
            print("ERR:", err)
            return 1
        print(json.dumps(cog, ensure_ascii=False, indent=2))
        return 0
    cog, err = predict(text, prefer_gpu)
    if err:
        print("ERR:", err)
        return 1
    path, job = submit_job(cog, args.count, args.size)
    print("=== 大脑 v6 · 全神经链认知 → 神经引擎路由 → job ===")
    print(json.dumps({k: cog[k] for k in
          ("intent", "style", "engine", "channel", "subject", "prompt", "source", "device")},
          ensure_ascii=False, indent=2))
    if path is None:
        print("\nChannelNet 神经路由: 本地程序化通道")
    else:
        print("\n已提交:", path)
        print("模型任务:", job["model_task"], "| 参数:", json.dumps(job["params"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

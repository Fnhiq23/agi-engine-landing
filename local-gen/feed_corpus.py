#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
feed_corpus.py —— 本机语料投喂器（把本机会话对话 + 产出物喂给大脑文本层）

宪法 v4.2 大脑训练自主附则（TI1-TI4）遵从声明：
  - TI1 语料自生成/本机自取：语料来自本机已有资产（会话 jsonl + /workspace 产出物），
    零外部数据集下载、零 huggingface/wget/curl；build_vocab() 本机构图。
  - TI2 零外部模型调用：全程 torch 本地 CPU，零第三方付费模型/闭源 API、零积分消耗。
  - TI3 无工具自举：无 GPU 用 CPU；没有现成投喂工具就用本脚本自己造。
  - TI4 自主可审计：产出 train_report.json，corpus_source 声明语料来源与规模。

诚实边界（A4，不可删改）：
  - 本投喂器把对话/产出物作为"语言语料"喂给字符级 GPT-nano（约 30 万参数、ctx=64）。
    它学到的是字符级统计/文风/常见表达的分布，不是把它们当知识库存储或检索，
    不能"逐字复述某段对话"、不保证事实正确——它不是 LLM、不是向量库、不是 RAG。
  - 若上层高质量生成需要外部模型（TextGen），那是互补通道、耗积分、须授权，不在本训练回路内。
  - 属 local-gen 训练资产，随仓库入库；训练报告含 corpus_source 供审计。

用法：
  python3 feed_corpus.py --stat                     # 只统计可投喂语料规模，不训练
  python3 feed_corpus.py --train [--epochs N]       # 投喂训练，落盘 fed 权重 + 报告
"""
import os
import re
import sys
import json
import glob
import random
import argparse
from datetime import datetime, timezone, timedelta

import torch
import torch.nn as torch_nn
import torch.nn.functional as F

torch.set_num_threads(min(5, os.cpu_count() or 4))

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "local-text-gen")
# fed 权重独立于原始模板权重，保留可回退；load_model() 优先加载 fed
FED_MODEL_PATH = os.path.join(OUT, "char_gpt_fed.pt")
FED_VOCAB_PATH = os.path.join(OUT, "text_vocab_fed.json")
FED_REPORT_PATH = os.path.join(OUT, "feed_report.json")

SESSION_JSONL = "/root/.codebuddy/projects/workspace/2f8a7d30-9c21-4f0b-1d82-48a1ff757000.jsonl"
WORKSPACE = "/workspace"

CTX = 64
D_MODEL = 64
N_LAYER = 2
N_HEAD = 4
BATCH = 64
EPOCHS = 10
LR = 3e-3
SEED = 20261217
EOS = "§"
SEP = "："
PAD = 0
MAX_SAMPLES = 12000          # 训练样本上限（CPU 友好）
SEG_MIN, SEG_MAX = 18, 46    # 每段正文字符数（给条件前缀留出 ctx 空间）

# 通用条件前缀：投喂语料学的是语言分布，前缀只作控制码占位
FEED_PREFIXES = [
    "〔散文〕〔平实〕主题：", "〔总结〕〔平实〕要点：", "〔故事〕〔文艺〕片段：",
    "〔文案〕〔简洁〕描述：", "〔书信〕〔正式〕内容：", "〔通用〕〔平实〕对话：",
]


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ================= 本机语料采集（零网络、零外部数据集）=================
_SPLIT_RE = re.compile(r"(?<=[。！？!?\n；;])")


def _clean(text):
    """清洗单个文本块：压缩空白、去图片占位；长文本保留供后续切段。"""
    if not text:
        return ""
    t = re.sub(r"\s+", " ", str(text)).strip()
    if len(t) < 8 or len(t) > 30000:
        return ""
    # 丢弃明显是图片占位/协议头的内容
    if t.startswith("<image") or t.startswith("[image:") or "base64," in t:
        return ""
    return t


# 自然语言质量过滤：对话语料里混有工具调用/代码/markdown/数字 ID，
# 小模型会把这些噪声当文风学，必须过滤，只保留中文自然语言片段。
_NOISE_RE = re.compile(
    r"(```|def\s+\w+\(|import\s+\w|class\s+\w+\(|<[a-zA-Z/][^>]*>|"
    r"\{\"|\}\]|q-sign|base64|https?://|\b[0-9a-f]{16,}\b|\$ |\bexit\s+code\b|"
    r"^\s*[-*|#>`]+\s|====|----)", re.I)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _quality_ok(seg):
    """仅保留中文自然语言片段：中文占比≥0.45、无代码/工具协议噪声。"""
    if len(seg) < SEG_MIN or len(seg) > SEG_MAX:
        return False
    if _NOISE_RE.search(seg):
        return False
    cjk = len(_CJK_RE.findall(seg))
    return cjk >= 8 and cjk / len(seg) >= 0.45


def _segment(text):
    """按标点切成 [SEG_MIN, SEG_MAX] 片段，并做自然语言质量过滤。"""
    parts = [p.strip() for p in _SPLIT_RE.split(text) if p and p.strip()]
    segs, buf = [], ""
    for p in parts:
        if len(buf) + len(p) <= SEG_MAX:
            buf += p
        else:
            if _quality_ok(buf):
                segs.append(buf)
            buf = p[:SEG_MAX] if len(p) > SEG_MAX else p
    if _quality_ok(buf):
        segs.append(buf)
    return segs


def harvest_dialogue():
    """从本机会话 jsonl 抽取 message 的 user/assistant 文本块。"""
    texts = []
    if not os.path.exists(SESSION_JSONL):
        return texts
    with open(SESSION_JSONL, encoding="utf-8", errors="ignore") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") != "message":
                continue
            content = o.get("content")
            if not isinstance(content, list):
                continue
            for blk in content:
                if not isinstance(blk, dict):
                    continue
                if blk.get("type") not in ("input_text", "output_text", "text"):
                    continue
                t = _clean(blk.get("text", ""))
                if t:
                    texts.append(t)
    return texts


def harvest_artifacts():
    """从 /workspace 产出物抽取纯文本（html/md/txt；pdf 用本机 pdftotext）。"""
    texts = []
    for ext in ("md", "txt", "html", "htm"):
        for p in glob.glob(os.path.join(WORKSPACE, "*." + ext)):
            try:
                raw = open(p, encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            if ext in ("html", "htm"):
                try:
                    from bs4 import BeautifulSoup
                    raw = BeautifulSoup(raw, "html.parser").get_text(" ")
                except Exception:
                    raw = re.sub(r"<[^>]+>", " ", raw)
            t = _clean(raw)
            if t:
                texts.append(t)
    # PDF：本机 poppler 工具，非第三方 API
    try:
        import subprocess
        for p in glob.glob(os.path.join(WORKSPACE, "*.pdf")):
            try:
                r = subprocess.run(["pdftotext", p, "-"], capture_output=True,
                                   text=True, timeout=30)
                if r.returncode == 0:
                    t = _clean(r.stdout)
                    if t:
                        texts.append(t[:6000])
            except Exception:
                continue
    except ImportError:
        pass
    return texts


def build_vocab(pairs):
    """本机构建字符词表（TI1 自生成；与 local_text_gen 同构）。"""
    chars = set()
    for p, b in pairs:
        chars.update(p)
        chars.update(b)
    chars.add(EOS)
    vocab = {"<pad>": PAD, "<unk>": 1}
    for c in sorted(chars):
        if c not in vocab:
            vocab[c] = len(vocab)
    return vocab


def make_feed_pairs(dialogue_texts, artifact_texts, limit=MAX_SAMPLES):
    """把本机语料切成 (prefix, body) 训练对，均衡对话与产出物。"""
    rng = random.Random(SEED)
    d_segs, a_segs = [], []
    for t in dialogue_texts:
        d_segs.extend(_segment(t))
    for t in artifact_texts:
        a_segs.extend(_segment(t))
    rng.shuffle(d_segs); rng.shuffle(a_segs)
    # 均衡配额：对话优先，产出物补足，上限 limit
    n_d = min(len(d_segs), int(limit * 0.7))
    n_a = min(len(a_segs), limit - n_d)
    # 若对话不足，产出物可多吃
    if n_d + n_a < limit and len(a_segs) > n_a:
        n_a = min(len(a_segs), limit - n_d)
    chosen = [(s, "dialogue") for s in d_segs[:n_d]] + \
             [(s, "artifact") for s in a_segs[:n_a]]
    rng.shuffle(chosen)
    pairs = []
    for body, src in chosen:
        prefix = rng.choice(FEED_PREFIXES)
        pairs.append((prefix, body[:SEG_MAX]))
    return pairs, {"dialogue_segments": len(d_segs), "artifact_segments": len(a_segs),
                   "used_dialogue": n_d, "used_artifact": n_a}


# ================= 模型（与 local_text_gen 同构，字符级 GPT-nano）=================
class GPTBlock(torch_nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.heads = heads
        self.ln1 = torch_nn.LayerNorm(d)
        self.qkv = torch_nn.Linear(d, 3 * d)
        self.proj = torch_nn.Linear(d, d)
        self.ln2 = torch_nn.LayerNorm(d)
        self.ff = torch_nn.Sequential(torch_nn.Linear(d, 4 * d), torch_nn.GELU(),
                                      torch_nn.Linear(4 * d, d))

    def forward(self, x):
        B, T, D = x.shape
        h = self.ln1(x)
        q, k, v = self.qkv(h).chunk(3, dim=-1)
        hd = D // self.heads
        q = q.view(B, T, self.heads, hd).transpose(1, 2)
        k = k.view(B, T, self.heads, hd).transpose(1, 2)
        v = v.view(B, T, self.heads, hd).transpose(1, 2)
        a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        a = a.transpose(1, 2).contiguous().view(B, T, D)
        x = x + self.proj(a)
        return x + self.ff(self.ln2(x))


class CharGPT(torch_nn.Module):
    def __init__(self, vocab_size, d=D_MODEL, layers=N_LAYER, heads=N_HEAD, ctx=CTX):
        super().__init__()
        self.ctx = ctx
        self.tok = torch_nn.Embedding(vocab_size, d)
        self.pos = torch_nn.Embedding(ctx, d)
        self.blocks = torch_nn.ModuleList([GPTBlock(d, heads) for _ in range(layers)])
        self.ln = torch_nn.LayerNorm(d)
        self.head = torch_nn.Linear(d, vocab_size, bias=False)
        self.head.weight = self.tok.weight

    def forward(self, idx):
        B, T = idx.shape
        pos = torch.arange(T, device=idx.device)
        x = self.tok(idx) + self.pos(pos)
        for blk in self.blocks:
            x = blk(x)
        return self.head(self.ln(x))


# ================= 训练（CPU，投喂本机语料）=================
def train(epochs=EPOCHS, lr=LR):
    os.makedirs(OUT, exist_ok=True)
    dialogue_texts = harvest_dialogue()
    artifact_texts = harvest_artifacts()
    pairs, stat = make_feed_pairs(dialogue_texts, artifact_texts)
    if len(pairs) < 100:
        print("[中止] 本机语料不足（%d 对），未训练。" % len(pairs), file=sys.stderr)
        return None
    vocab = build_vocab(pairs)
    eos_id = vocab[EOS]

    X = torch.full((len(pairs), CTX), PAD, dtype=torch.long)
    Y = torch.full((len(pairs), CTX), -100, dtype=torch.long)
    for r, (prefix, body) in enumerate(pairs):
        pids = [vocab.get(c, 1) for c in prefix]
        ids = pids + [vocab.get(c, 1) for c in body] + [eos_id]
        ids = ids[:CTX]
        plen = min(len(pids), len(ids))
        X[r, :len(ids)] = torch.tensor(ids)
        if plen - 1 < len(ids) - 1:
            Y[r, plen - 1:len(ids) - 1] = torch.tensor(ids[plen:len(ids)])

    torch.manual_seed(SEED)
    model = CharGPT(len(vocab))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n = len(pairs)
    history = []
    model.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot, cnt = 0.0, 0
        for i in range(0, n, BATCH):
            idx = perm[i:i + BATCH]
            x, y = X[idx], Y[idx]
            logits = model(x)
            loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1), ignore_index=-100)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(idx); cnt += len(idx)
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            history.append({"epoch": ep + 1, "loss": round(tot / cnt, 4)})

    model.eval()
    torch.save({"state_dict": model.state_dict(), "vocab_size": len(vocab),
                "config": {"d": D_MODEL, "layers": N_LAYER, "heads": N_HEAD, "ctx": CTX},
                "eos": EOS, "sep": SEP}, FED_MODEL_PATH)
    json.dump(vocab, open(FED_VOCAB_PATH, "w", encoding="utf-8"), ensure_ascii=False)

    with torch.no_grad():
        tot, cnt = 0.0, 0
        for i in range(0, n, BATCH):
            x, y = X[i:i + BATCH], Y[i:i + BATCH]
            logits = model(x)
            loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1), ignore_index=-100)
            tot += loss.item() * len(x); cnt += len(x)

    report = {
        "at": _now(), "device": "cpu", "samples": n, "epochs": epochs,
        "params": sum(p.numel() for p in model.parameters()),
        "vocab_size": len(vocab), "ctx": CTX,
        "final_loss": round(tot / cnt, 4), "history": history,
        "corpus_source": ("本机会话记录（%d 条 message 文本块，jsonl）+ /workspace 产出物"
                          "（md/html/txt/pdf，本机 pdftotext），零外部数据集下载、"
                          "零第三方付费模型/闭源 API、零积分消耗（宪法 v4.2 TI1/TI2）"
                          % len(dialogue_texts)),
        "harvest": stat,
        "note": ("字符级 GPT-nano 学的是字符统计/文风分布，非知识库存储或检索，"
                 "不能逐字复述对话、不保证事实正确；非 LLM/向量库/RAG。"),
        "fed_weight": os.path.relpath(FED_MODEL_PATH, HERE),
    }
    json.dump(report, open(FED_REPORT_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return report


def stat():
    d = harvest_dialogue()
    a = harvest_artifacts()
    pairs, s = make_feed_pairs(d, a)
    print(json.dumps({
        "dialogue_text_blocks": len(d),
        "artifact_files_texts": len(a),
        "segment_stat": s,
        "planned_samples": len(pairs),
        "note": "本机语料，零外部下载/API/积分",
    }, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser(description="本机语料投喂器（对话+产出物 → 大脑文本层）")
    ap.add_argument("--stat", action="store_true", help="只统计语料规模，不训练")
    ap.add_argument("--train", action="store_true", help="投喂训练并落盘 fed 权重")
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    args = ap.parse_args()
    if args.stat:
        stat(); return
    if args.train:
        r = train(epochs=args.epochs)
        if r:
            print("投喂训练完成：samples=%d params=%d final_loss=%s" %
                  (r["samples"], r["params"], r["final_loss"]))
            print("语料来源：%s" % r["corpus_source"])
        return
    stat()


if __name__ == "__main__":
    main()

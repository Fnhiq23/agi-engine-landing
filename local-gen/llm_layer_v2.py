#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
llm_layer_v2.py —— 大脑规模化 LLM 层（本机可行范围内的最大自回归语言模型）

这是 llm_layer.py（v1，284 万参数 / ctx=32）的规模化升级：在**本机物理约束内**
把模型规模推到 CPU 可训练的上限（默认目标千万级参数 / ctc=40 / 词表 3600），
仍是 token 级因果 Transformer + next-token 训练 + 续写生成，但比 v1 显著更大。

宪法 v4.4 大脑训练自主附则（TI1-TI4）遵从声明：
  - TI1 语料自生成/本机自取：语料来自本机会话 jsonl + /workspace 产出物，复用 feed_corpus
    同源采集；Byte-BPE 词表由本机语料自学（自己造分词器），零外部词表/数据集下载。
  - TI2 零外部模型调用：torch 本地 CPU 训练，零付费模型/闭源 API、零积分、无预训练权重导入；
    本脚本无任何网络请求代码。
  - TI3 无工具自举：无 GPU 用 CPU；没有现成大模型就用本机算力自己造更大模型。
  - TI4 自主可审计：产出 llm_v2_report.json，corpus_source 声明语料来源/规模/参数/配置/设备。

诚实边界（A4，不可删改）：
  - 这是【本机规模化自回归 LM】（默认约千万级参数），在投喂语料上做 next-token 训练；
    它**不是**通用大模型（非十亿/百亿参数 LLM）、**不是** GPT-4/ChatGPT、**不是** AGI/意识。
    本机无 GPU（cuda=False）、5 核 CPU、8.2GB 内存，规模受物理条件硬约束，如实标注。
  - 能续写、能模仿语料文风与常见表达，但不具备可靠的事实问答/推理/指令遵循能力——
    事实问答走 memory_rag 的检索溯源层，生成创作走上层 TextGen（耗积分/须授权）。
  - 规模化提升的是语言建模容量，不产生"理解/意识/事实正确"的跃迁；规模不产生新能力公理。
  - 属 local-gen 资产随仓库入库；llm_v2_report.json 含 corpus_source 供审计。

用法：
  python3 llm_layer_v2.py --train --epochs 6              # 规模化训练（默认配置）
  python3 llm_layer_v2.py --train --preset small --epochs 2  # 小规模快速自测
  python3 llm_layer_v2.py --gen "核心资产不外泄"            # 续写生成（优先 v2，回退 v1）
  python3 llm_layer_v2.py --stat                           # 查看状态
"""
import os
import re
import sys
import json
import argparse
import shutil
from datetime import datetime, timezone, timedelta
from collections import Counter

import torch
import torch.nn as torch_nn
import torch.nn.functional as F

torch.set_num_threads(min(5, os.cpu_count() or 4))

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "llm-layer-v2")
TOKENIZER_PATH = os.path.join(OUT, "bpe_tokenizer_v2.json")
MODEL_PATH = os.path.join(OUT, "llm_v2.pt")
REPORT_PATH = os.path.join(OUT, "llm_v2_report.json")  # TI4: *_REPORT_PATH

# ---- 规模化超参（CPU 友好；可用 --preset 覆盖） ----
PRESETS = {
    "small":  {"vocab": 2200, "ctx": 32, "d": 192, "layers": 4, "heads": 4, "batch": 48, "docs": 2500, "pairs": 6000},
    "medium": {"vocab": 3000, "ctx": 40, "d": 256, "layers": 6, "heads": 8, "batch": 40, "docs": 4000, "pairs": 9000},
    "large":  {"vocab": 3600, "ctx": 40, "d": 320, "layers": 8, "heads": 8, "batch": 48, "docs": 6000, "pairs": 10000},
}
PRESET = "large"
CFG = PRESETS[PRESET]
VOCAB_SIZE = CFG["vocab"]
CTX = CFG["ctx"]
D_MODEL = CFG["d"]
N_LAYER = CFG["layers"]
N_HEAD = CFG["heads"]
BATCH = CFG["batch"]
MAX_DOCS = CFG["docs"]
MAX_PAIRS = CFG["pairs"]
EPOCHS = 6
LR = 3e-3
SEED = 20261217
BOS, EOS, PAD = 1, 2, 0


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _set_preset(name):
    global PRESET, CFG, VOCAB_SIZE, CTX, D_MODEL, N_LAYER, N_HEAD, BATCH, MAX_DOCS, MAX_PAIRS
    if name not in PRESETS:
        raise ValueError("未知 preset: %s" % name)
    PRESET = name
    CFG = PRESETS[name]
    VOCAB_SIZE, CTX, D_MODEL, N_LAYER = CFG["vocab"], CFG["ctx"], CFG["d"], CFG["layers"]
    N_HEAD, BATCH, MAX_DOCS, MAX_PAIRS = CFG["heads"], CFG["batch"], CFG["docs"], CFG["pairs"]


# ==================== Byte-BPE 分词器（自己造，v2 独立路径）====================
class ByteBPE:
    """字节/字符基 + 语料自学 BPE 合并：中文单字入基表，杜绝越界与丢字。"""

    def __init__(self):
        self.merges = []
        self.vocab = {}
        self.id_to_token = {}
        self._merge_rank = {}
        self.base_chars = []

    def _base_vocab(self, texts):
        self.vocab, self.id_to_token = {}, {}
        nid = 3  # 0=PAD 1=BOS 2=EOS
        chars = set()
        for t in texts:
            chars.update(t)
        self.base_chars = sorted(chars)
        for ch in self.base_chars:
            self.vocab[ch] = nid
            self.id_to_token[nid] = ch
            nid += 1
        return nid

    @staticmethod
    def _words(text):
        units = re.findall(r"[\u4e00-\u9fff]|[a-zA-Z]+|[0-9]+|[^\s]", text)
        return [units[i:i + 12] for i in range(0, len(units), 12)]

    def train(self, texts, vocab_size=None):
        vocab_size = vocab_size or VOCAB_SIZE
        nid = self._base_vocab(texts)
        word_counts = Counter()
        for t in texts:
            for w in self._words(t):
                word_counts[" ".join(w)] += 1
        pairs = Counter()
        for w_str, cnt in word_counts.items():
            syms = w_str.split(" ")
            for i in range(len(syms) - 1):
                pairs[(syms[i], syms[i + 1])] += cnt
        while nid < vocab_size and pairs:
            pair, freq = pairs.most_common(1)[0]
            if freq < 2:
                break
            a, b = pair
            new_tok = a + b
            if new_tok in self.vocab:
                pairs.pop(pair, None)
                continue
            self.vocab[new_tok] = nid
            self.id_to_token[nid] = new_tok
            self._merge_rank[pair] = nid
            self.merges.append(pair)
            nid += 1
            for w_str, cnt in list(word_counts.items()):
                syms = w_str.split(" ")
                if a not in syms or b not in syms:
                    continue
                merged, i = [], 0
                while i < len(syms):
                    if i + 1 < len(syms) and syms[i] == a and syms[i + 1] == b:
                        merged.append(new_tok); i += 2
                    else:
                        merged.append(syms[i]); i += 1
                new_str = " ".join(merged)
                if new_str != w_str:
                    del word_counts[w_str]
                    word_counts[new_str] = cnt
            pairs = Counter()
            for w_str, cnt in word_counts.items():
                syms = w_str.split(" ")
                for i in range(len(syms) - 1):
                    pairs[(syms[i], syms[i + 1])] += cnt
        return self

    def encode(self, text):
        ids = [BOS]
        for w in self._words(text):
            syms = list(w)
            while len(syms) >= 2:
                best, rank = None, 10**9
                for i in range(len(syms) - 1):
                    r = self._merge_rank.get((syms[i], syms[i + 1]), 10**9)
                    if r < rank:
                        rank, best = r, i
                if best is None:
                    break
                syms[best:best + 2] = [syms[best] + syms[best + 1]]
            for s in syms:
                if s in self.vocab:
                    ids.append(self.vocab[s])
                else:
                    for ch in s:
                        if ch in self.vocab:
                            ids.append(self.vocab[ch])
        ids.append(EOS)
        return ids[:CTX + 2]

    def decode(self, ids):
        out = []
        for i in ids:
            if i in (BOS, EOS, PAD):
                continue
            out.append(self.id_to_token.get(i, ""))
        return "".join(out)

    def save(self):
        json.dump({"vocab": self.vocab, "id_to_token": {str(k): v for k, v in self.id_to_token.items()},
                   "merges": [list(m) for m in self.merges], "preset": PRESET, "ctx": CTX},
                  open(TOKENIZER_PATH, "w", encoding="utf-8"), ensure_ascii=False)

    @classmethod
    def load(cls):
        if not os.path.exists(TOKENIZER_PATH):
            return None
        d = json.load(open(TOKENIZER_PATH, encoding="utf-8"))
        t = cls()
        t.vocab = d["vocab"]
        t.id_to_token = {int(k): v for k, v in d["id_to_token"].items()}
        t.merges = [tuple(m) for m in d["merges"]]
        t._merge_rank = {m: i + 3 + 256 for i, m in enumerate(t.merges)}
        return t


# ==================== 因果 Transformer LM（规模化）====================
class GPTBlock(torch_nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.ln1 = torch_nn.LayerNorm(d)
        self.attn = torch_nn.MultiheadAttention(d, h, batch_first=True)
        self.ln2 = torch_nn.LayerNorm(d)
        self.ff = torch_nn.Sequential(torch_nn.Linear(d, 4 * d), torch_nn.GELU(),
                                      torch_nn.Linear(4 * d, d))

    def forward(self, x, mask):
        a, _ = self.attn(self.ln1(x), self.ln1(x), self.ln1(x), attn_mask=mask, need_weights=False)
        x = x + a
        x = x + self.ff(self.ln2(x))
        return x


class CausalLM(torch_nn.Module):
    def __init__(self, vocab_size, d, layers, heads, ctx):
        super().__init__()
        self.ctx = ctx
        self.emb = torch_nn.Embedding(vocab_size, d)
        self.pos = torch_nn.Embedding(ctx, d)
        self.blocks = torch_nn.ModuleList([GPTBlock(d, heads) for _ in range(layers)])
        self.ln = torch_nn.LayerNorm(d)
        self.head = torch_nn.Linear(d, vocab_size, bias=False)

    def forward(self, idx):
        B, T = idx.shape
        pos = torch.arange(T, device=idx.device).unsqueeze(0)
        x = self.emb(idx) + self.pos(pos)
        mask = torch.triu(torch.ones(T, T, device=idx.device, dtype=torch.bool), diagonal=1)
        for blk in self.blocks:
            x = blk(x, mask)
        return self.head(self.ln(x))


# ==================== 语料 / 训练 / 生成 ====================
def _corpus():
    """TI1：本机语料自取，复用 feed_corpus 同源采集（本机会话+产出物）。"""
    sys.path.insert(0, HERE)
    import feed_corpus as fc
    texts = fc.harvest_dialogue() + fc.harvest_artifacts()
    out = []
    for t in texts[:MAX_DOCS]:
        for seg in fc._segment(t):
            out.append(seg)
        if len(out) >= MAX_DOCS:
            break
    return out[:MAX_DOCS]


def train(epochs=EPOCHS, preset=None):
    if preset:
        _set_preset(preset)
    torch.manual_seed(SEED)
    os.makedirs(OUT, exist_ok=True)
    print("[LLM-v2] preset=%s vocab=%d ctx=%d d=%d layers=%d heads=%d"
          % (PRESET, VOCAB_SIZE, CTX, D_MODEL, N_LAYER, N_HEAD))
    texts = _corpus()
    if len(texts) < 50:
        raise RuntimeError("语料不足，无法训练 LM")
    sys.path.insert(0, HERE)
    import feed_corpus as fc
    raw_all = fc.harvest_dialogue() + fc.harvest_artifacts()
    print("[LLM-v2] 语料片段 %d，学 Byte-BPE 词表..." % len(texts))
    tok = ByteBPE().train(texts)
    # 补入未被 segment 覆盖的 CJK 字符（不丢字）
    known = set(tok.vocab)
    extra = sorted({ch for raw in raw_all[:MAX_DOCS * 3] for ch in raw
                    if ch not in known and "\u4e00" <= ch <= "\u9fff"})
    nid = max(tok.vocab.values()) + 1
    for ch in extra:
        tok.vocab[ch] = nid; tok.id_to_token[nid] = ch; nid += 1
    tok.base_chars = sorted(set(tok.base_chars) | set(extra))
    tok.save()
    real_vocab = len(tok.vocab) + 3
    print("[LLM-v2] 词表大小 %d（基字符 + BPE 合并）" % len(tok.vocab))
    # 短片段（BPE 后常 20-30 token）直接滑窗会因 ctx 过长导致零/极少样本（假训练）。
    # 故把相邻片段用 EOS 拼成长序列，再在长序列上滑窗，保证样本充足且上下文真实。
    seqs = []
    buf = []
    for t in texts:
        ids = tok.encode(t)           # 含 BOS...EOS
        buf.extend(ids)
        if len(buf) >= CTX * 6:
            seqs.append(buf)
            buf = []
    if len(buf) >= CTX * 2:
        seqs.append(buf)
    pairs = []
    for ids in seqs:
        for i in range(len(ids) - CTX):
            pairs.append((ids[i:i + CTX], ids[i + CTX]))
            if len(pairs) >= MAX_PAIRS:
                break
        if len(pairs) >= MAX_PAIRS:
            break
    pairs = pairs[:MAX_PAIRS]
    print("[LLM-v2] 拼接长序列 %d 条，训练样本 %d" % (len(seqs), len(pairs)))
    # TI3 诚实：样本不足即判失败，杜绝"参数标称大、实际没训练"的假训练
    if len(pairs) < 200:
        raise RuntimeError("有效训练样本仅 %d（<200），拒绝交付假训练；请降 ctx 或增大语料" % len(pairs))
    model = CausalLM(real_vocab, D_MODEL, N_LAYER, N_HEAD, CTX)
    params = sum(p.numel() for p in model.parameters())
    print("[LLM-v2] 模型参数 %d（约 %.1f 百万）" % (params, params / 1e6))
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    model.train()
    history = []
    n = len(pairs)
    for ep in range(epochs):
        idx = torch.randperm(n)
        total, steps = 0.0, 0
        for s in range(0, n, BATCH):
            bidx = idx[s:s + BATCH]
            if len(bidx) < 2:
                continue
            x = torch.tensor([pairs[j][0] for j in bidx], dtype=torch.long)
            y = torch.tensor([pairs[j][1] for j in bidx], dtype=torch.long)
            logits = model(x)
            loss = F.cross_entropy(logits[:, -1, :], y)
            opt.zero_grad(); loss.backward()
            torch_nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total += loss.item(); steps += 1
        avg = total / max(steps, 1)
        ppl = min(float(torch.exp(torch.tensor(avg))), 9999.0)
        history.append({"epoch": ep + 1, "loss": round(avg, 4), "ppl": round(ppl, 2)})
        print("[LLM-v2] epoch %d/%d loss=%.4f ppl=%.1f" % (ep + 1, epochs, avg, ppl))
    model.eval()
    ck = {"state_dict": model.state_dict(),
          "config": {"vocab_size": real_vocab, "d": D_MODEL, "layers": N_LAYER,
                     "heads": N_HEAD, "ctx": CTX}, "preset": PRESET}
    torch.save(ck, MODEL_PATH)
    mem = {}
    try:
        for line in open("/proc/meminfo", encoding="utf-8"):
            if ":" in line:
                k, v = line.split(":", 1)
                mem[k.strip()] = v.strip()
    except Exception:
        pass
    report = {
        "llm_version": "v2.0", "preset": PRESET, "built_at": _now(),
        "corpus_source": ("本机会话记录（jsonl）+ /workspace 产出物，复用 feed_corpus 同源采集；"
                          "Byte-BPE 词表由本机语料自学；零外部数据集/零付费API/零积分/零网络请求"),
        "corpus_segments": len(texts), "train_pairs": len(pairs),
        "vocab_size": len(tok.vocab), "params": params,
        "config": {"d_model": D_MODEL, "layers": N_LAYER, "heads": N_HEAD, "ctx": CTX,
                   "vocab_size": real_vocab, "batch": BATCH},
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "hardware": {"cpu_count": os.cpu_count(), "threads": torch.get_num_threads(),
                     "meminfo": {k: mem.get(k) for k in ("MemTotal", "MemAvailable")},
                     "torch": torch.__version__},
        "history": history, "final_loss": history[-1]["loss"], "final_ppl": history[-1]["ppl"],
        "honesty": ("本机规模化自回归LM(约千万级参数/ctx40/Byte-BPE)，非通用大模型/非GPT-4/非AGI；"
                    "本机无GPU/5核CPU/8.2GB物理约束如实标注；学词元统计分布不保证事实正确；"
                    "事实问答走memory_rag检索溯源，生成创作走上层TextGen(耗积分须授权)；"
                    "规模提升语言建模容量但不产生理解/意识/事实正确跃迁；全程CPU零第三方工具零积分零网络"),
    }
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[LLM-v2] 落盘完成：params=%d final_ppl=%.1f report=%s" % (params, history[-1]["ppl"], REPORT_PATH))
    return report


def load_model(prefer_v2=True):
    """优先加载 v2；无 v2 或加载失败则回退 v1（llm_layer）。"""
    if prefer_v2 and os.path.exists(TOKENIZER_PATH) and os.path.exists(MODEL_PATH):
        try:
            tok = ByteBPE.load()
            ck = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
            cfg = ck["config"]
            model = CausalLM(cfg["vocab_size"], cfg["d"], cfg["layers"], cfg["heads"], cfg["ctx"])
            model.load_state_dict(ck["state_dict"])
            model.eval()
            return model, tok, "v2"
        except Exception as e:
            print("[LLM-v2] v2 加载失败，回退 v1：%s" % e, file=sys.stderr)
    # 回退 v1
    sys.path.insert(0, HERE)
    import llm_layer as ll
    m, t = ll.load_model()
    if m is not None:
        return m, t, "v1"
    return None, None, None


def generate(prompt, max_new=60, temperature=0.85, top_k=30):
    model, tok, ver = load_model()
    if not model:
        return "", "LLM层未训练", None
    global CTX
    ctx = model.ctx if hasattr(model, "ctx") else CTX
    ids = tok.encode(prompt)
    if not ids:
        ids = [BOS]
    out = list(ids)
    with torch.no_grad():
        for _ in range(max_new):
            window = out[-ctx:]
            logits = model(torch.tensor([window], dtype=torch.long))[0, -1, :]
            logits = logits / temperature
            top = torch.topk(logits, min(top_k, logits.size(-1)))
            probs = torch.softmax(top.values, dim=-1)
            nxt = top.indices[torch.multinomial(probs, 1)].item()
            out.append(nxt)
            if nxt == EOS:
                break
    return tok.decode(out), None, ver


def stat():
    if not os.path.exists(REPORT_PATH):
        return {"built": False}
    r = json.load(open(REPORT_PATH, encoding="utf-8"))
    r["built"] = True
    return r


def main():
    ap = argparse.ArgumentParser(description="大脑规模化 LLM 层（本机 CPU 自举）")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--preset", choices=list(PRESETS), default=None)
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    ap.add_argument("--gen", metavar="P")
    ap.add_argument("--max-new", type=int, default=60)
    ap.add_argument("--stat", action="store_true")
    a = ap.parse_args()
    if a.train:
        print(json.dumps(train(a.epochs, a.preset), ensure_ascii=False, indent=2)); return 0
    if a.gen:
        out, err, ver = generate(a.gen, a.max_new)
        print("=== 大脑 LLM · %s 续写 ===" % (ver or "未训练"))
        print("输入:", a.gen)
        print("输出:", out if not err else "ERR " + err)
        return 0
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return 0
    ap.print_help(); return 0


if __name__ == "__main__":
    sys.exit(main())

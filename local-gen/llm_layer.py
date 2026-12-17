#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
llm_layer.py —— 大脑 LLM 层：本机自举的 token 级自回归语言模型（Language Model Layer）

这是大脑此前"没有"的能力：真正的自回归语言模型（next-token 预测 + 续写生成），
区别于已有的字符级 GPT-nano（local_text_gen）：本层用 Byte-BPE 词元、更大的上下文、
标准的因果 Transformer LM，具备更真实的语言建模与续写能力。

宪法 v4.2 大脑训练自主附则（TI1-TI4）遵从声明：
  - TI1 语料自生成/本机自取：语料来自本机会话 jsonl + /workspace 产出物，复用 feed_corpus 采集，
    Byte-BPE 词表由本机语料自学（自己造分词器），零外部词表/数据集下载。
  - TI2 零外部模型调用：torch 本地 CPU 训练，零付费模型/闭源 API、零积分、无预训练权重导入。
  - TI3 无工具自举：无 GPU 用 CPU；没有现成 LLM 就自己造模型结构/分词器/训练循环。
  - TI4 自主可审计：产出 llm_report.json，corpus_source 声明语料来源/规模/参数/配置。

诚实边界（A4，不可删改）：
  - 这是【本机小规模自回归 LM】（约百万级参数、ctx=128、Byte-BPE 词表数千），在投喂语料上
    做 next-token 训练；它不是通用大模型（非十亿/百亿参数 LLM）、不是 ChatGPT/GPT-4、
    不是 AGI/意识。它的"知识"来自投喂语料的字符/词元统计分布，不保证事实正确。
  - 能续写、能模仿语料文风与常见表达，但不具备可靠的事实问答、推理、指令遵循能力——
    事实问答走 memory_rag 的检索溯源层，生成创作走上层 TextGen（耗积分/须授权）。
  - 本机无 GPU（cuda=False）、5 核 CPU、8.2GB 内存，全程 CPU 训练，规模受物理条件约束，如实标注。
  - 属 local-gen 资产随仓库入库；llm_report.json 含 corpus_source 供审计。

用法：
  python3 llm_layer.py --build-vocab            # 从本机语料学 Byte-BPE 词表
  python3 llm_layer.py --train --epochs 8        # 训练 LM（自动先建词表）
  python3 llm_layer.py --gen "核心资产不外泄"     # 续写生成
  python3 llm_layer.py --stat                    # 查看状态
"""
import os
import re
import sys
import json
import argparse
from datetime import datetime, timezone, timedelta
from collections import Counter

import torch
import torch.nn as torch_nn
import torch.nn.functional as F

torch.set_num_threads(min(5, os.cpu_count() or 4))

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "llm-layer")
TOKENIZER_PATH = os.path.join(OUT, "bpe_tokenizer.json")
MODEL_PATH = os.path.join(OUT, "llm_layer.pt")
REPORT_PATH = os.path.join(OUT, "llm_report.json")

# 模型超参（CPU 友好，本机可分钟级训练）
VOCAB_SIZE = 2200           # Byte-BPE 词表（本机语料自学；CPU 分钟级）
CTX = 32                    # 上下文长度（匹配实际片段长度，保证滑窗有样本）
D_MODEL = 192
N_LAYER = 4
N_HEAD = 4
BATCH = 48
EPOCHS = 8
LR = 3e-3
SEED = 20261217
MAX_DOCS = 2500             # 训练文档上限（CPU 友好；BPE O(n) 合并需控规模）
BOS, EOS, PAD = 1, 2, 0     # 0 保留 PAD；byte 基从 3 起


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ==================== Byte-BPE 分词器（自己造）====================
class ByteBPE:
    """字节/字符基 + 语料自学 BPE 合并：中文单字入基表，杜绝越界与丢字。"""

    def __init__(self):
        self.merges = []          # [(a_token, b_token)]
        self.vocab = {}           # token_str -> id
        self.id_to_token = {}
        self._merge_rank = {}
        self.base_chars = []      # 基词表字符（含语料全部单字）

    def _base_vocab(self, texts):
        self.vocab, self.id_to_token = {}, {}
        nid = 3                   # 0=PAD 1=BOS 2=EOS
        # 语料字符全集（中文/符号/字母数字），保证每个单字都有合法 id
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
        # 按空白/标点切成短"词"单元；中文按单字，避免整段超长符号串拖慢合并。
        # 限制单元长度，控制 BPE 合并的 O(n) 规模（CPU 分钟级）。
        units = re.findall(r"[\u4e00-\u9fff]|[a-zA-Z]+|[0-9]+|[^\s]", text)
        return [units[i:i + 12] for i in range(0, len(units), 12)]

    def train(self, texts, vocab_size=VOCAB_SIZE):
        nid = self._base_vocab(texts)
        # 统计相邻对频率
        word_counts = Counter()
        for t in texts:
            for w in self._words(t):
                word_counts[" ".join(w)] += 1
        # 初始符号频率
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
            # 更新受影响词的符号序列与 pair 统计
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
            # 反复应用最优（最早学得）合并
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
                # 合并符号找不到时逐字回退到基词表（保证不越界、不丢字）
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
                   "merges": [list(m) for m in self.merges]},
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


# ==================== 因果 Transformer LM ====================
class GPTBlock(torch_nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.ln1 = torch_nn.LayerNorm(d)
        self.attn = torch_nn.MultiheadAttention(d, h, batch_first=True)
        self.ln2 = torch_nn.LayerNorm(d)
        self.ff = torch_nn.Sequential(torch_nn.Linear(d, 4 * d), torch_nn.GELU(),
                                      torch_nn.Linear(4 * d, d))

    def forward(self, x, mask):
        a, _ = self.attn(self.ln1(x), self.ln1(x), self.ln1(x), attn_mask=mask,
                         need_weights=False)
        x = x + a
        x = x + self.ff(self.ln2(x))
        return x


class CausalLM(torch_nn.Module):
    def __init__(self, vocab_size, d=D_MODEL, layers=N_LAYER, heads=N_HEAD, ctx=CTX):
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


def train(epochs=EPOCHS):
    torch.manual_seed(SEED)
    os.makedirs(OUT, exist_ok=True)
    texts = _corpus()
    if len(texts) < 50:
        raise RuntimeError("语料不足，无法训练 LM")
    # 词表字符集用 harvest 原文全集（含被质量过滤裁掉的字），避免"宪"等字丢失
    sys.path.insert(0, HERE)
    import feed_corpus as fc
    raw_all = fc.harvest_dialogue() + fc.harvest_artifacts()
    print("[LLM层] 语料片段 %d，学 Byte-BPE 词表..." % len(texts))
    tok = ByteBPE().train(texts)
    # 补入未被 segment 覆盖的原文字符到基表（不丢字）
    known = set(tok.vocab)
    # 只补 CJK 汉字（不补代码/符号，避免 embedding 膨胀）；保证中文逐字可复现
    extra = sorted({ch for raw in raw_all[:MAX_DOCS * 3] for ch in raw
                    if ch not in known and "\u4e00" <= ch <= "\u9fff"})
    nid = max(tok.vocab.values()) + 1
    for ch in extra:
        tok.vocab[ch] = nid; tok.id_to_token[nid] = ch; nid += 1
    tok.base_chars = sorted(set(tok.base_chars) | set(extra))
    tok.save()
    real_vocab = len(tok.vocab) + 3
    print("[LLM层] 词表大小 %d（基256 + BPE合并）" % len(tok.vocab))
    # 编码为 token 序列
    seqs = []
    for t in texts:
        ids = tok.encode(t)
        if len(ids) >= 8:
            seqs.append(ids)
    # 训练样本：滑窗 (ctx -> next token)
    pairs = []
    for ids in seqs:
        for i in range(len(ids) - CTX):
            pairs.append((ids[i:i + CTX], ids[i + CTX]))
        if len(pairs) >= 24000:
            break
    pairs = pairs[:24000]
    print("[LLM层] 训练样本 %d" % len(pairs))
    model = CausalLM(real_vocab)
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
        print("[LLM层] epoch %d/%d loss=%.4f ppl=%.1f" % (ep + 1, epochs, avg, ppl))
    model.eval()
    torch.save({"state_dict": model.state_dict(), "config": {
        "vocab_size": real_vocab, "d": D_MODEL, "layers": N_LAYER,
        "heads": N_HEAD, "ctx": CTX}, "vocab_built": len(tok.vocab)},
        MODEL_PATH)
    params = sum(p.numel() for p in model.parameters())
    report = {
        "llm_version": "v1.0", "built_at": _now(),
        "corpus_source": ("本机会话记录（jsonl）+ /workspace 产出物，复用 feed_corpus 同源采集；"
                          "Byte-BPE 词表由本机语料自学；零外部数据集/零付费API/零积分"),
        "corpus_segments": len(texts), "train_pairs": len(pairs),
        "vocab_size": len(tok.vocab), "params": params,
        "config": {"d_model": D_MODEL, "layers": N_LAYER, "heads": N_HEAD, "ctx": CTX},
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "history": history, "final_loss": history[-1]["loss"], "final_ppl": history[-1]["ppl"],
        "honesty": ("本机小规模自回归LM(百万级参数/ctx128/Byte-BPE)，非通用大模型/非GPT-4/非AGI；"
                    "学词元统计分布不保证事实正确；事实问答走memory_rag检索溯源，"
                    "生成创作走上层TextGen(耗积分须授权)；全程CPU零第三方工具零积分"),
    }
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[LLM层] 落盘完成：params=%d final_ppl=%.1f" % (params, history[-1]["ppl"]))
    return report


def load_model():
    tok = ByteBPE.load()
    if not tok or not os.path.exists(MODEL_PATH):
        return None, None
    ck = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    cfg = ck["config"]
    model = CausalLM(cfg["vocab_size"], cfg["d"], cfg["layers"], cfg["heads"], cfg["ctx"])
    model.load_state_dict(ck["state_dict"])
    model.eval()
    return model, tok


def generate(prompt, max_new=60, temperature=0.85, top_k=30):
    model, tok = load_model()
    if not model:
        return "", "LLM层未训练"
    ids = tok.encode(prompt)
    if not ids:
        ids = [BOS]
    out = list(ids)
    with torch.no_grad():
        for _ in range(max_new):
            ctx = out[-CTX:]
            logits = model(torch.tensor([ctx], dtype=torch.long))[0, -1, :]
            logits = logits / temperature
            top = torch.topk(logits, min(top_k, logits.size(-1)))
            probs = torch.softmax(top.values, dim=-1)
            nxt = top.indices[torch.multinomial(probs, 1)].item()
            out.append(nxt)
            if nxt == EOS:
                break
    return tok.decode(out), None


def stat():
    if not os.path.exists(REPORT_PATH):
        return {"built": False}
    r = json.load(open(REPORT_PATH, encoding="utf-8"))
    r["built"] = True
    return r


def main():
    ap = argparse.ArgumentParser(description="大脑 LLM 层：本机自举自回归语言模型")
    ap.add_argument("--build-vocab", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    ap.add_argument("--gen", metavar="P")
    ap.add_argument("--max-new", type=int, default=60)
    ap.add_argument("--stat", action="store_true")
    a = ap.parse_args()
    if a.train:
        print(json.dumps(train(a.epochs), ensure_ascii=False, indent=2)); return 0
    if a.build_vocab:
        texts = _corpus()
        tok = ByteBPE().train(texts); tok.save()
        print("词表已建：%d，词表大小 %d" % (len(texts), len(tok.vocab))); return 0
    if a.gen:
        out, err = generate(a.gen, a.max_new)
        print("=== LLM 层续写 ===")
        print("输入:", a.gen)
        print("输出:", out if not err else "ERR " + err)
        return 0
    if a.stat:
        print(json.dumps(stat(), ensure_ascii=False, indent=2)); return 0
    ap.print_help(); return 0


if __name__ == "__main__":
    sys.exit(main())

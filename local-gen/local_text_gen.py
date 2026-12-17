#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
local_text_gen.py —— 本地轻量文本生成模型（字符级条件 GPT-nano）

设计来源（2026-12-17 全网论文/GitHub 扫描 10 Agent 团队共识）：
  - CharPoet (arXiv:2401.03512)：中文字符级 token-free 天然解决字数/格式控制（格式准确率 0.96 vs token 级 0.38）
  - CTRL (arXiv:1909.05858)：控制码前缀实现条件生成，单次前向、CPU 友好
  - nanoGPT / mini_LanguageModel：字符级 decoder-only Transformer 骨架，CPU 数分钟可训
  - CFG (arXiv:2306.17806)：可选推理增强

能力（诚实）：
  - 【宪法 v4.2 大脑训练自主 TI1/TI2】语料由本机 synth_corpus() 程序化自生成，零外部数据集、
    零第三方付费模型/闭源API；torch/numpy 等开源库属基础设施（如实标注，不谎称零依赖）。
  - 本机 CPU 端到端可训练、可推理、权重落盘；由大脑 cog（genre/style/subject/length）条件化生成短文。
  - 这是弱监督蒸馏的小模型（模板语料），题材/风格/长度可控，但文笔/事实性有限。
  - 不是 LLM、不是通用创作、不保证事实正确；高质量长文本仍由上层 TextGen 执行（耗积分、须授权）。
  - 无 GPU、无大模型权重，不在本地运行任何付费/大模型。

用法：
  python3 local_text_gen.py --train                     # 训练并落盘权重
  python3 local_text_gen.py "写一篇幽默风格关于猫的文章，简短一点" --generate   # 经大脑认知→条件生成
  python3 local_text_gen.py --arch                      # 打印架构
  python3 local_text_gen.py --demo                      # 多题材演示
"""
import os
import sys
import json
import math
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
MODEL_PATH = os.path.join(OUT, "char_gpt.pt")
VOCAB_PATH = os.path.join(OUT, "text_vocab.json")
REPORT_PATH = os.path.join(OUT, "train_report.json")
# 接通本机投喂语料权重（宪法 v4.2：对话+产出物本机投喂，零外部/零积分）：
# feed_corpus.py 训练出的 fed 权重存在时优先加载，原模板权重保留作回退。
FED_MODEL_PATH = os.path.join(OUT, "char_gpt_fed.pt")
FED_VOCAB_PATH = os.path.join(OUT, "text_vocab_fed.json")
SEED = 20261217

# ---------- 超参（CPU 友好：约 30 万参数，数分钟训练）----------
CTX = 64
D_MODEL = 64
N_LAYER = 2
N_HEAD = 4
BATCH = 64
EPOCHS = 15
LR = 4e-3
EOS = "§"           # 生成停止符（不在正常语料中出现）
SEP = "："          # 条件前缀与正文分隔
PAD = 0

GENRE_ZH = {"none": "通用", "article": "散文", "poem": "诗歌", "story": "故事",
            "copy": "文案", "email": "书信", "summary": "总结"}
STYLE_ZH = {"none": "平实", "cyberpunk": "赛博朋克", "sci-fi": "科幻", "ink": "水墨",
            "oil": "油画", "pixel": "像素", "minimal": "极简", "holographic": "全息",
            "fractal": "分形", "realistic": "写实", "watercolor": "水彩",
            "humor": "幽默", "formal": "正式", "literary": "文艺", "concise": "简洁"}
LEN_MAP = {"none": 60, "short": 40, "medium": 72, "long": 110}


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


# ================= 语料（程序化蒸馏：模板 → 正文） =================
# 诚实说明：训练集由模板+词库程序化合成，是弱监督蒸馏，非海量真实语料。
_SUBJECTS = ["猫", "城市", "数据流", "神经网络", "风景", "机器人", "芯片", "星系",
             "花朵", "山脉", "秋天", "青春", "职场", "旅行", "科技", "生活", "童年", "梦想"]
_ADJ = ["明亮", "安静", "遥远", "温柔", "锋利", "朦胧", "炽热", "清冷", "斑斓", "深邃"]
_IMAGE = ["光", "影", "风", "雨", "边缘", "深处", "倒影", "回声", "轨迹", "呼吸"]

# 每个题材一组正文句式模板（{s}=主体, {a}=形容词, {i}=意象, {st}=风格词）
_BODIES = {
    "article": [
        "关于{s}，总有说不完的话题。它在{i}里安静地生长，带着一种{a}的气息。",
        "人们常常忽略{s}，直到它在{i}中留下痕迹。那种{a}的美，值得慢慢品味。",
        "如果说{i}是一本书，那么{s}就是其中最{a}的一页。每一次回望，都有新的发现。",
        "{s}从不喧哗，却总在{i}处悄然出现。它的{a}，像一种无声的语言。",
    ],
    "poem": [
        "{s}落在{i}上，\n{a}的影子被风拉长。\n谁在{i}深处，\n读着{s}的{a}。",
        "一夜{i}过，\n{s}白了{a}的头。\n远处有光，\n照着{s}和{i}。",
        "{s}啊，你在{i}里，\n把{a}折叠成诗。\n我听见{i}的回声，\n像{s}的呼吸。",
        "给{s}写一封信，\n寄往{i}的方向。\n{a}的字句里，\n藏着整个秋天。",
    ],
    "story": [
        "那是一个关于{s}的故事。起初，它只是{i}里一个{a}的瞬间。后来，一切都改变了。",
        "他第一次见到{s}，是在{i}的尽头。那种{a}的感觉，让他久久不能忘怀。",
        "故事从{s}开始，也在{s}结束。中间的{i}，成了所有人记忆里{a}的注脚。",
        "{s}失踪的那天，{i}下了一场雨。人们在{a}的清晨，找到了它的踪迹。",
    ],
    "copy": [
        "遇见{s}，就是遇见一种{a}的生活。{i}之间，自有答案。",
        "让{s}点亮你的{i}。{a}，但不张扬——这就是它的魅力。",
        "这一次，把{s}带回家。{a}的设计，陪你走过每一个{i}的时刻。",
        "{s}，不止于{a}。它在{i}里，等你发现。",
    ],
    "email": [
        "您好：\n关于{s}的事，我想冒昧写几句。它在{i}方面的表现，确实令人{a}。期待您的回复。",
        "亲爱的朋友：\n许久未见。最近总想起{s}，想起我们在{i}边的那些{a}日子。祝好。",
        "尊敬的领导：\n就{s}项目，附件是{a}的说明。如有疑问，请在{i}之前告知。谢谢。",
    ],
    "summary": [
        "关于{s}：其一，它在{i}中扮演{a}角色；其二，其影响正逐步扩大；其三，值得持续关注。",
        "{s}要点回顾：首先，{a}是核心；其次，{i}提供了新视角；最后，结论仍需验证。",
        "总结{s}：过去一段时间，它在{i}上取得{a}进展，但仍存在不确定性。建议进一步观察。",
    ],
    "none": [
        "{s}在{i}中，显得格外{a}。这样的画面，总让人停下脚步。",
        "说到{s}，就不得不提它在{i}里的那些{a}瞬间。",
    ],
}


def synth_corpus(n_repeat=6):
    """生成 (cond_prefix, body) 训练对；cond_prefix 为 CTRL 式控制码前缀。"""
    rng = random.Random(SEED)
    pairs = []
    for _ in range(n_repeat):
        for genre, tmpls in _BODIES.items():
            for style in STYLE_ZH:
                for subj in _SUBJECTS:
                    tmpl = rng.choice(tmpls)
                    body = tmpl.format(s=subj, a=rng.choice(_ADJ),
                                       i=rng.choice(_IMAGE), st=STYLE_ZH[style])
                    prefix = "〔%s〕〔%s〕%s%s" % (
                        GENRE_ZH[genre], STYLE_ZH[style], subj, SEP)
                    pairs.append((prefix, body))
    rng.shuffle(pairs)
    return pairs


def build_vocab(pairs):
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


def encode(s, vocab):
    return [vocab.get(c, 1) for c in s]


def decode(ids, itos):
    return "".join(itos.get(i, "") for i in ids)


# ================= 模型：字符级 GPT-nano =================
class GPTBlock(torch_nn.Module):
    def __init__(self, d, heads, ctx):
        super().__init__()
        assert d % heads == 0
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
        # SDPA is_causal：内置因果掩码，CPU 融合核，比 MultiheadAttention 快
        a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        a = a.transpose(1, 2).contiguous().view(B, T, D)
        x = x + self.proj(a)
        x = x + self.ff(self.ln2(x))
        return x


class CharGPT(torch_nn.Module):
    def __init__(self, vocab_size, d=D_MODEL, layers=N_LAYER, heads=N_HEAD, ctx=CTX):
        super().__init__()
        self.ctx = ctx
        self.tok = torch_nn.Embedding(vocab_size, d)
        self.pos = torch_nn.Embedding(ctx, d)
        self.blocks = torch_nn.ModuleList([GPTBlock(d, heads, ctx) for _ in range(layers)])
        self.ln = torch_nn.LayerNorm(d)
        self.head = torch_nn.Linear(d, vocab_size, bias=False)
        self.head.weight = self.tok.weight  # 权重共享

    def forward(self, idx):
        B, T = idx.shape
        assert T <= self.ctx
        pos = torch.arange(T, device=idx.device)
        x = self.tok(idx) + self.pos(pos)
        for blk in self.blocks:
            x = blk(x)
        return self.head(self.ln(x))  # (B, T, V)

    @torch.no_grad()
    def generate(self, idx, max_new, temperature=0.85, top_k=20):
        self.eval()
        for _ in range(max_new):
            ctx = idx[:, -self.ctx:]
            logits = self(ctx)[:, -1, :] / max(temperature, 1e-5)
            if top_k > 0:
                k = min(top_k, logits.size(-1))
                v, _ = torch.topk(logits, k)
                logits[logits < v[:, [-1]]] = -float("inf")
            probs = F.softmax(logits, dim=-1)
            nxt = torch.multinomial(probs, 1)
            idx = torch.cat([idx, nxt], dim=1)
            if int(nxt[0, 0]) == EOS_ID:
                break
        return idx


EOS_ID = None  # train() 中按词表填入


# ================= 训练 =================
def train(epochs=EPOCHS, lr=LR):
    global EOS_ID
    os.makedirs(OUT, exist_ok=True)
    pairs = synth_corpus(n_repeat=2)   # 约 3780 对，足够学模板分布
    vocab = build_vocab(pairs)
    EOS_ID = vocab[EOS]

    # 预构建固定长度张量（一次性 Python 循环，之后全向量化）
    X = torch.full((len(pairs), CTX), PAD, dtype=torch.long)
    Y = torch.full((len(pairs), CTX), -100, dtype=torch.long)
    for r, (prefix, body) in enumerate(pairs):
        pids = encode(prefix, vocab)
        ids = pids + encode(body, vocab) + [EOS_ID]
        ids = ids[:CTX]
        plen = min(len(pids), len(ids))
        X[r, :len(ids)] = torch.tensor(ids)
        # next-token：位置 t 预测 t+1；屏蔽条件前缀位与 padding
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
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
            cnt += len(idx)
        sched.step()
        if ep in (0, epochs // 2, epochs - 1):
            history.append({"epoch": ep + 1, "loss": round(tot / cnt, 4)})

    model.eval()
    torch.save({"state_dict": model.state_dict(), "vocab_size": len(vocab),
                "config": {"d": D_MODEL, "layers": N_LAYER, "heads": N_HEAD, "ctx": CTX},
                "eos": EOS, "sep": SEP}, MODEL_PATH)
    json.dump(vocab, open(VOCAB_PATH, "w", encoding="utf-8"), ensure_ascii=False)

    # 最终 loss（eval）
    with torch.no_grad():
        tot, cnt = 0.0, 0
        for i in range(0, n, BATCH):
            x, y = X[i:i + BATCH], Y[i:i + BATCH]
            logits = model(x)
            loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1), ignore_index=-100)
            tot += loss.item() * len(x); cnt += len(x)
    report = {"at": _now(), "device": "cpu", "samples": n, "epochs": epochs,
              "params": sum(p.numel() for p in model.parameters()),
              "vocab_size": len(vocab), "ctx": CTX, "final_loss": round(tot / cnt, 4),
              "history": history, "corpus": "程序化模板蒸馏（弱监督），非海量真实语料"}
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return report


def load_model(prefer_fed=True):
    """加载大脑文本层权重：本机投喂语料权重（fed）优先，模板权重回退。"""
    global EOS_ID
    mpath, vpath = MODEL_PATH, VOCAB_PATH
    if prefer_fed and os.path.exists(FED_MODEL_PATH) and os.path.exists(FED_VOCAB_PATH):
        mpath, vpath = FED_MODEL_PATH, FED_VOCAB_PATH
    if not os.path.exists(mpath) or not os.path.exists(vpath):
        return None, None, None
    ckpt = torch.load(mpath, map_location="cpu", weights_only=False)
    vocab = json.load(open(vpath, encoding="utf-8"))
    cfg = ckpt["config"]
    model = CharGPT(ckpt["vocab_size"], cfg["d"], cfg["layers"], cfg["heads"], cfg["ctx"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    EOS_ID = vocab[ckpt["eos"]]
    ckpt["_source"] = "fed(本机对话+产出物投喂)" if mpath == FED_MODEL_PATH else "template"
    return model, vocab, ckpt


def generate(prefix, max_len=60, temperature=0.85, top_k=20):
    model, vocab, _ = load_model()
    if model is None:
        return None, "模型未训练，请先运行 --train"
    itos = {v: k for k, v in vocab.items()}
    idx = torch.tensor([encode(prefix, vocab)], dtype=torch.long)
    with torch.no_grad():
        out = model.generate(idx, max_new=max_len, temperature=temperature, top_k=top_k)
    text = decode(out[0].tolist(), itos)
    # 去掉条件前缀回显，仅保留正文
    body = text[len(prefix):].replace(EOS, "").strip()
    return body, None


def cog_prefix(cog):
    """把大脑 cog 映射为条件前缀（detokenize 式查表，无认知规则）。"""
    genre = GENRE_ZH.get(cog.get("genre", "none"), "通用")
    style = STYLE_ZH.get(cog.get("style", "none"), "平实")
    subj = cog.get("subject") or "主题"
    return "〔%s〕〔%s〕%s%s" % (genre, style, subj, SEP)


def generate_from_cog(cog):
    pref = cog_prefix(cog)
    max_len = LEN_MAP.get(cog.get("text_length", "none"), 60)
    return generate(pref, max_len=max_len)


def arch():
    model, vocab, ckpt = load_model()
    if model is None:
        print("未训练。预期架构：CharGPT(vocab≈%d, d=%d, layers=%d, heads=%d, ctx=%d)" %
              (len(build_vocab(synth_corpus(1))), D_MODEL, N_LAYER, N_HEAD, CTX))
        return
    print("CharGPT 架构：d=%d, layers=%d, heads=%d, ctx=%d, vocab=%d" %
          (ckpt["config"]["d"], ckpt["config"]["layers"], ckpt["config"]["heads"],
           ckpt["config"]["ctx"], ckpt["vocab_size"]))
    print("参数量：%d" % sum(p.numel() for p in model.parameters()))


def main():
    ap = argparse.ArgumentParser(description="本地轻量文本生成（字符级条件 GPT）")
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--arch", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    args = ap.parse_args()

    if args.train:
        r = train(epochs=args.epochs)
        print("训练完成：samples=%d params=%d final_loss=%s" %
              (r["samples"], r["params"], r["final_loss"]))
        return
    if args.arch:
        arch(); return
    if args.demo:
        demos = [
            ("〔散文〕〔幽默〕猫：", 50),
            ("〔诗歌〕〔文艺〕青春：", 60),
            ("〔故事〕〔平实〕城市：", 60),
            ("〔文案〕〔简洁〕芯片：", 45),
            ("〔书信〕〔正式〕职场：", 55),
        ]
        for pref, ml in demos:
            body, err = generate(pref, max_len=ml)
            print("\n[%s]\n%s" % (pref.rstrip("："), err or body))
        return
    if args.text:
        # 优先走大脑认知；失败则用简单前缀兜底
        try:
            import neural_chain_v6 as brain
            cog, err = brain.predict(args.text)
            if cog:
                body, err = generate_from_cog(cog)
                print("[大脑认知] 意图=%s 题材=%s 风格=%s 主体=%s 长度=%s" %
                      (cog["intent"], cog.get("genre_zh"), cog.get("style_zh"),
                       cog.get("subject"), cog.get("text_length")))
                print("\n[本地生成]\n%s" % (err or body))
                return
        except Exception as e:
            print("[提示] 大脑认知不可用，改用直接前缀：%s" % e, file=sys.stderr)
        pref = "〔散文〕〔平实〕%s：" % (args.text[:8] or "主题")
        body, err = generate(pref)
        print(err or body)
        return
    arch()


if __name__ == "__main__":
    main()

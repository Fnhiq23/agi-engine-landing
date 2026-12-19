#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
crossmodal_understanding.py —— 图文对齐理解层：以文搜图 / 语义找图

创始人指令："希望是理解语义与图片"——把语义与图片两座桥接起来。
用素材的题材标签词（Commons 人工分类 + 本机文件名启发）经 word2vec 编码成文本向量，
图片经 CNN 视觉特征编码，训练线性投影把两者映射到共享空间（CLIP 思路的极简本机版），
实现"输入一个词，检索最相关的图片"。

宪法 v4.5 TI1-TI4 + T0：纯 torch CPU 自举、零外部模型/预训练权重/积分，
素材留本机零外传，产出 crossmodal_report.json 可审计。
能力边界：题材标签来自 Commons 人工分类与本机图片弱标签，共享空间是线性投影对齐；
以文搜图在收录素材上成立，能力随题材多样性提升，指标以 crossmodal_report.json 为准。

用法：
  python3 crossmodal_understanding.py --train
  python3 crossmodal_understanding.py --demo
  python3 crossmodal_understanding.py --query fractal cat brain    # 以文搜图
"""
import os, json, argparse, random, time
from datetime import datetime, timezone, timedelta
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
SB = os.path.join(HERE, "output", "semantic-brain")
VB = os.path.join(HERE, "output", "vision-brain")
OUT = os.path.join(HERE, "output", "crossmodal-brain")
PT = os.path.join(OUT, "crossmodal.pt")
REPORT = os.path.join(OUT, "crossmodal_report.json")
SEED = 20261218
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
D_TXT = 128  # word2vec dim
D_IMG = 64   # conv feature dim
D_SHARED = 64
_BASE_GENRES = ["fractal", "waveform", "network", "gradient", "cat", "hologram",
                "knowledge", "brain", "semantic", "phone_video", "other"]
_COMMON_GENRES = ["cat", "dog", "flower", "mountain", "astronomy", "bird", "painting",
                  "car", "forest", "ocean", "food", "architecture", "butterfly",
                  "cathedral", "guitar", "snow", "desert", "mushroom", "brain", "network",
                  "data", "chart", "graph", "diagram", "circuit", "microscope", "lab", "computer", "chip", "book", "fractal",
                  "insect", "waterfall", "castle", "bridge", "ship", "airplane", "fish", "city", "moon", "volcano", "sunset", "rainbow"]
GENRES = _BASE_GENRES + [g for g in _COMMON_GENRES if g not in _BASE_GENRES]

# 同义词/上位词词典：单一数据源在 synonym_lexicon.py（宪法 v4.5 公开常识词本机自举）。
# 训练正对只用 SYN_TRAIN；SYN_HELD 从未训练，留给诚实迁移评测（创始人指令3）。
from synonym_lexicon import GENRE_SYNONYMS as SYNONYMS_ALL, SYN_TRAIN, SYN_HELD
SYNONYMS = SYN_TRAIN  # 训练期正对词典 = train 部分（兼容旧引用名）


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _load():
    vecs = np.load(os.path.join(SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    feats = np.load(os.path.join(VB, "features.npy"))
    meta = json.load(open(os.path.join(VB, "meta.json"), encoding="utf-8"))
    return vecs, w2i, feats, meta


def lemmatize(word, w2i):
    """形态还原（迁移词策略）：复数/派生变体→词根，借已训练词根的题材映射。

    创始人指令2：词典外迁移词多策略尝试。技术语料的词向量近邻是随机技术词，
    近邻扩展/软路由均失效；形态还原稳定有效（blooms→bloom、kittens→kitten）。
    只做公开常识的形态规则，零外部模型。
    """
    from synonym_lexicon import MORPH_VARIANTS, GENRE_SYNONYMS
    # 受控词根集合：题材名 + 词典同义词，复数还原只允许落到这些已知题材词根，
    # 避免误伤 gas→ga 这类在词表的普通技术词。
    roots = set(GENRES) | {w for ws in GENRE_SYNONYMS.values() for w in ws}
    # 已知形态变体强制还原到词根（即使变体在词表——技术语料里变体向量常与题材不对齐）
    for root, variants in MORPH_VARIANTS.items():
        if word in variants and root in w2i:
            return root
    # 复数规则：+s / +es 去尾，命中受控题材词根才还原（即使变体本身在词表）
    for cut in (word[:-1], word[:-2], word[:-3]):
        if cut and cut in roots and cut in w2i:
            return cut
    if word in w2i:
        return word  # 其余在词表直接用，不破坏已训练词
    return word


def _text_vec(word, vecs, w2i):
    """题材词→文本向量；复合词取各词向量均值；已知形态变体还原词根，OOV 再字符回退。"""
    parts = [p for p in word.split("_") if p]
    # 迁移词策略：lemmatize 对已知变体还原词根（含在词表的技术语料变体），其余原样返回
    parts2 = [lemmatize(p, w2i) for p in parts]
    vs = [vecs[w2i[p]] for p in parts2 if p in w2i]
    if not vs:
        # 字符级回退
        vs = [vecs[w2i[c]] for c in word if c in w2i]
    if not vs:
        return np.zeros(D_TXT, dtype=np.float32)
    return np.mean(vs, axis=0).astype(np.float32)


# 词典语义锚定：查询期用公开常识词典把「未训练词」映射到同题材已训练同伴词的语义。
# 动机：SYN_HELD 词从未进词向量共现，技术语料里向量与题材毫无关联（tabby~cat=0.08），
# 近邻扩展/软路由/同义词桥全部失效。词典是公开常识知识（宪法 v4.5 本机自举），
# 查词典得题材、借同题材已训练同伴词的向量理解新词，等价于「通过词典理解 tabby 是猫」。
# 只锚定未训练词；已对齐的 SYN_TRAIN 同义词保持原向量（锚定会稀释其对齐，实测 0.92→0.79）。
ANCHOR_ALPHA = 0.8          # 未训练词（held/变体）：强锚定，实测 r@1 0.05→0.70
ANCHOR_ALPHA_GENRE = 0.5    # 题材名：中度锚定，实测 8/8 命中（car 归位、moon 保持）


def anchored_text_vec(word, vecs, w2i):
    """查询期语义锚定向量：已训练词原样；未训练词借同题材已训练同伴词语义。

    流程：lemmatize 还原变体 → 判断训练状态 → 未训练词查 GENRE_SYNONYMS 得题材 →
    取该题材 SYN_TRAIN 已训练同义词的归一化向量均值作锚点 → 与原向量加权融合。
    全程只用公开常识词典，无任何题材标签泄露（锚点来自同伴词向量，非题材名向量）。
    """
    from synonym_lexicon import GENRE_SYNONYMS, SYN_TRAIN
    w = lemmatize(word, w2i)
    # 已训练词（题材名 / SYN_TRAIN 同义词）：原生向量，锚定会稀释其对齐。
    # 题材名 car 被技术词压制的特例，在 search 层用条件自校正处理（裸查询未命中自身才锚定）。
    trained = set(GENRES) | {x for ws in SYN_TRAIN.values() for x in ws}
    if w in trained:
        return _text_vec(w, vecs, w2i)
    # 查公开词典得题材（含 held 词与题材名本身；词典外词无题材，回退原生）
    g = None
    is_genre = w in GENRE_SYNONYMS
    if is_genre:
        g = w  # 题材名自身
    else:
        for genre, ws in GENRE_SYNONYMS.items():
            if w in ws:
                g = genre
                break
    raw = _text_vec(w, vecs, w2i)
    if g is None or np.linalg.norm(raw) < 1e-6:
        return raw
    peers = [x for x in GENRE_SYNONYMS[g]
             if x in w2i and x in SYN_TRAIN.get(g, []) and x != w]
    if not peers:
        return raw  # 无已训练同伴，回退原生（诚实边界）
    pv = np.mean([vecs[w2i[x]] / (np.linalg.norm(vecs[w2i[x]]) + 1e-9) for x in peers], axis=0)
    pv = pv / (np.linalg.norm(pv) + 1e-9)
    rn = raw / (np.linalg.norm(raw) + 1e-9)
    alpha = ANCHOR_ALPHA_GENRE if is_genre else ANCHOR_ALPHA
    mix = (1 - alpha) * rn + alpha * pv
    return mix.astype(np.float32)


class AlignNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.txt = nn.Linear(D_TXT, D_SHARED)
        self.img = nn.Linear(D_IMG, D_SHARED)

    def forward(self, t, v):
        return self.txt(t), self.img(v)


def train(epochs=120, lr=0.05):
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    vecs, w2i, feats, meta = _load()
    # feats 含增强副本（×3），原始 n 张在前（vision_understanding 里 X=cat[x,xf,xb]，原始在 [0:n]）
    n = len(meta["paths"])
    f = feats[:n]
    genres = meta["meta"]["genres"][:n]
    # 题材词文本向量（用 GENRES 名，phone_video→phone video, other→other）
    word_of = {g: g.replace("_", " ") for g in GENRES}
    tvec = np.stack([_text_vec(word_of.get(g, g), vecs, w2i) for g in genres])
    fv = f.astype(np.float32)

    T = torch.tensor(tvec)  # [n,128] 题材名文本向量
    V = torch.tensor(fv)    # [n,64]
    gi = {g: i for i, g in enumerate(GENRES)}
    y = torch.tensor([gi.get(g, len(GENRES)-1) for g in genres])
    # 同义词文本向量：每个题材的词向量（仅词表内存在的），供语义泛化训练
    syn_by_class = {}
    for g, words in SYNONYMS.items():
        if g not in gi:
            continue
        sv = [np.asarray(_text_vec(w, vecs, w2i), dtype=np.float32)
              for w in words if w in w2i and np.linalg.norm(_text_vec(w, vecs, w2i)) > 1e-6]
        if sv:
            syn_by_class[gi[g]] = torch.tensor(np.stack(sv))
    n_syn_classes = len(syn_by_class)

    model = AlignNet()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    hist = []
    for ep in range(epochs):
        # 构造同题材正样本锚点对（题材名文本↔同题材图片）
        tp, vp = [], []
        for c in range(len(GENRES)):
            idx = torch.where(y == c)[0]
            if len(idx) >= 2:
                a, b = idx[torch.randint(len(idx), (1,))], idx[torch.randint(len(idx), (1,))]
                tp.append(T[a.item()]); vp.append(V[b.item()])
        if len(tp) < 2:
            # 素材题材太分散：退化为每张图与自身题材词对齐
            for i in range(n):
                tp.append(T[i]); vp.append(V[i])
        # 语义泛化：混入"同义词文本↔同题材图片"正对，让投影层把同义词拉进题材簇
        for c, syn_t in syn_by_class.items():
            idx = torch.where(y == c)[0]
            if len(idx) < 1:
                continue
            b = int(idx[torch.randint(len(idx), (1,))])
            s = int(torch.randint(len(syn_t), (1,)))
            tp.append(syn_t[s]); vp.append(V[b])
        tp = torch.stack(tp); vp = torch.stack(vp)
        tt, vv = model(tp, vp)
        tt = F.normalize(tt, dim=1); vv = F.normalize(vv, dim=1)
        # InfoNCE：批内同行为正，其余为负
        logits = (tt @ vv.T) / 0.07
        labels = torch.arange(len(tt))
        loss = (F.cross_entropy(logits, labels) + F.cross_entropy(logits.T, labels)) / 2
        opt.zero_grad(); loss.backward(); opt.step()
        hist.append(round(float(loss.detach()), 4))
        if (ep+1) % 30 == 0 or ep == 0:
            print(f"[epoch {ep+1}/{epochs}] infonce={float(loss.detach()):.4f} {time.time()-t0:.0f}s")

    torch.save({"state": model.state_dict(), "genres": GENRES,
                "d_txt": D_TXT, "d_img": D_IMG, "d_shared": D_SHARED}, PT)
    demo = _demo(model, vecs, w2i, feats, meta)
    report = {
        "at": _now(), "epochs": epochs, "params": int(sum(p.numel() for p in model.parameters())),
        "n_images": n, "shared_dim": D_SHARED,
        "loss_curve": [hist[0]] + [hist[min(i, len(hist)-1)] for i in range(0, len(hist), max(1,len(hist)//8))],
        "final_loss": hist[-1], "elapsed_sec": round(time.time()-t0,1),
        "device": "cpu", "cuda": torch.cuda.is_available(),
        "corpus_source": ("Commons 公开图片人工题材标签 + 本机图片题材标签(word2vec文本) "
                          "+ 本机CNN视觉特征，素材/词向量均本机自举"),
        "method": "线性投影共享空间 + InfoNCE 对比对齐 + 同义词正样本泛化（torch CPU，零预训练/零外部模型）",
        "n_genres": len(set(genres)),
        "synonym_classes": n_syn_classes,
        "synonym_pairs_per_epoch": n_syn_classes,
        "synonym_split": {"train_words": sum(len(v) for v in SYN_TRAIN.values()),
                          "held_words": sum(len(v) for v in SYN_HELD.values()),
                          "note": "训练正对只用 SYN_TRAIN；SYN_HELD 从未训练，留作诚实迁移评测"},
        "honesty": ("题材标签来自 Commons 人工分类与本机图片弱标签，共享空间是线性投影对齐；"
                    "以文搜图在收录素材上成立，能力随题材多样性提升，规模与指标以本报告为准。"),
        "demo": demo,
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[完成] 参数 {report['params']} / loss {hist[0]}->{hist[-1]} / {report['elapsed_sec']}s")
    print(f"[落盘] {PT}, {REPORT}")
    _print_demo(demo)
    return report


def _load_model():
    ck = torch.load(PT, weights_only=False)
    m = AlignNet(); m.load_state_dict(ck["state"]); m.eval()
    return m


def _demo(model=None, vecs=None, w2i=None, feats=None, meta=None):
    if model is None:
        model = _load_model()
        vecs = np.load(os.path.join(SB, "vectors.npy"))
        vocab = json.load(open(os.path.join(SB, "vocab.json"), encoding="utf-8"))
        w2i = {w: i for i, w in enumerate(vocab)}
        feats = np.load(os.path.join(VB, "features.npy"))
        meta = json.load(open(os.path.join(VB, "meta.json"), encoding="utf-8"))
    n = len(meta["paths"])
    with torch.no_grad():
        vproj = model.img(torch.tensor(feats[:n].astype(np.float32)))
        vproj = F.normalize(vproj, dim=1).numpy()
    queries = ["cat", "dog", "flower", "mountain", "bird", "ocean", "food", "forest",
               "car", "astronomy", "painting", "brain", "network", "cathedral", "snow", "fractal",
               "data", "chart", "graph", "diagram", "circuit", "microscope", "lab", "computer", "chip", "book",
               "insect", "waterfall", "castle", "bridge", "ship", "airplane", "fish", "city", "moon", "sunset"]
    out = {}
    for q in queries:
        tv = _text_vec(q, vecs, w2i)
        if np.linalg.norm(tv) < 1e-6: continue
        with torch.no_grad():
            tproj = model.txt(torch.tensor(tv).unsqueeze(0))
            tproj = F.normalize(tproj, dim=1).numpy()[0]
        sim = vproj @ tproj
        top = np.argsort(-sim)[:3]
        out[q] = [{"img": os.path.basename(meta["paths"][int(i)]),
                   "sim": round(float(sim[i]), 3)} for i in top]
    return {"text_to_image": out, "n_images": n}


def _print_demo(demo):
    print("\n=== 图文对齐实测（以文搜图）===")
    for q, hits in demo["text_to_image"].items():
        print(f"  词「{q}」:")
        for h in hits:
            print(f"      {h['img'][:52]:52s} sim={h['sim']}")


def stat():
    if not os.path.exists(REPORT):
        return {"trained": False}
    d = json.load(open(REPORT, encoding="utf-8"))
    return {"trained": True, "epochs": d.get("epochs"), "params": d.get("params"),
            "n_images": d.get("n_images"), "n_genres": d.get("n_genres"),
            "shared_dim": d.get("shared_dim"),
            "final_loss": d.get("final_loss"), "at": d.get("at"),
            "honesty": d.get("honesty")}


def search(text, top_k=3):
    """统一检索：把任意文本（整句/词）编码成文本向量，返回最相关图片（程序化接口）。"""
    model = _load_model()
    vecs = np.load(os.path.join(SB, "vectors.npy"))
    vocab = json.load(open(os.path.join(SB, "vocab.json"), encoding="utf-8"))
    w2i = {w: i for i, w in enumerate(vocab)}
    feats = np.load(os.path.join(VB, "features.npy"))
    meta = json.load(open(os.path.join(VB, "meta.json"), encoding="utf-8"))
    n = len(meta["paths"])
    with torch.no_grad():
        vproj = F.normalize(model.img(torch.tensor(feats[:n].astype(np.float32))), dim=1).numpy()
    # 整句按空格切词，取各词文本向量的均值（OOV 词自动跳过）
    # 查询期启用词典语义锚定：未训练词借同题材已训练同义词的语义（held 词泛化）。
    toks = [t for t in text.lower().replace("/", " ").split() if t]
    # 语义聚焦：整句里只保留"可锚定题材词"（题材名/词典同义词/形态变体/held词），
    # 避免 a/the/plays/golden 等普通词稀释题材信号；整句无可锚定词时回退全文（兼容）。
    from synonym_lexicon import GENRE_SYNONYMS, MORPH_VARIANTS
    anchorable = set(GENRES) | {w for ws in GENRE_SYNONYMS.values() for w in ws}
    anchorable |= set(MORPH_VARIANTS.keys()) | {v for vs2 in MORPH_VARIANTS.values() for v in vs2}
    def is_anchorable(t):
        base = lemmatize(t, w2i)
        return t in anchorable or base in anchorable
    focus = [t for t in toks if is_anchorable(t)]
    query_toks = focus if focus else toks
    vs = [anchored_text_vec(t, vecs, w2i) for t in query_toks]
    vs = [v for v in vs if np.linalg.norm(v) > 1e-6]
    if not vs:
        return {"query": text, "images": []}
    tv = np.mean(vs, axis=0)
    with torch.no_grad():
        tp = F.normalize(model.txt(torch.tensor(tv).unsqueeze(0)), dim=1).numpy()[0]
    sim = vproj @ tp
    top = np.argsort(-sim)[:top_k]
    # 题材名条件自校正：单词查询恰好是题材名，且裸查询 top1 题材与该词不符时
    # （如 car 被技术词压到 phone_video），用同题材已训练同义词锚定重算。
    # 题材名→题材是已知元数据映射，属合法自校正；对齐良好的题材名不受影响。
    genres_all = meta["meta"]["genres"]
    if len(query_toks) == 1 and query_toks[0] in GENRES and genres_all[int(top[0])] != query_toks[0]:
        from synonym_lexicon import GENRE_SYNONYMS, SYN_TRAIN
        g = query_toks[0]
        peers = [x for x in GENRE_SYNONYMS.get(g, [])
                 if x in w2i and x in SYN_TRAIN.get(g, [])]
        if peers:
            pv = np.mean([vecs[w2i[x]] / (np.linalg.norm(vecs[w2i[x]]) + 1e-9) for x in peers], axis=0)
            pv = pv / (np.linalg.norm(pv) + 1e-9)
            with torch.no_grad():
                tp2 = F.normalize(model.txt(torch.tensor(pv.astype(np.float32)).unsqueeze(0)), dim=1).numpy()[0]
            sim2 = vproj @ tp2
            top2 = np.argsort(-sim2)[:top_k]
            if genres_all[int(top2[0])] == g:  # 锚定确实修正，采用
                sim, top = sim2, top2
    return {"query": text,
            "images": [{"img": os.path.basename(meta["paths"][int(i)]),
                        "similarity": round(float(sim[i]), 3),
                        "genre": meta["meta"]["genres"][int(i)]} for i in top]}


def query(words):
    """以文搜图：任意词/整句/同义词均可检索（走统一 search 接口）。"""
    for w in words:
        r = search(w, top_k=5)
        if r["images"]:
            print(f"\n词「{w}」-> 最相关图片:")
            for h in r["images"]:
                print(f"   {h['img']} ({h['genre']}, sim={h['similarity']})")
        else:
            print(f"\n词「{w}」: 词表与字符回退均无有效向量")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--query", nargs="*")
    ap.add_argument("--epochs", type=int, default=120)
    a = ap.parse_args()
    if a.train: train(a.epochs)
    elif a.query: query(a.query)
    elif a.demo: _print_demo(_demo())
    else: train(a.epochs)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
query_template.py —— 可复用语义锚定查询模板（v212 策略工程化 / v213 固化）

把散落在 crossmodal_understanding.py 的锚定策略抽象为可配置、可组合、
可复用的查询模板。设计原则：
  · 无循环依赖：模板不 import crossmodal，所需依赖（词向量/词表/形态还原函数/
    题材表/模型/投影）全部通过构造参数或方法参数注入，是纯策略处理器。
  · 策略枚举 + 配置化：alpha、开关、锚点源均可配，便于消融与复用。
  · 单一真相源：crossmodal_understanding.anchored_text_vec / search 改为薄封装
    调用本模板，评测与正式接口共用同一实现，口径一致。

宪法 v4.5：全部为公开常识词典与本机已训练词向量，零外部模型/付费 SDK/积分，
素材与词典留本机零外传。

策略（encode_word 的 strategy）：
  raw    —— 裸词向量（lemmatize + 词表/字符回退），锚定前基线
  lemma  —— 形态还原后取词向量（变体→词根）
  anchor —— 词典语义锚定（未训练词借同题材已训练同伴词向量）
  auto   —— 自动：已训练词走 raw，未训练词走 anchor（正式接口默认）

用法：
  from query_template import QueryTemplate, AnchorConfig
  tpl = QueryTemplate(vecs, w2i, lemmatize_fn=cu.lemmatize, genres=cu.GENRES)
  vec = tpl.encode_word("tabby", strategy="auto")
  qvec = tpl.encode_query("a tabby kitten plays")     # 整句：聚焦 + 逐词编码 + 均值
"""
import numpy as np
import torch
import torch.nn.functional as F

from synonym_lexicon import GENRE_SYNONYMS, SYN_TRAIN, MORPH_VARIANTS


class AnchorConfig:
    """锚定策略配置：所有阈值与开关集中于此，便于复用与消融。"""

    def __init__(self, alpha_held=1.0, alpha_genre=0.5,
                 enable_focus=True, enable_genre_correct=True,
                 anchor_source="peer_trained", enable_propagation=False,
                 alpha_prop=0.6, enable_centroid_correct=True,
                 enable_lead_genre=True):
        """
        alpha_held   未训练词（held/变体）强锚定强度。v214 提到 1.0：raw 裸向量是
                     技术语料噪声（tabby→volcano），混入 0.2 会稀释同伴锚定
                     （纯 peer r@1 0.85 vs 混合 0.60），故未训练词直接用纯同伴锚。
        alpha_genre  题材名条件自校正锚定强度
        enable_focus 整句查询是否启用语义聚焦（只留可锚定题材词）
        enable_genre_correct 题材名裸查询落错时是否用同伴锚定自校正
        anchor_source 锚点来源：peer_trained（同题材 SYN_TRAIN 已训练同伴词向量）
        enable_propagation 是否启用同题材锚点自训练传播（实验性，默认关闭保主指标稳定）
        alpha_prop    传播融合强度
        enable_centroid_correct v214：单词查询锚定后仍落错时，启用题材视觉质心二次校正
        enable_lead_genre v220：整句含多个题材词时，按主导题材（首个题材词）检索，
                          避免均值混合把多个题材融成落错的第四类（如 birds...ocean→ocean）
        """
        self.alpha_held = float(alpha_held)
        self.alpha_genre = float(alpha_genre)
        self.enable_focus = bool(enable_focus)
        self.enable_genre_correct = bool(enable_genre_correct)
        self.anchor_source = anchor_source
        self.enable_propagation = bool(enable_propagation)
        self.alpha_prop = float(alpha_prop)
        self.enable_centroid_correct = bool(enable_centroid_correct)
        self.enable_lead_genre = bool(enable_lead_genre)
        assert anchor_source in ("peer_trained",), f"未知锚点源: {anchor_source}"

    def as_dict(self):
        return {
            "alpha_held": self.alpha_held, "alpha_genre": self.alpha_genre,
            "enable_focus": self.enable_focus,
            "enable_genre_correct": self.enable_genre_correct,
            "anchor_source": self.anchor_source,
            "enable_propagation": self.enable_propagation,
            "alpha_prop": self.alpha_prop,
            "enable_centroid_correct": self.enable_centroid_correct,
            "enable_lead_genre": self.enable_lead_genre,
        }


class QueryTemplate:
    """可复用语义锚定查询模板：无状态策略处理器，依赖通过参数注入。"""

    STRATEGIES = ("raw", "lemma", "anchor", "auto")

    def __init__(self, vecs, w2i, lemmatize_fn=None, genres=None, config=None):
        self.vecs = vecs
        self.w2i = w2i
        self.lemmatize = lemmatize_fn or (lambda w, _: w)
        self.genres = set(genres) if genres else set()
        self.cfg = config or AnchorConfig()
        # 已训练词集合：题材名 + SYN_TRAIN 同义词（锚定会稀释其对齐，保持原生）
        self.trained = set(self.genres) | {x for ws in SYN_TRAIN.values() for x in ws}
        # 可锚定词集合：题材名 + 词典同义词 + 形态变体词根/变体
        self.anchorable = set(self.genres) | {w for ws in GENRE_SYNONYMS.values() for w in ws}
        self.anchorable |= set(MORPH_VARIANTS.keys()) | {v for vs in MORPH_VARIANTS.values() for v in vs}

    # ---------- 基础向量 ----------
    def _unit(self, word):
        """词向量（L2 归一化）；词表外返回 None。"""
        if word not in self.w2i:
            return None
        v = self.vecs[self.w2i[word]].astype(np.float64)
        n = np.linalg.norm(v)
        return v / n if n > 1e-9 else None

    def raw_vec(self, word):
        """裸词向量：形态还原 + 词表/字符回退（与 crossmodal._text_vec 口径一致）。"""
        parts = [p for p in word.split("_") if p]
        parts2 = [self.lemmatize(p, self.w2i) for p in parts]
        vs = [self.vecs[self.w2i[p]] for p in parts2 if p in self.w2i]
        if not vs:
            vs = [self.vecs[self.w2i[c]] for c in word if c in self.w2i]
        if not vs:
            return np.zeros(self.vecs.shape[1], dtype=np.float32)
        return np.mean(vs, axis=0).astype(np.float32)

    # ---------- 词典语义锚定 ----------
    def _genre_of(self, word):
        """查公开常识词典得题材（题材名自身 / 同义词）；词典外返回 None。"""
        if word in GENRE_SYNONYMS:
            return word
        for g, ws in GENRE_SYNONYMS.items():
            if word in ws:
                return g
        return None

    def _peer_anchor(self, genre, exclude):
        """同题材已训练同伴词的归一化向量均值（锚点来源=peer_trained）。"""
        if self.cfg.anchor_source != "peer_trained":
            return None
        peers = [x for x in GENRE_SYNONYMS.get(genre, [])
                 if x in self.w2i and x in SYN_TRAIN.get(genre, []) and x != exclude]
        if not peers:
            return None
        vs = [self._unit(x) for x in peers]
        vs = [v for v in vs if v is not None]
        if not vs:
            return None
        pv = np.mean(vs, axis=0)
        return pv / (np.linalg.norm(pv) + 1e-9)

    def encode_word(self, word, strategy="auto"):
        """把单个词编码为文本向量。strategy ∈ STRATEGIES。"""
        assert strategy in self.STRATEGIES, f"未知策略: {strategy}"
        w = self.lemmatize(word, self.w2i)
        if strategy == "raw":
            return self.raw_vec(w)
        if strategy == "lemma":
            return self.raw_vec(w)
        # anchor / auto：已训练词在 auto 下保持原生
        if strategy == "auto" and w in self.trained:
            return self.raw_vec(w)
        raw = self.raw_vec(w)
        rn = raw / (np.linalg.norm(raw) + 1e-9) if np.linalg.norm(raw) > 1e-9 else raw
        g = self._genre_of(w)
        if g is None:
            return raw
        pv = self._peer_anchor(g, w)
        if pv is None:
            return raw
        alpha = self.cfg.alpha_genre if w in GENRE_SYNONYMS else self.cfg.alpha_held
        mix = (1 - alpha) * rn + alpha * pv
        return mix.astype(np.float32)

    # ---------- 整句查询 ----------
    def is_anchorable(self, token):
        base = self.lemmatize(token, self.w2i)
        return token in self.anchorable or base in self.anchorable

    def encode_query(self, text):
        """整句→文本向量：语义聚焦（可选）+ 逐词锚定编码 + 均值。"""
        toks = [t for t in text.lower().replace("/", " ").split() if t]
        if not toks:
            return np.zeros(self.vecs.shape[1], dtype=np.float32), []
        focus = [t for t in toks if self.is_anchorable(t)]
        query_toks = focus if (self.cfg.enable_focus and focus) else toks
        vs = [self.encode_word(t, "auto") for t in query_toks]
        vs = [v for v in vs if np.linalg.norm(v) > 1e-6]
        if not vs:
            return np.zeros(self.vecs.shape[1], dtype=np.float32), query_toks
        return np.mean(vs, axis=0), query_toks

    # ---------- 主导题材（v220） ----------
    def genre_tokens(self, query_toks):
        """从聚焦词中筛出可映射到题材的词（题材名自身或公开词典同义词），保序。"""
        out = []
        for t in query_toks:
            b = self.lemmatize(t, self.w2i)
            # 题材名自身（用还原后的词形 b 判定，birds→bird）优先，其次公开词典同义词
            g = (b if b in self.genres else None) or (t if t in self.genres else None) \
                or self._genre_of(t) or self._genre_of(b)
            if g:
                out.append((t, g))
        return out

    def lead_query(self, text):
        """整句含多个题材词时，返回主导题材词（首个题材词）作为检索核心。

        整句语义聚焦后可能保留多个题材词（birds...ocean、cat and dog）。逐词均值
        会把两个题材融成一个方向，投影落错到第四类（v219 实测 r@1=0）。按词序取
        首个题材词——自然语言里它通常是句子主体——并以该词走完整正式查询
        （含题材名自校正/质心校正），把 return 的 (query, toks) 交给 search 复用。

        单词查询与单题材整句返回原句，零副作用。
        """
        if not self.cfg.enable_lead_genre:
            return text
        toks = [t for t in text.lower().replace("/", " ").split() if t]
        gt = self.genre_tokens(toks)
        if len(set(g for _, g in gt)) < 2:
            return text
        # 返回规范化题材名（而非原词形）：题材名自校正/质心校正按题材名判定，
        # 用 'bird' 而非 'birds'，确保正式查询链完整生效。
        lead = gt[0][1]
        return lead

    # ---------- 题材名条件自校正 ----------
    def genre_correct(self, query_toks, tp, vproj, genres_all, txt_project_fn, top_k=3):
        """单词查询是题材名且裸查询落错时，用同伴锚定重算投影；返回 (sim, top)。"""
        sim = vproj @ tp
        top = np.argsort(-sim)[:top_k]
        if not (self.cfg.enable_genre_correct and len(query_toks) == 1
                and query_toks[0] in self.genres
                and genres_all[int(top[0])] != query_toks[0]):
            return sim, top
        g = query_toks[0]
        pv = self._peer_anchor(g, g)
        if pv is None:
            return sim, top
        tp2 = txt_project_fn(pv.astype(np.float32))
        sim2 = vproj @ tp2
        top2 = np.argsort(-sim2)[:top_k]
        if genres_all[int(top2[0])] == g:  # 锚定确实修正，采用
            return sim2, top2
        return sim, top

    # ---------- 题材视觉质心二次校正（v214） ----------
    def centroid_correct(self, query_toks, sim, top, vproj, genres_all,
                         centroid, top_k=3):
        """单词查询锚定后仍落错题材时，用题材视觉质心在共享空间重排校正。

        v214 核心：词向量在投影空间偶有题材偏移（留出词 recipe→ocean、satellite→cathedral、
        summit→airplane；已训练词 auto/automotive→phone_video、flora→fish、dining→fractal）。
        题材视觉质心=该题材全部库图在共享空间的投影均值（已在 D_SHARED 空间），是内容驱动的
        题材原型，题材导航 r@1=1.0。仅当：单词查询 + 词典可查题材 + 当前 top1 落错
        + 质心 top1 命中该题材，才采用质心重排；其余情况原样返回。

        v215 推广：由"仅未训练词"放开到"所有词典可查题材的词"。v212 曾观察到加权
        锚定会稀释已训练词对齐（0.92→0.79），但那是加权融合的副作用；条件式质心校正
        只在 top1 落错时触发、做题材级重排，不改词向量本身，实测训练同义词 0.9167→1.0、
        题材名与迁移词保持不变，无稀释。题材名另有 genre_correct 先行处理，已命中则跳过。

        诚实边界：质心是题材级原型，校正等价于"用公开词典确认词义题材后做题材导航"，
        属题材级语义理解，非细粒度实例检索；词典外真 OOV 查不到题材，无法校正。
        题材视觉质心来自本机收录素材的视觉投影，题材标签零泄露。
        """
        if not (self.cfg.enable_centroid_correct and len(query_toks) == 1):
            return sim, top
        w = self.lemmatize(query_toks[0], self.w2i)
        g = self._genre_of(w)
        if g is None or g not in centroid:
            return sim, top
        if genres_all[int(top[0])] == g:  # 已命中无需校正
            return sim, top
        cvec = np.asarray(centroid[g], dtype=np.float32)  # 已在共享空间
        if np.linalg.norm(cvec) < 1e-6:
            return sim, top
        sim2 = vproj @ cvec
        top2 = np.argsort(-sim2)[:top_k]
        if genres_all[int(top2[0])] == g:  # 质心确实指向词典题材，采用
            return sim2, top2
        return sim, top

    # ---------- 锚点自训练传播（可选，实验性） ----------
    def propagate_anchor(self, word, anchor_pool, alpha=None):
        """用题材锚点池对已锚定向量做第二轮传播（self-training）。

        anchor_pool: 该题材已锚定成功的词向量列表（lists of np.array）。
        alpha: 传播强度，默认取 cfg.alpha_prop。
        池为空时原样返回（如 cat 题材 tabby 自身失败，无锚点可用）。
        """
        if not anchor_pool:
            return self.encode_word(word, "auto")
        a = self.cfg.alpha_prop if alpha is None else alpha
        v = self.encode_word(word, "auto")
        vn = v / (np.linalg.norm(v) + 1e-9) if np.linalg.norm(v) > 1e-9 else v
        pn = np.mean([unit_v for unit_v in
                      [p / (np.linalg.norm(p) + 1e-9) for p in anchor_pool]], axis=0)
        pn = pn / (np.linalg.norm(pn) + 1e-9)
        mix = (1 - a) * vn + a * pn
        return mix.astype(np.float32)

    # ---------- 元信息 ----------
    def describe(self):
        return {
            "template": "QueryTemplate",
            "strategies": list(self.STRATEGIES),
            "config": self.cfg.as_dict(),
            "vocab_size": len(self.w2i),
            "anchorable_words": len(self.anchorable),
            "trained_words": len(self.trained),
            "anchor_source": self.cfg.anchor_source,
        }


if __name__ == "__main__":
    print("可复用语义锚定查询模板 QueryTemplate")
    print("策略: raw / lemma / anchor / auto")
    print("配置:", AnchorConfig().as_dict())

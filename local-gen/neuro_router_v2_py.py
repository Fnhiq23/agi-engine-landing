#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经大脑 v2 的 Python 前向实现——与前端 app.html 的 NeuroRouterV2 逐字等价。
用途：把 v2 词级语义路由接入后端 GenGuard（genguard_kit），消除前后端大脑不一致。
零外部依赖：仅 re + json + numpy(可选，这里纯 Python)。零下载/零积分。

第一性原理：前端 NeuroRouterV2 与后端必须用同一套特征(词级 one-hot+OOV哈希)与同一份权重，
否则"同一个大脑"在不同端给出不同决策，谈何一致。v270 前后端仍用 v233 字符哈希(权重45KB)，
前端已是 v2 词级(权重725KB)，本模块补齐后端。
"""
import os, re, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "neuro_router_v2_weights.json")
STOP = set("的这那个一些是我把用给对和在与为从到有做看找按让就都还也很不没之其以将被使再更上下里后前中大小怎么什么能否会要请帮我你他她它们又只并或但如比如所说言语道一二三四五六七八九十")


def _load():
    with open(WEIGHTS, encoding="utf-8") as f:
        w = json.load(f)
    return w


_W = None
_VOCAB = None
_ACTIONS = None


def _ensure():
    global _W, _VOCAB, _ACTIONS
    if _W is None:
        _W = _load()
        _VOCAB = _W["vocab"]
        _ACTIONS = _W["actions"]


def tokens(text):
    """与前端 NeuroRouterV2.tokens 逐字等价：英文/数字 word + 中文单字(去停用) + 相邻 bigram。"""
    s = str(text).lower()
    toks = []
    for w in re.findall(r"[a-z]{2,}|\d+", s):
        toks.append("w:" + w)
    zh = [c for c in s if "\u4e00" <= c <= "\u9fff"]
    for c in zh:
        if c not in STOP:
            toks.append("c:" + c)
    for i in range(len(zh) - 1):
        if zh[i] not in STOP or zh[i + 1] not in STOP:
            toks.append("b:" + zh[i] + zh[i + 1])
    return toks


def oov_hash(x, mod=32):
    h = 0
    for c in x:
        h = (h * 131 + ord(c)) % 1000000007
    return h % mod


def feat(text):
    """词级 one-hot + OOV 哈希，L2 归一。与前端 featWord 逐字等价。"""
    _ensure()
    v = [0.0] * _W["n_in"]
    d = len(_VOCAB)
    for x in tokens(text):
        if x in _VOCAB:
            v[_VOCAB[x]] += 1.0
        else:
            v[d + oov_hash(x, _W.get("n_oov_hash", 32))] += 0.5
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v] if n > 0 else v


def _relu(x):
    return [max(0.0, v) for v in x]


def _linear(x, layer):
    Wr, b = layer["W"], layer["b"]
    return [b[r] + sum(x[c] * Wr[r][c] for c in range(len(x))) for r in range(len(b))]


def route(intent, points=None):
    """与前端 NeuroRouterV2.route 等价：返回 {action, index, conf, probs, engine, vocabHit, oovRate, nTokens}。"""
    _ensure()
    z = feat(intent or "")
    layers = _W["layers"]
    for lyr in layers[:-1]:
        z = _relu(_linear(z, lyr))
    logits = _linear(z, layers[-1])
    mx = max(logits)
    ex = [math.exp(v - mx) for v in logits]
    sm = sum(ex)
    pr = [v / sm for v in ex]
    best = max(range(len(pr)), key=lambda i: pr[i])
    ts = tokens(intent or "")
    hit = sum(1 for t in ts if t in _VOCAB)
    oov_rate = (len(ts) - hit) / len(ts) if ts else 0.0
    return {
        "action": _ACTIONS[best], "index": best, "conf": pr[best], "probs": pr,
        "engine": "neural-router-v2", "vocabHit": hit, "oovRate": oov_rate,
        "nTokens": len(ts),
    }


def neural_fn(intent, points=None):
    """GenGuard neural_fn 接口。"""
    return route(intent, points)


def actions():
    _ensure()
    return list(_ACTIONS)


if __name__ == "__main__":
    import json
    rows = []
    for a in actions():
        for t in ["拟合公式", "预测未来", "反解自变量", "验证模型", "检索资料", "描述函数", "编排任务", "拒绝"]:
            d = route(t)
            if d["action"] == a:
                rows.append({"in": t, "action": d["action"], "conf": round(d["conf"], 3)})
                break
    print(json.dumps(rows, ensure_ascii=False, indent=2))

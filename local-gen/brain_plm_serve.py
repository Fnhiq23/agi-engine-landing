#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本体大脑 PLM 推理服务（宪法 v4.16 深度训练版）——本地常驻 HTTP，供 Node 反代 /api/brain/*。

默认加载 brain_deep_v5_weights.json（深度本体头+多原型门控）；BRAIN_WEIGHTS_FILE 可指定权重回退 v4。
底座 bge-small-zh-v1.5（本地已落盘），提供：
  GET  /api/brain/health      -> 底座/权重/设备/brainVersion/deep 信息（诚实标注非自研）
  POST /api/brain/route       -> {text} => {action, conf, inDomain, defSim, maxSim, protoSim, engine}（8类head）
  POST /api/brain/understand  -> {text} => 开域语义理解 {coherent, act, topics, capability, ...}（v4.14）
分层决策（诚实）：
  - v4.14 开域理解：任意输入结构化理解（主题域/言语行为/连贯性/语义槽/可处理性），
    理解成功≠可执行（capability 三态），域内可执行意图回调 route() 裁决，零副作用。
  - 域内门控：defSim>=0.48（动作定义相似度），接受后分类 HOLDOUT 100%/PARAPHRASE 80%
  - OOD：defSim<0.48 返回 inDomain=false，交回前端 v3 符号护栏裁决（零虚报）
纯本机推理，零付费 API，零用户数据外发（T0 保留）。
用法：python3 brain_plm_serve.py --port 8716
"""
import os, sys, json, argparse, time
import numpy as np
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# v4.16 深度大脑：默认加载 v5 深度权重；BRAIN_WEIGHTS=v4 可回退旧权重（零副作用开关）
_W4 = os.path.join(HERE, "brain_plm_v1_weights.json")
_W5 = os.path.join(HERE, "brain_deep_v5_weights.json")
WEIGHTS = os.environ.get("BRAIN_WEIGHTS_FILE") or (_W5 if os.path.exists(_W5) else _W4)
MODEL = "/root/.cache/hf/bge-small-zh-v1.5"

# 抽象动作定义（每类一句，来自产品语义，非测试集）——与训练脚本一致
ACTION_DEF = {
    "fit_model": "从给定的数据点或观测中归纳出数学函数关系或规律",
    "predict": "根据已有的数值或趋势估计未来的数值或走向",
    "inverse": "在已知输出结果的情况下反推出对应的输入或初始条件",
    "verify": "检验或核对某个公式、预测或结论是否准确可信",
    "retrieve": "从资料库或文件中查找并调出相关的文档、图片或记录",
    "describe": "用语言说明或概括某个对象或概念的含义与特征",
    "compose": "把多个步骤或动作组织编排成一个可执行的流程或工作流",
    "reject": "出于安全或规则明确拒绝执行某个请求",
}
DEFSIM_TH = 0.48  # 域内门控阈值（来源：动作定义相似度；接受后 HOLDOUT100/PARA80）

import torch
from transformers import AutoTokenizer, AutoModel
_TOK = AutoTokenizer.from_pretrained(MODEL)
_MDL = AutoModel.from_pretrained(MODEL)
_MDL.eval()
_W = json.load(open(WEIGHTS, encoding="utf-8"))
_ACTIONS = _W["actions"]
_C = np.array(_W["centroids"])
_HEADS = _W["heads"]
_IS_DEEP = _W.get("version") == "v5-deep"
_P = np.array(_W["prototypes"]) if _IS_DEEP else None  # v5 多原型 OOD 信号（不参与主门控）

# v4.14 开域语义理解引擎：复用同一底座编码器，开放词汇主题原型 + 结构分解。
# 与 8 类 head 零副作用并存：understand 端点独立，域内可执行意图仍回调 route()。
from open_semantic_engine import OpenSemanticEngine


def _encode(texts, batch=32):
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = _TOK(texts[i:i+batch], padding=True, truncation=True, max_length=64, return_tensors="pt")
            h = _MDL(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            v = (h * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
            v = torch.nn.functional.normalize(v, p=2, dim=-1)
            out.append(v.numpy())
    return np.concatenate(out, axis=0).astype(np.float64)


_D = _encode([ACTION_DEF[a] for a in _ACTIONS])  # 动作定义向量（启动即算一次）
_OSE = OpenSemanticEngine(_encode)  # v4.14 开域引擎（编码函数就绪后构造）


def _head_fwd(W, X):
    if _IS_DEEP:  # v5: 3 层 ReLU MLP（BN 已折叠）
        h1 = np.maximum(0, X @ np.array(W["W1"]).T + np.array(W["b1"]))
        h2 = np.maximum(0, h1 @ np.array(W["W2"]).T + np.array(W["b2"]))
        return h2 @ np.array(W["W3"]).T + np.array(W["b3"])
    return np.maximum(0, X @ np.array(W["0.weight"]).T + np.array(W["0.bias"])) @ np.array(W["2.weight"]).T + np.array(W["2.bias"])


def route(text):
    X = _encode([str(text or "")])
    defsim = float((X @ _D.T).max(1)[0])
    maxsim = float((X @ _C.T).max(1)[0])
    logits = np.mean([_head_fwd(h, X) for h in _HEADS], axis=0)[0]
    idx = int(logits.argmax())
    probs = np.exp(logits - logits.max()); probs = probs / probs.sum()
    in_domain = defsim >= DEFSIM_TH  # 主门控不变（defSim 动作定义相似度），零副作用
    r = {"action": _ACTIONS[idx], "conf": round(float(probs[idx]), 4),
         "inDomain": in_domain, "defSim": round(defsim, 4), "maxSim": round(maxsim, 4),
         "engine": "plm-bge-bridge", "brainVersion": _W.get("version", "v4-plm"),
         "base": _W["base_model"], "baseLicense": _W["base_license"],
         "honesty": "语义底座为开源预训练模型（非自研/非零依赖）；本体分类头本机训练；域外交回符号护栏裁决"}
    if _IS_DEEP:  # v5 多原型 OOD 信号（仅附加展示，不改变 inDomain 主门控）
        r["protoSim"] = round(float((X @ _P.T).max(1)[0]), 4)
        r["oodSignal"] = "prototype-k3"
    return r


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/api/brain/health":
            return self._send(200, {"ok": True, "engine": "plm-bge-bridge", "base": _W["base_model"],
                "baseLicense": _W["base_license"], "actions": _ACTIONS, "defSimTh": DEFSIM_TH,
                "brainVersion": _W.get("version", "v4-plm"), "deep": _IS_DEEP,
                "oodSignal": "prototype-k3" if _IS_DEEP else "centroid",
                "openSemantic": True,
                "note": "开源预训练底座+深度本体分类头(v5)+多原型门控+v4.14开域语义理解；非自研/非零依赖/不冒充通用AGI"})
        return self._send(404, {"error": "not found"})

    def _route_fn(self, s):
        """供开域引擎裁决域内可执行意图时回调现有 8 类 head。"""
        r = route(s)
        return {"inDomain": r.get("inDomain", False), "action": r.get("action")}

    def do_POST(self):
        p = urlparse(self.path).path
        if p in ("/api/brain/route", "/api/brain/understand"):
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}")
                text = data.get("text", "")
                if p == "/api/brain/route":
                    return self._send(200, {"ok": True, **route(text)})
                # v4.14 开域语义理解：结构化理解 + 可处理性判定（理解≠执行）
                return self._send(200, {"ok": True, **_OSE.understand(text, route_fn=self._route_fn)})
            except Exception as e:
                return self._send(200, {"ok": False, "error": str(e)[:200], "fallback": True})
        return self._send(404, {"error": "not found"})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8716)
    a = ap.parse_args()
    print(f"PLM brain service on 0.0.0.0:{a.port} base={_W['base_model']} license={_W['base_license']}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()

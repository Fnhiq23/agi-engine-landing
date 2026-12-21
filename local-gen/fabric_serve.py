#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经织物统一编排引擎（Neural Fabric Orchestrator）· 宪法 v4.17。

第一性原理（见 internal/reports/NF-FIRST-PRINCIPLES-2026-12-21.md）：
  本体大脑（外部底座 bge + 本机头）、生成底座（Qwen）、算力池（zk/PoW 节点）、
  符号护栏（前端确定性）——四类是异质计算节点。本引擎把它们抽象为同构"神经元"，
  用一张确定性计算图编排：任务进来先理解 → 匹配最优神经元组合 → 调用 → 聚合 →
  全链路诚实标注来源。这是【工程编排调度】，不是生物神经网络/分布式反向传播/意识/AGI。

零新增依赖：Python 标准库 HTTP 客户端，编排层自身不加载任何底座，
通过 HTTP 调用已运行的神经元服务（PLM 8716 / LLM 8717 / zk 经 Node）。
零副作用：不改任何既有服务，前端原链路保留为降级。

端点：
  GET  /api/fabric/health          -> 全网神经元健康 + 注册表
  GET  /api/fabric/neurons         -> 神经元清单（能力/端点/来源/诚实标注）
  POST /api/fabric/route           -> {text} => 选路决策（选哪些神经元，为什么不选其他）
  POST /api/fabric/serve           -> {module, task, text} => 统一服务（理解→选路→调用→聚合）
  POST /api/fabric/prefetch        -> {module} => 提前预热（探活+缓存友好提示）

用法：python3 fabric_serve.py --port 8718
"""
import os, sys, json, time, argparse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
PLM_URL = os.environ.get("PLM_BRAIN_URL", "http://127.0.0.1:8716")
LLM_URL = os.environ.get("LLM_CHAT_URL", "http://127.0.0.1:8717")
ZK_URL = os.environ.get("FABRIC_ZK_URL", "http://127.0.0.1:3000")  # Node 自托管（zk 端点）

# ---- 神经元注册表（同构抽象：能力标签 + 端点 + 来源 + 诚实标注）----
NEURONS = [
    {"id": "semantic", "name": "语义路由神经元", "kind": "foundation-adapter",
     "capabilities": ["route", "understand", "topic", "act", "ood"],
     "endpoint": PLM_URL + "/api/brain/route", "health": PLM_URL + "/api/brain/health",
     "source": "BAAI/bge-small-zh-v1.5", "license": "Apache-2.0", "selfDeveloped": False,
     "honesty": "开源预训练底座 + 本机训练路由头；非自研/非意识"},
    {"id": "generative", "name": "生成神经元", "kind": "foundation",
     "capabilities": ["generate", "chat", "qa", "explain", "creative"],
     "endpoint": LLM_URL + "/api/llm/chat", "health": LLM_URL + "/api/llm/health",
     "source": "Qwen/Qwen2.5-1.5B-Instruct-GGUF Q4_K_M", "license": "Apache-2.0", "selfDeveloped": False,
     "honesty": "1.5B 开源小模型本地推理；可能幻觉/知识有截止；非 GPT-4 级/非自研"},
    {"id": "compute", "name": "算力池神经元", "kind": "compute-pool",
     "capabilities": ["compute", "verify", "proof", "contribute"],
     "endpoint": ZK_URL + "/api/infer/zk/policy", "health": ZK_URL + "/api/health",
     "source": "本机/PoW+Groth16 可验证推理网络", "license": "平台内积分（非代币）", "selfDeveloped": True,
     "honesty": "微型确定性网络(8-6-4)+zk 验签的可验证算力贡献；非大模型推理/非分布式训练"},
    {"id": "symbolic", "name": "符号护栏神经元", "kind": "deterministic-local",
     "capabilities": ["guard", "fallback", "generalization", "safety"],
     "endpoint": "frontend-local://v3-guard", "health": None,
     "source": "前端本机确定性规则", "license": "项目自有", "selfDeveloped": True,
     "honesty": "确定性图算法+规则调度；非深度学习/非意识（仅声明，运行在前端）"},
]
NEURON_BY_ID = {n["id"]: n for n in NEURONS}

# ---- 任务→神经元选路规则（确定性计算图的边）----
# 每条规则：关键词命中 → 神经元序列（按顺序调用，后者可消费前者输出）
ROUTE_RULES = [
    ("compute", ["算力", "贡献", "证明", "zk", "proof", "挑战", "挖", "calculate proof", "contribute compute"], ["compute"]),
    ("guard", ["护栏", "安全", "越权", "敏感", "拒绝", "guard", "safety", "审计"], ["symbolic"]),
    ("understand", ["理解", "分类", "意图", "路由", "是不是", "属于哪类", "understand", "classify"], ["semantic"]),
    ("generate", ["写", "创作", "故事", "诗", "翻译", "解释", "为什么", "生成", "write", "story", "explain", "translate"], ["semantic", "generative"]),
    ("qa", ["问答", "问题", "是什么", "怎么", "多少", "qa", "what", "how", "why"], ["semantic", "generative"]),
    ("predict", ["预测", "预估", "趋势", "未来", "拟合", "反推", "预测", "predict", "forecast"], ["semantic"]),
]
DEFAULT_ROUTE = ["semantic", "generative"]  # 未知任务：先理解再生成（诚实兜底）

# 前端模块 → 默认神经元偏好（提前服务：模块声明自己倾向的能力）
MODULE_PREF = {
    "autopilot": ["semantic", "symbolic"],
    "chat": ["semantic", "generative"],
    "memory": ["semantic"],
    "grid": ["compute"],
    "theater": ["generative"],
    "knowledge": ["semantic", "generative"],
    "govern": ["symbolic"],
    "zkml": ["compute"],
}


def _http(url, payload=None, timeout=25):
    """最小 HTTP 客户端：POST 传 dict→JSON，GET 传 None。返回 (status, dict)。"""
    try:
        if payload is None:
            req = urllib.request.Request(url, headers={"User-Agent": "neural-fabric/1"})
        else:
            data = json.dumps(payload, ensure_ascii=False).encode()
            req = urllib.request.Request(url, data=data,
                                         headers={"Content-Type": "application/json", "User-Agent": "neural-fabric/1"},
                                         method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode("utf-8", "ignore"))
        except Exception: return e.code, {"error": "http_error", "code": e.code}
    except Exception as e:
        return 0, {"error": "unavailable", "detail": str(e)[:160]}


def probe_neurons():
    """探活所有可远程探活的神经元，返回带状态与延迟的注册表。"""
    out = []
    for n in NEURONS:
        item = {k: n[k] for k in ("id", "name", "kind", "capabilities", "source", "license",
                                  "selfDeveloped", "honesty")}
        if n["health"]:
            t0 = time.time()
            st, body = _http(n["health"], timeout=4)
            item["status"] = "online" if st == 200 else "offline"
            item["latencyMs"] = int((time.time() - t0) * 1000)
            item["healthDetail"] = body if st == 200 else {"error": body.get("error", "unavailable")}
        else:
            item["status"] = "local-only"  # 符号护栏在前端，后端无法探活
            item["latencyMs"] = 0
        out.append(item)
    return out


def select_route(text, module=None):
    """确定性选路：关键词规则命中 → 神经元序列；模块偏好作为提前预热提示。"""
    t = (text or "").lower()
    for label, kws, seq in ROUTE_RULES:
        if any(k.lower() in t for k in kws):
            pref = MODULE_PREF.get(module, [])
            return {"route": seq, "matched": label,
                    "reason": "关键词命中 '%s' 规则" % label,
                    "modulePrefetch": pref,
                    "note": "确定性计算图选路，非智能涌现"}
    return {"route": DEFAULT_ROUTE, "matched": "default",
            "reason": "未命中专门规则，走理解→生成兜底",
            "modulePrefetch": MODULE_PREF.get(module, []),
            "note": "确定性计算图选路，非智能涌现"}


def call_neuron(nid, text, extra=None):
    """调用单个神经元，返回带来源标注的结果。"""
    n = NEURON_BY_ID.get(nid)
    if not n:
        return {"neuron": nid, "ok": False, "error": "unknown_neuron"}
    if n["kind"] == "deterministic-local":
        return {"neuron": nid, "ok": False, "deferred": True,
                "note": "符号护栏运行在前端本机，后端仅声明不代执行"}
    if nid == "compute":
        st, body = _http(ZK_URL + "/api/infer/zk/policy", timeout=5)
        return {"neuron": nid, "ok": st == 200, "status": st, "data": body,
                "source": n["source"], "license": n["license"], "selfDeveloped": n["selfDeveloped"],
                "honesty": n["honesty"]}
    if nid == "semantic":
        # 先 route，若域外再补 understand（结构化理解），都真实记录
        st, body = _http(PLM_URL + "/api/brain/route", {"text": text}, timeout=15)
        res = {"neuron": nid, "ok": st == 200, "status": st, "route": body,
               "source": n["source"], "license": n["license"], "selfDeveloped": n["selfDeveloped"],
               "honesty": n["honesty"]}
        if st == 200 and not body.get("inDomain", True):
            st2, body2 = _http(PLM_URL + "/api/brain/understand", {"text": text}, timeout=15)
            res["understand"] = body2
        return res
    if nid == "generative":
        messages = (extra or {}).get("messages") or [{"role": "user", "content": text}]
        st, body = _http(LLM_URL + "/api/llm/chat", {"messages": messages}, timeout=40)
        return {"neuron": nid, "ok": st == 200, "status": st, "chat": body,
                "source": n["source"], "license": n["license"], "selfDeveloped": n["selfDeveloped"],
                "honesty": n["honesty"]}
    return {"neuron": nid, "ok": False, "error": "unhandled"}


def serve(module, task, text, messages=None):
    """统一服务：理解→选路→调用神经元→聚合成诚实结果。"""
    t0 = time.time()
    sel = select_route(task or text, module)
    calls = []
    for nid in sel["route"]:
        calls.append(call_neuron(nid, task or text, {"messages": messages}))
    # 聚合：取生成神经元的文本作为 answer（若有且成功）
    answer = None
    for c in calls:
        if c["neuron"] == "generative" and c.get("ok") and isinstance(c.get("chat"), dict):
            answer = c["chat"].get("content")
            break
    # 全链路来源标注（诚实：逐个神经元列出来源）
    provenance = [{"neuron": c["neuron"], "source": c.get("source", "frontend-local"),
                   "license": c.get("license", "-"), "selfDeveloped": c.get("selfDeveloped", True),
                   "ok": c.get("ok", False), "deferred": c.get("deferred", False)} for c in calls]
    return {
        "ok": True, "engine": "neural-fabric/1", "constitution": "v4.17",
        "module": module, "task": task, "route": sel,
        "answer": answer, "neurons": calls, "provenance": provenance,
        "honesty": "确定性计算图编排（非意识/非AGI/非分布式训练）；每个神经元标注开源来源与本地推理；生成内容可能幻觉须核实",
        "latencyMs": int((time.time() - t0) * 1000),
    }


class H(__import__("http.server", fromlist=["BaseHTTPRequestHandler"]).BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        from urllib.parse import urlparse
        p = urlparse(self.path).path
        if p == "/api/fabric/health":
            neurons = probe_neurons()
            online = sum(1 for n in neurons if n["status"] == "online")
            return self._send(200, {"ok": True, "engine": "neural-fabric/1", "constitution": "v4.17",
                "topology": "deterministic-computation-graph", "neurons": neurons,
                "summary": {"total": len(neurons), "online": online,
                            "localOnly": sum(1 for n in neurons if n["status"] == "local-only")},
                "honesty": "编排调度，非意识/非AGI；底座外部开源、本地推理"})
        if p == "/api/fabric/neurons":
            return self._send(200, {"ok": True, "neurons": NEURONS,
                "edges": [{"rule": r[0], "keywords": r[1], "route": r[2]} for r in ROUTE_RULES],
                "modulePrefetch": MODULE_PREF})
        return self._send(404, {"error": "not_found", "path": p})

    def do_POST(self):
        from urllib.parse import urlparse
        p = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length", 0))
            d = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._send(400, {"error": "bad_request"})
        if p == "/api/fabric/route":
            return self._send(200, {"ok": True, **select_route(d.get("text", ""), d.get("module"))})
        if p == "/api/fabric/serve":
            return self._send(200, serve(d.get("module", "chat"), d.get("task", ""),
                                         d.get("text", ""), d.get("messages")))
        if p == "/api/fabric/prefetch":
            module = d.get("module", "chat")
            pref = MODULE_PREF.get(module, [])
            # 提前预热：探活偏好神经元（真实 ping，给出就绪状态）
            status = []
            for nid in pref:
                nn = NEURON_BY_ID.get(nid)
                if nn and nn["health"]:
                    st, _ = _http(nn["health"], timeout=4)
                    status.append({"neuron": nid, "ready": st == 200})
                else:
                    status.append({"neuron": nid, "ready": True, "local": True})
            return self._send(200, {"ok": True, "engine": "neural-fabric/1", "module": module,
                "prefetch": pref, "readiness": status,
                "note": "提前预热仅探活就绪状态，不预判用户意图（诚实）"})
        return self._send(404, {"error": "not_found", "path": p})


if __name__ == "__main__":
    from http.server import ThreadingHTTPServer
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8718)
    a = ap.parse_args()
    print(f"neural-fabric orchestrator on 0.0.0.0:{a.port} PLM={PLM_URL} LLM={LLM_URL} ZK={ZK_URL}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()

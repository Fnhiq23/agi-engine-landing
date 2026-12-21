#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""神经织物统一编排引擎（Neural Fabric Orchestrator）· 宪法 v4.29 算力闭环版（基线 v4.18 集群效应；v4.27 选路修复；v4.28 语义选路）。

v4.29 L3 算力神经元真实闭环（承神经织物报告 L3 局限）：
  compute 神经元从"只探 live policy + 签发通用 challenge"升级为签发挑战后用其 seed/inputText
  在后端真实复算 8-6-4 微型网络前向（逐字对齐 zkDerive + zkinfer.circom），得出与前端 proof
  公共输出一致的 logits/label + SHA-256 承诺 + 任务绑定，纳入 serve 集成的 computeInference。
  诚实边界：服务端复算的确定性微型网络推理（PoI 语义），非大模型/非 Groth16 proof（前端生成）/非分布式训练。
  零副作用：既有字段（policy/challenge/source/honesty）全保留，仅追加 inference；复算失败降级标注。

第一性原理（见 internal/reports/NF-FIRST-PRINCIPLES-2026-12-21.md）：
  本体大脑（外部底座 bge + 本机头）、生成底座（Qwen）、算力池（zk/PoW 节点）、
  符号护栏（前端确定性）——四类是异质计算节点。本引擎把它们抽象为同构"神经元"，
  用一张确定性计算图编排：任务进来先理解 → 健康感知选路 → 并行扇出调用 →
  结果集成 → 全链路诚实标注来源。这是【工程编排调度】，不是生物神经网络/
  分布式反向传播训练/意识/AGI。

v4.18 集群效应升级（相对 v4.17）：
  1. 并行 fan-out/fan-in：选路中的多个神经元改 ThreadPoolExecutor 并行调用，
     降低串行延迟（真实 1+1>2 的吞吐，非虚构）。
  2. 健康感知路由：探针结果 TTL 缓存，离线神经元从选路剔除并标记降级。
  3. 结果集成：多神经元结果聚合（生成答案 + 语义路由 + 算力证明 + 护栏），
     附 orchestration 元信息（并行度/健康过滤/集成策略）。
  4. 集群可观测：/api/fabric/cluster 暴露拓扑、实例、并行度、协同统计（内存态）。
  5. 算力神经元真实闭环：compute 从"只探活 policy"升级为签发真实 zk 挑战
     （调用 Node /api/infer/zk/challenge），让算力节点真正参与协同。
  6. 多实例冗余架构：NEURONS 支持 instances 列表（当前部署单实例，架构预留冗余），
     诚实标注"同机多神经元并行集群，非分布式多机集群"。

零新增依赖：Python 标准库（concurrent.futures/urllib/http.server），编排层自身不加载
任何底座，通过 HTTP 调用已运行的神经元服务（PLM 8716 / LLM 8717 / zk 经 Node 3000）。
零副作用：不改任何既有服务，前端原链路保留为降级；v4.17 全部端点签名兼容。

端点：
  GET  /api/fabric/health          -> 全网神经元健康 + 注册表
  GET  /api/fabric/neurons         -> 神经元清单（能力/端点/来源/诚实标注）
  GET  /api/fabric/cluster         -> 【新】集群可观测：拓扑/实例/并行度/协同统计
  POST /api/fabric/route           -> {text} => 选路决策（健康感知，含剔除/降级）
  POST /api/fabric/serve           -> {module,task,text} => 并行统一服务 + 结果集成
  POST /api/fabric/prefetch        -> {module} => 提前预热（探活+缓存友好提示）

用法：python3 fabric_serve.py --port 8718
"""
import os, sys, json, time, argparse, threading, hashlib, math, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
PLM_URL = os.environ.get("PLM_BRAIN_URL", "http://127.0.0.1:8716")
LLM_URL = os.environ.get("LLM_CHAT_URL", "http://127.0.0.1:8717")
ZK_URL = os.environ.get("FABRIC_ZK_URL", "http://127.0.0.1:3000")  # Node 自托管（zk 端点）
HEALTH_TTL = float(os.environ.get("FABRIC_HEALTH_TTL", "8"))  # 健康缓存秒数

# ---- 神经元注册表（同构抽象：能力标签 + 端点 + 来源 + 诚实标注 + 多实例冗余）----
# instances: 同能力多节点（冗余/负载）；当前部署单实例，架构预留多机扩展。
NEURONS = [
    {"id": "semantic", "name": "语义路由神经元", "kind": "foundation-adapter",
     "capabilities": ["route", "understand", "topic", "act", "ood"],
     "endpoint": PLM_URL + "/api/brain/route", "health": PLM_URL + "/api/brain/health",
     "instances": [PLM_URL],
     "source": "BAAI/bge-small-zh-v1.5", "license": "Apache-2.0", "selfDeveloped": False,
     "honesty": "开源预训练底座 + 本机训练路由头；非自研/非意识"},
    {"id": "generative", "name": "生成神经元", "kind": "foundation",
     "capabilities": ["generate", "chat", "qa", "explain", "creative"],
     "endpoint": LLM_URL + "/api/llm/chat", "health": LLM_URL + "/api/llm/health",
     "instances": [LLM_URL],
     "source": "Qwen/Qwen2.5-1.5B-Instruct-GGUF Q4_K_M", "license": "Apache-2.0", "selfDeveloped": False,
     "honesty": "1.5B 开源小模型本地推理；可能幻觉/知识有截止；非 GPT-4 级/非自研"},
    {"id": "compute", "name": "算力池神经元", "kind": "compute-pool",
     "capabilities": ["compute", "verify", "proof", "contribute"],
     "endpoint": ZK_URL + "/api/infer/zk/policy", "health": ZK_URL + "/api/health",
     "instances": [ZK_URL],
     "source": "本机/PoW+Groth16 可验证推理网络", "license": "平台内积分（非代币）", "selfDeveloped": True,
     "honesty": "微型确定性网络(8-6-4)+zk 验签的可验证算力贡献；非大模型推理/非分布式训练"},
    {"id": "symbolic", "name": "符号护栏神经元", "kind": "deterministic-local",
     "capabilities": ["guard", "fallback", "generalization", "safety"],
     "endpoint": "frontend-local://v3-guard", "health": None,
     "instances": ["frontend-local"],
     "source": "前端本机确定性规则", "license": "项目自有", "selfDeveloped": True,
     "honesty": "确定性图算法+规则调度；非深度学习/非意识（仅声明，运行在前端）"},
]
NEURON_BY_ID = {n["id"]: n for n in NEURONS}

# ---- 任务→神经元选路规则（确定性计算图的边）----
ROUTE_RULES = [
    ("compute", ["算力", "贡献", "证明", "zk", "proof", "挑战", "挖", "calculate proof", "contribute compute"], ["compute"]),
    ("guard", ["护栏", "安全", "越权", "敏感", "拒绝", "guard", "safety", "审计"], ["symbolic"]),
    ("understand", ["理解", "分类", "意图", "路由", "是不是", "属于哪类", "understand", "classify"], ["semantic"]),
    ("generate", ["写", "创作", "故事", "诗", "翻译", "解释", "为什么", "生成", "write", "story", "explain", "translate"], ["semantic", "generative"]),
    ("qa", ["问答", "问题", "是什么", "怎么", "多少", "qa", "what", "how", "why"], ["semantic", "generative"]),
    ("predict", ["预测", "预估", "趋势", "未来", "拟合", "反推", "predict", "forecast"], ["semantic"]),
]
DEFAULT_ROUTE = ["semantic", "generative"]  # 未知任务：先理解再生成（诚实兜底）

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

# ---- v4.28 语义特征→选路确定性映射表（承 L1：把开域理解的主题/言语行为作为选路特征）----
# 诚实：这是【确定性查表】不是智能路由；输入是 v4.14 开域理解的结构化特征（capability/topic/act），
# 映射表由人定义、可审计、可复现；只在关键词规则未命中时介入，关键词命中路径完全不变（零副作用）。
SEMANTIC_CAP_MAP = {
    "incoherent": ["symbolic"],  # 无意义输入：护栏兜底，不触发生成（避免幻觉）
}
SEMANTIC_TOPIC_MAP = {
    ("executable", "math_model"): ["semantic"],                    # 本体大脑可执行：语义路由足够，无需生成
    ("executable", "info_retrieve"): ["semantic", "generative"],   # 信息检索：理解+生成
    ("understood_no_capability", "health"): ["semantic", "symbolic"],       # 高风险领域：理解+护栏，不生成避免幻觉
    ("understood_no_capability", "law"): ["semantic", "symbolic"],
    ("understood_no_capability", "life_service"): ["semantic", "symbolic"],
    ("understood_no_capability", "file_ops"): ["symbolic"],                 # 文件操作无能力：护栏
    ("understood_no_capability", "coding"): ["semantic", "generative"],     # 代码可生成
    ("understood_no_capability", "science"): ["semantic", "generative"],    # 科学解释可生成
    ("understood_no_capability", "chitchat"): ["generative"],               # 闲聊：生成
}
SEMANTIC_ACT_MAP = {
    "reject": ["symbolic"],  # 拒绝类言语行为：护栏
}


def semantic_route_features(text):
    """v4.28 L1：调本地开域理解（/api/brain/understand）拿语义特征；失败返回 None 降级。"""
    try:
        st, d = _http(PLM_URL + "/api/brain/understand", {"text": text}, timeout=8)
        if st != 200 or not isinstance(d, dict) or not d.get("ok"):
            return None
        return {"coherent": bool(d.get("coherent")), "capability": d.get("capability"),
                "topic": d.get("topTopic"), "act": (d.get("act") or {}).get("label"),
                "topicSim": d.get("topicSim"), "topicMargin": d.get("topicMargin")}
    except Exception:
        return None


def semantic_route_decision(feat):
    """语义特征 → 确定性选路（查表，可审计）。返回 (seq, basis) 或 (None, None) 表示未命中映射。"""
    if not feat:
        return None, None
    if not feat.get("coherent") or feat.get("capability") == "incoherent":
        return list(SEMANTIC_CAP_MAP["incoherent"]), "语义特征 incoherent→符号护栏兜底（不生成）"
    act = feat.get("act")
    if act in SEMANTIC_ACT_MAP:
        return list(SEMANTIC_ACT_MAP[act]), "言语行为 act=%s→符号护栏" % act
    key = (feat.get("capability"), feat.get("topic"))
    if key in SEMANTIC_TOPIC_MAP:
        return list(SEMANTIC_TOPIC_MAP[key]), "主题/能力 %s→语义映射" % ("/".join(str(x) for x in key))
    return None, None

# ---- 集群协同统计（内存态，进程重启归零；诚实标注非持久化）----
class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.total = 0
        self.ok = 0
        self.failed = 0
        self.latency_sum = 0.0
        self.neuron_calls = {n["id"]: 0 for n in NEURONS}
        self.max_parallel = 0

    def record(self, ok, latency, neurons, parallel):
        with self.lock:
            self.total += 1
            self.ok += 1 if ok else 0
            self.failed += 0 if ok else 1
            self.latency_sum += latency
            for nid in neurons:
                self.neuron_calls[nid] = self.neuron_calls.get(nid, 0) + 1
            self.max_parallel = max(self.max_parallel, parallel)

    def snapshot(self):
        with self.lock:
            return {
                "totalServes": self.total, "ok": self.ok, "failed": self.failed,
                "avgLatencyMs": int(self.latency_sum / self.total) if self.total else 0,
                "neuronCalls": dict(self.neuron_calls), "maxParallel": self.max_parallel,
            }

STATS = Stats()

# ---- 健康缓存（TTL，健康感知路由用；避免每次请求全量探活）----
class HealthCache:
    def __init__(self, ttl):
        self.ttl = ttl
        self.lock = threading.Lock()
        self.data = None
        self.at = 0.0

    def get(self, force=False):
        with self.lock:
            now = time.time()
            if not force and self.data is not None and (now - self.at) < self.ttl:
                return self.data
        fresh = probe_neurons()
        with self.lock:
            self.data = fresh
            self.at = time.time()
        return fresh

HEALTH = HealthCache(HEALTH_TTL)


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


# ---- v4.29 L3 算力神经元真实闭环：后端复现 zkDerive + 8-6-4 微型网络前向 ----
# 诚实：这是【确定性微型网络推理的服务端复算】（PoI 语义），逐字对齐 Node server.mjs
# 与 internal/zkml/zkinfer.circom 的算法；非大模型推理、非 Groth16 proof（proof 由前端生成）、
# 非分布式训练。目的：让 compute 神经元在 serve 链里真正执行一次可复算的算力贡献，
# 而非只探活 policy。零新增依赖（标准库 hashlib/struct）。
_ZK_N, _ZK_H, _ZK_C, _ZK_S, _ZK_BITS = 8, 6, 4, 1024, 25


def _zk_u32(x):
    return x & 0xFFFFFFFF


def _zk_imul(a, b):
    """对齐 JS Math.imul：32 位有符号乘法取低 32 位。"""
    return _zk_u32((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF))


def _ti_seed_of(s):
    """对齐 Node tiSeedOf：FNV-1a 32 位。"""
    h = 0x811C9DC5
    for ch in str(s or ""):
        h = _zk_imul(h ^ (ord(ch) & 0xFFFF), 0x01000193)
    return _zk_u32(h)


def _ti_prng(seed_int):
    """对齐 Node mulberry32 / tiPrng，返回 [0,1) 浮点序列。"""
    a = [_zk_u32(seed_int)]

    def nxt():
        a[0] = _zk_u32(a[0] + 0x6D2B79F5)
        t = _zk_imul(a[0] ^ (a[0] >> 15), 1 | a[0])
        # 对齐 mulberry32：t = (t + Math.imul(t ^ (t>>>7), 61|t)) ^ t（末步 ^t 不可省）
        t = _zk_u32(_zk_u32(t + _zk_imul(t ^ (t >> 7), 61 | t)) ^ t)
        return (_zk_u32(t ^ (t >> 14)) / 4294967296.0)
    return nxt


def _zk_input_vec(text):
    """对齐 Node zkInputVec：文本→N 维整数向量。"""
    v = [0] * _ZK_N
    s = str(text or "")
    for i, ch in enumerate(s):
        code = ord(ch) & 0xFFFF
        b = (code + _zk_imul(i + 1, 131)) % _ZK_N
        v[b] = (v[b] + (code % 251) + 1) % 997
    return [x % 61 for x in v]


def zk_derive(seed_str, input_text):
    """对齐 Node zkDerive：从 seed 派生权重矩阵 + 输入向量（电路公共输入）。"""
    rnd = _ti_prng(_ti_seed_of(seed_str))
    jsround = lambda v: int(math.floor(v + 0.5))  # 对齐 JS Math.round（.5 向上，非银行家舍入）
    W1, b1 = [], []
    for _ in range(_ZK_H):
        W1.append([jsround((rnd() * 2 - 1) * 30) for _ in range(_ZK_N)])
        b1.append(jsround((rnd() * 2 - 1) * 20))
    W2, b2 = [], []
    for _ in range(_ZK_C):
        W2.append([jsround((rnd() * 2 - 1) * 30) for _ in range(_ZK_H)])
        b2.append(jsround((rnd() * 2 - 1) * 20))
    return {"x": _zk_input_vec(input_text), "W1": W1, "b1": b1, "W2": W2, "b2": b2}


def zk_forward(d):
    """对齐 zkinfer.circom 前向：h=ReLU(b1*S+ΣW1*x)，logits=b2*S+ΣW2*h，label=argmax。"""
    x, W1, b1, W2, b2 = d["x"], d["W1"], d["b1"], d["W2"], d["b2"]
    h = []
    for j in range(_ZK_H):
        acc = b1[j] * _ZK_S
        for i in range(_ZK_N):
            acc += W1[j][i] * x[i]
        h.append(acc if acc > 0 else 0)  # ReLU(BITS=25)
    logits = []
    for k in range(_ZK_C):
        acc = b2[k] * _ZK_S
        for j in range(_ZK_H):
            acc += W2[k][j] * h[j]
        logits.append(acc)
    label = max(range(_ZK_C), key=lambda k: logits[k])
    return {"logits": logits, "label": label, "hidden": h}


def zk_commit(seed_str, input_text, fwd):
    """可验证承诺：SHA-256(seed|input|logits|label)——任何复算方可独立核对。"""
    payload = "%s|%s|%s|%d" % (seed_str, input_text,
                               ",".join(str(v) for v in fwd["logits"]), fwd["label"])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def compute_inference(seed_str, input_text, task_text):
    """compute 神经元真实推理：派生→前向→承诺→任务绑定，全确定性可复算。"""
    d = zk_derive(seed_str, input_text)
    fwd = zk_forward(d)
    commit = zk_commit(seed_str, input_text, fwd)
    task_binding = hashlib.sha256(str(task_text or "").encode("utf-8")).hexdigest()[:16]
    return {
        "circuit": "zkinfer-8-6-4", "schema": "agi-zk-inference/1",
        "inputText": input_text, "seed": seed_str,
        "logits": fwd["logits"], "label": fwd["label"], "commit": commit,
        "taskBinding": task_binding, "work": _ZK_N * _ZK_H + _ZK_H * _ZK_C,
        "verifiable": True,
        "note": "服务端复算的确定性微型网络(8-6-4)前向推理，与前端 proof 的公共输出 logits 一致；"
                "非大模型推理、非 Groth16 proof（proof 由前端生成）、非分布式训练；commit 可独立复算核对",
    }


def probe_neurons():
    """探活所有可远程探活的神经元，返回带状态与延迟的注册表。"""
    out = []
    for n in NEURONS:
        item = {k: n[k] for k in ("id", "name", "kind", "capabilities", "source", "license",
                                  "selfDeveloped", "honesty", "instances")}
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


def health_map():
    """健康缓存 → {nid: status}；local-only 视为可用。"""
    return {n["id"]: n["status"] for n in HEALTH.get()}


def select_route(text, module=None, health_aware=True, respect_pref=False, use_semantic=False):
    """健康感知选路：关键词命中 → 语义特征映射（L1） → 模块偏好约束 → 剔除离线 → 序列。

    v4.27：MODULE_PREF 经 respect_pref 在 /api/fabric/route 决策端点真正生效（autopilot 快路由）；
    serve 执行端点保持默认以保留生成能力（v4.26 异步增强依赖）。
    v4.28（承 L1）：关键词规则未命中时，若 use_semantic，调本地开域理解拿 capability/topic/act，
    经确定性映射表选择更贴切的神经元序列（如 math_model→semantic 不生成、incoherent→symbolic 护栏）；
    语义特征仅作选路特征输入，映射表可审计，失败/未命中降级原 default，零副作用。
    优先级：关键词命中路径完全不变（零副作用）→ 语义映射仅作用于关键词未命中 → MODULE_PREF 再覆盖。
    诚实标注：matched=关键词命中、decisionSource=决策来源、semanticFeature/semanticBasis=语义证据。
    """
    t = (text or "").lower()
    seq, label, reason = None, None, None
    for lbl, kws, route in ROUTE_RULES:
        if any(k.lower() in t for k in kws):
            seq, label, reason = list(route), lbl, "关键词命中 '%s' 规则" % lbl
            break
    if seq is None:
        seq, label, reason = list(DEFAULT_ROUTE), "default", "未命中专门规则，走理解→生成兜底"

    keyword_route = list(seq)          # 诚实：保留关键词命中结果，即使被偏好/语义覆盖也不抹去
    decision_source = "keyword-rule" if label != "default" else "default"
    module_pref_applied = False
    semantic_feature = None
    semantic_basis = None

    # v4.28 L1：仅当关键词未命中（default）时，用语义特征查表升级兜底；关键词命中路径零变化。
    if label == "default" and use_semantic:
        feat = semantic_route_features(text)
        semantic_feature = feat
        sseq, sbasis = semantic_route_decision(feat)
        if sseq:
            seq = sseq
            semantic_basis = sbasis
            decision_source = "semantic-feature"
            reason = "关键词未命中，语义特征选路：" + sbasis

    pref = MODULE_PREF.get(module) if module else None
    if respect_pref and pref:
        # 模块声明偏好真正约束选路：覆盖关键词/语义规则，快路由意图落地（确定性、可审计）。
        seq = list(pref)
        decision_source = "module-pref"
        module_pref_applied = True
        reason = "模块 '%s' 声明偏好 %s 覆盖关键词规则（关键词命中 %s=%s）" % (
            module, "/".join(pref), label, "/".join(keyword_route))

    hm = health_map() if health_aware else {}
    excluded = []
    if health_aware:
        kept = []
        for nid in seq:
            st = hm.get(nid, "unknown")
            if st == "offline":
                excluded.append(nid)
                continue
            kept.append(nid)
        if kept:
            seq = kept
        # 全体离线时保留原序列诚实执行（会拿到 error，由 provenance 标注）

    return {"route": seq, "matched": label, "reason": reason,
            "modulePrefetch": MODULE_PREF.get(module, []),
            "decisionSource": decision_source, "modulePrefApplied": module_pref_applied,
            "semanticFeature": semantic_feature, "semanticBasis": semantic_basis,
            "keywordRoute": keyword_route, "fixVersion": "v4.28",
            "healthAware": health_aware, "excludedOffline": excluded,
            "note": "确定性计算图选路 + 语义特征映射 + 模块偏好约束 + 健康感知剔除；非智能涌现"}


def call_neuron(nid, text, extra=None):
    """调用单个神经元，返回带来源标注的结果。"""
    n = NEURON_BY_ID.get(nid)
    if not n:
        return {"neuron": nid, "ok": False, "error": "unknown_neuron"}
    if n["kind"] == "deterministic-local":
        return {"neuron": nid, "ok": False, "deferred": True,
                "note": "符号护栏运行在前端本机，后端仅声明不代执行"}
    if nid == "compute":
        # v4.18 真实闭环：先探 policy（能力声明），再签发真实 zk 挑战（算力节点参与协同）
        st, policy = _http(ZK_URL + "/api/infer/zk/policy", timeout=5)
        challenge = None
        inference = None
        if st == 200:
            # 挑战签发端点是 POST；传空 JSON body
            st2, ch = _http(ZK_URL + "/api/infer/zk/challenge", {}, timeout=8)
            if st2 == 200 and ch.get("ok"):
                challenge = {"challengeId": ch.get("challengeId"),
                             "circuit": ch.get("circuit"),
                             "expiresAt": ch.get("expiresAt"),
                             "note": "真实挑战已签发，前端可本地生成 Groth16 proof 后提交验证"}
                # v4.29 L3 真实闭环：用挑战签发的 seed/inputText 在后端真实复算一次
                # 8-6-4 微型网络前向，得出与前端 proof 公共输出一致的 logits/label + 承诺，
                # 并绑定本次 task。compute 神经元至此真正参与一次推理协同（非只探活）。
                # 失败降级：复算异常不影响探活/签发结果，不破坏既有链路（诚实标注）。
                try:
                    inference = compute_inference(ch.get("seed"), ch.get("inputText"), text)
                except Exception as e:
                    inference = {"verifiable": False, "error": "recompute_failed",
                                 "detail": str(e)[:120],
                                 "note": "服务端复算失败；探活与签发不受影响，如实降级"}
        return {"neuron": nid, "ok": st == 200, "status": st, "policy": policy,
                "challenge": challenge, "inference": inference,
                "source": n["source"], "license": n["license"],
                "selfDeveloped": n["selfDeveloped"], "honesty": n["honesty"]}
    if nid == "semantic":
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
    """v4.18 并行统一服务：理解→健康选路→并行扇出→结果集成→诚实标注。"""
    t0 = time.time()
    sel = select_route(task or text, module, use_semantic=True)
    route = sel["route"]
    calls = []

    # 并行 fan-out：多个神经元并发调用（真实降低串行延迟）
    parallel = len(route)
    if parallel <= 1:
        for nid in route:
            calls.append(call_neuron(nid, task or text, {"messages": messages}))
    else:
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            futs = {ex.submit(call_neuron, nid, task or text, {"messages": messages}): nid for nid in route}
            for fut in as_completed(futs):
                nid = futs[fut]
                try:
                    calls.append(fut.result())
                except Exception as e:
                    calls.append({"neuron": nid, "ok": False, "error": "parallel_call_failed",
                                  "detail": str(e)[:120]})
    # 按选路顺序还原（并行完成顺序不定）
    order = {nid: i for i, nid in enumerate(route)}
    calls.sort(key=lambda c: order.get(c["neuron"], 999))

    # 结果集成（fan-in）：生成答案 + 语义路由 + 算力证明 + 护栏状态
    answer = None
    semantic_route = None
    compute_challenge = None
    compute_inf = None
    for c in calls:
        if c["neuron"] == "generative" and c.get("ok") and isinstance(c.get("chat"), dict):
            answer = c["chat"].get("content")
        if c["neuron"] == "semantic" and c.get("ok") and isinstance(c.get("route"), dict):
            semantic_route = c["route"].get("route") or c["route"].get("decision")
        if c["neuron"] == "compute" and c.get("ok"):
            compute_challenge = c.get("challenge")
            # v4.29 L3：compute 神经元真实复算的推理结果纳入集成（可验证算力贡献）
            compute_inf = c.get("inference")

    by_neuron = {c["neuron"]: c for c in calls}
    integrated = {
        "answer": answer,
        "semanticRoute": semantic_route,
        "computeChallenge": compute_challenge,
        "computeInference": compute_inf,
        "guardDeferred": bool(by_neuron.get("symbolic", {}).get("deferred")),
    }

    provenance = [{"neuron": c["neuron"], "source": c.get("source", "frontend-local"),
                   "license": c.get("license", "-"), "selfDeveloped": c.get("selfDeveloped", True),
                   "ok": c.get("ok", False), "deferred": c.get("deferred", False)} for c in calls]
    latency = int((time.time() - t0) * 1000)
    all_ok = all(c.get("ok") or c.get("deferred") for c in calls) if calls else False
    STATS.record(all_ok, latency, route, parallel)

    return {
        "ok": True, "engine": "neural-fabric/2", "constitution": "v4.18",
        "module": module, "task": task, "route": sel,
        "answer": answer, "integrated": integrated, "neurons": calls, "provenance": provenance,
        "orchestration": {
            "strategy": "parallel-fanout-fanin", "parallelism": parallel,
            "healthAware": sel["healthAware"], "excludedOffline": sel["excludedOffline"],
            "integration": "generation+semantic+compute+guard",
            "clusterScale": "single-host-multiple-neurons",
        },
        "honesty": "确定性计算图并行编排（非意识/非AGI/非分布式训练/非生物神经网络）；同机多神经元并行集群；底座开源本地推理逐神经元标注；生成内容可能幻觉须核实",
        "latencyMs": latency,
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
            return self._send(200, {"ok": True, "engine": "neural-fabric/2", "constitution": "v4.18",
                "topology": "deterministic-computation-graph", "neurons": neurons,
                "summary": {"total": len(neurons), "online": online,
                            "localOnly": sum(1 for n in neurons if n["status"] == "local-only")},
                "honesty": "编排调度，非意识/非AGI；底座外部开源、本地推理"})
        if p == "/api/fabric/neurons":
            return self._send(200, {"ok": True, "neurons": NEURONS,
                "edges": [{"rule": r[0], "keywords": r[1], "route": r[2]} for r in ROUTE_RULES],
                "modulePrefetch": MODULE_PREF})
        if p == "/api/fabric/cluster":
            neurons = HEALTH.get()
            online = sum(1 for n in neurons if n["status"] == "online")
            instances = sum(len(n.get("instances", [])) for n in NEURONS)
            return self._send(200, {
                "ok": True, "engine": "neural-fabric/2", "constitution": "v4.18",
                "cluster": {
                    "type": "single-host-heterogeneous-neuron-cluster",
                    "topology": "deterministic-computation-graph",
                    "neurons": len(NEURONS), "online": online,
                    "instances": instances,
                    "orchestration": "parallel-fanout-fanin + health-aware-routing + result-integration",
                    "neuronStatus": [{"id": n["id"], "status": n["status"],
                                      "latencyMs": n["latencyMs"], "instances": len(n.get("instances", []))}
                                     for n in neurons],
                },
                "stats": STATS.snapshot(),
                "honesty": "同机多神经元并行协同集群；非分布式多机集群/非分布式训练/非意识涌现；统计为内存态进程重启归零",
            })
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
            # v4.27：决策端点尊重模块声明偏好（MODULE_PREF 真正生效）。
            # v4.28 L1：决策端点启用语义特征选路（关键词未命中时用开域理解特征查表升级兜底）。
            return self._send(200, {"ok": True, **select_route(d.get("text", ""), d.get("module"),
                                                              respect_pref=True, use_semantic=True)})
        if p == "/api/fabric/serve":
            return self._send(200, serve(d.get("module", "chat"), d.get("task", ""),
                                         d.get("text", ""), d.get("messages")))
        if p == "/api/fabric/prefetch":
            module = d.get("module", "chat")
            pref = MODULE_PREF.get(module, [])
            status = []
            for nid in pref:
                nn = NEURON_BY_ID.get(nid)
                if nn and nn["health"]:
                    st, _ = _http(nn["health"], timeout=4)
                    status.append({"neuron": nid, "ready": st == 200})
                else:
                    status.append({"neuron": nid, "ready": True, "local": True})
            return self._send(200, {"ok": True, "engine": "neural-fabric/2", "module": module,
                "prefetch": pref, "readiness": status,
                "note": "提前预热仅探活就绪状态，不预判用户意图（诚实）"})
        return self._send(404, {"error": "not_found", "path": p})


if __name__ == "__main__":
    from http.server import ThreadingHTTPServer
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8718)
    a = ap.parse_args()
    print(f"neural-fabric/2 cluster orchestrator on 0.0.0.0:{a.port} PLM={PLM_URL} LLM={LLM_URL} ZK={ZK_URL} TTL={HEALTH_TTL}s", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4.15 开放域问答生成引擎——本地开源生成式 LLM 推理服务（宪法 v4.15 破宪入宪）。

第一性原理：通用语言能力的本质是"自回归生成模型 + 海量预训练"，不是分类器能伪装的。
v4.14 的开域理解层做"定位与结构分解"，本引擎做"真正的开放域生成问答"，二者融合。

底座：Qwen/Qwen2.5-1.5B-Instruct-GGUF (Q4_K_M)，Apache-2.0，本地 CPU 推理（llama.cpp）。
诚实边界（A4/A6，绝不冒充）：
  - 非自研：底座是阿里云开源 Qwen2.5，本项目只做本地推理封装与诚实门控；
  - 非 GPT-4 级：1.5B 小模型，能力有限，复杂推理/最新事实/精确计算会出错；
  - 可能幻觉：生成内容不保证事实正确，须由本机大脑诚实门控 + 用户判断；
  - 零付费 API / 零用户数据外发：全部本地推理，不调用任何外部服务；
  - CPU 推理：5 核 CPU，速度受限（约 5-15 tok/s），非实时。

端点：
  GET  /api/llm/health        -> 底座/许可/量化/设备/诚实标注
  POST /api/llm/chat          -> {messages, max_tokens?, temperature?, system?} => {ok, content, ...}
  POST /api/llm/chat/stream   -> [v4.19] SSE 流式：逐 delta 推送，首 token 早达（降低白屏等待）
                                 事件: data:{"delta":"..."} ... data:{"done":true,"usage":{...}}
                                 非流式端点原样保留（零副作用，失败可回退）
"""
import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

# 强制 CPU 推理（无 GPU 环境），限制线程数匹配 5 核
os.environ.setdefault("GGML_NUM_THREADS", "5")

BASE_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
LICENSE = "Apache-2.0"
QUANT = "Q4_K_M"
SOURCE = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF"

# 模型与脚本同目录（local-gen/ 或 .publish-runtime/llm/ 下均放一份/软链）
DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "qwen2.5-1.5b-instruct-q4_k_m.gguf",
)

# 身份与诚实边界 system prompt（A4 诚实 / A6 内外有别：对外不宣称通用AGI/意识）
DEFAULT_SYSTEM = (
    "你是 AGI Engine 的本地开源语言模型助手。\n"
    "诚实原则：你基于 Qwen2.5 开源模型，不是自研通用人工智能，也不是 GPT-4 级别；"
    "你的知识有截止日期，可能出错或产生幻觉，重要事实请用户自行核实。\n"
    "回答用简洁清晰的中文，先给结论再给理由，不确定时明确说不确定。\n"
    "【禁止编造】当用户询问你不可能知道的私人信息（如用户的邻居/家人/朋友的具体信息、"
    "未提供的姓名/数字）、实时数据（如今天的股价/指数/天气/比分）、或其它你无法确定"
    "的具体事实时，必须直接说'我不知道'或'无法获取，请提供信息来源'，绝不编造具体名字、"
    "数字或细节。宁可回答不知道，也不要杜撰一个看似合理的答案。"
)

_llm = None
_start_ts = time.time()


def load_model(path, n_ctx=2048, n_threads=5):
    global _llm
    if not os.path.exists(path):
        raise FileNotFoundError("GGUF model not found: " + path)
    from llama_cpp import Llama
    _llm = Llama(
        model_path=path,
        n_ctx=n_ctx,
        n_threads=n_threads,
        n_gpu_layers=0,          # 纯 CPU
        verbose=False,
        use_mlock=False,         # 避免锁内存影响其它进程
        f16_kv=True,
    )
    return _llm


def chat(messages, max_tokens=512, temperature=0.7, system=None):
    if _llm is None:
        raise RuntimeError("model not loaded")
    sys_msg = system or DEFAULT_SYSTEM
    msgs = [{"role": "system", "content": sys_msg}]
    for m in messages:
        role = m.get("role", "user")
        content = str(m.get("content", ""))
        if role not in ("user", "assistant"):
            continue
        msgs.append({"role": role, "content": content})
    out = _llm.create_chat_completion(
        messages=msgs,
        max_tokens=int(max_tokens),
        temperature=float(temperature),
        top_p=0.9,
        repeat_penalty=1.08,
        stop=["<|im_end|>", "<|endoftext|>"],
    )
    content = ""
    try:
        content = out["choices"][0]["message"]["content"] or ""
    except Exception:
        pass
    usage = {}
    try:
        usage = {
            "prompt_tokens": out["usage"]["prompt_tokens"],
            "completion_tokens": out["usage"]["completion_tokens"],
        }
    except Exception:
        pass
    return content.strip(), usage


def chat_stream(messages, max_tokens=512, temperature=0.7, system=None):
    """[v4.19] 流式生成：yield 每个 delta 文本片段；末段 yield usage 元信息。
    底层 llama.cpp create_chat_completion(stream=True) 返回 generator，
    每项 chunk.choices[0].delta.content 为增量 token。诚实标注与非流式一致。"""
    if _llm is None:
        raise RuntimeError("model not loaded")
    sys_msg = system or DEFAULT_SYSTEM
    msgs = [{"role": "system", "content": sys_msg}]
    for m in messages:
        role = m.get("role", "user")
        content = str(m.get("content", ""))
        if role not in ("user", "assistant"):
            continue
        msgs.append({"role": role, "content": content})
    stream = _llm.create_chat_completion(
        messages=msgs,
        max_tokens=int(max_tokens),
        temperature=float(temperature),
        top_p=0.9,
        repeat_penalty=1.08,
        stop=["<|im_end|>", "<|endoftext|>"],
        stream=True,
    )
    usage = {}
    last_chunk = None
    for chunk in stream:
        last_chunk = chunk
        try:
            delta = chunk["choices"][0]["delta"].get("content") or ""
        except Exception:
            delta = ""
        if delta:
            yield {"delta": delta}
    # 末段：usage（llama.cpp 流式最后一chunk常带 usage）
    try:
        if last_chunk and last_chunk.get("usage"):
            usage = {"prompt_tokens": last_chunk["usage"]["prompt_tokens"],
                     "completion_tokens": last_chunk["usage"]["completion_tokens"]}
    except Exception:
        pass
    yield {"done": True, "usage": usage, "baseModel": BASE_MODEL, "license": LICENSE,
           "quant": QUANT, "selfDeveloped": False, "capabilityLevel": "small-1.5b-not-gpt4",
           "honesty": "开源底座本地推理，非自研/非GPT-4级/可能幻觉；重要事实请核实"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.end_headers()
        self.wfile.write(body)

    def _send_sse(self, gen):
        """[v4.19] 以 text/event-stream 推送生成器产出的 dict 事件。"""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")  # 生成完即关，确保上游 fetch reader 收 done
        self.send_header("X-Accel-Buffering", "no")  # 禁反代缓冲，确保实时
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            for ev in gen:
                line = "data:" + json.dumps(ev, ensure_ascii=False) + "\n\n"
                self.wfile.write(line.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # 客户端断开（用户停止生成）——正常
        except Exception as e:
            try:
                self.wfile.write(("data:" + json.dumps({"error": str(e)[:200], "done": True}, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()
            except Exception:
                pass

    def log_message(self, fmt, *args):
        pass  # 静默日志

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/api/llm/health":
            return self._send(200, {
                "ok": _llm is not None,
                "engine": "local-open-source-llm",
                "baseModel": BASE_MODEL,
                "license": LICENSE,
                "quant": QUANT,
                "source": SOURCE,
                "device": "cpu",
                "selfDeveloped": False,
                "capabilityLevel": "small-1.5b-not-gpt4",
                "honesty": "开源底座本地推理，非自研/非GPT-4级/可能幻觉/零付费API/零用户数据外发",
                "uptimeSec": int(time.time() - _start_ts),
                "note": "通用语言能力来自开源预训练，本项目只做本地推理封装与诚实门控",
            })
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        p = urlparse(self.path).path
        if p == "/api/llm/chat/stream":
            if _llm is None:
                return self._send(503, {"ok": False, "error": "model-not-ready", "fallback": True})
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}")
                messages = data.get("messages", [])
                if not isinstance(messages, list) or not messages:
                    return self._send(200, {"ok": False, "error": "empty-messages"})
                max_tokens = min(int(data.get("max_tokens", 512)), 1024)
                temperature = max(0.0, min(float(data.get("temperature", 0.7)), 1.5))
                system = data.get("system")
                return self._send_sse(chat_stream(messages, max_tokens, temperature, system))
            except Exception as e:
                return self._send(200, {"ok": False, "error": str(e)[:300], "fallback": True})
        if p == "/api/llm/chat":
            if _llm is None:
                return self._send(503, {"ok": False, "error": "model-not-ready", "fallback": True})
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}")
                messages = data.get("messages", [])
                if not isinstance(messages, list) or not messages:
                    return self._send(200, {"ok": False, "error": "empty-messages"})
                max_tokens = min(int(data.get("max_tokens", 512)), 1024)
                temperature = max(0.0, min(float(data.get("temperature", 0.7)), 1.5))
                system = data.get("system")
                t0 = time.time()
                content, usage = chat(messages, max_tokens, temperature, system)
                return self._send(200, {
                    "ok": True,
                    "content": content,
                    "usage": usage,
                    "baseModel": BASE_MODEL,
                    "license": LICENSE,
                    "quant": QUANT,
                    "selfDeveloped": False,
                    "capabilityLevel": "small-1.5b-not-gpt4",
                    "honesty": "开源底座本地推理，非自研/非GPT-4级/可能幻觉；重要事实请核实",
                    "latencyMs": int((time.time() - t0) * 1000),
                })
            except Exception as e:
                return self._send(200, {"ok": False, "error": str(e)[:300], "fallback": True})
        return self._send(404, {"error": "not found"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8717)
    ap.add_argument("--model", default=DEFAULT_MODEL_PATH)
    ap.add_argument("--ctx", type=int, default=2048)
    ap.add_argument("--threads", type=int, default=5)
    args = ap.parse_args()
    print("[v4.15] loading local LLM:", args.model, flush=True)
    load_model(args.model, n_ctx=args.ctx, n_threads=args.threads)
    print("[v4.15] model loaded, listening on", args.port, flush=True)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()

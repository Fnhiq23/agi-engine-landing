#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brain_web.py 本机后台 HTTP 集成测试（v235 · UI2 打通后台）。
起真实 HTTP 服务，验证 backend_bridge.js 调用的端点：/api/health、/api/ask、/api/understand、/api/map-query、/api/maps。
纯本机回环、零外部模型、零积分。产出 eval 报告含诚实字段。"""
import os, sys, json, time, socket, subprocess, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8731
BASE = f"http://127.0.0.1:{PORT}"
REPORT = os.path.join(HERE, "output", "eval", "brain_web_integration_report.json")

results = []
def check(name, cond, detail=""):
    results.append({"name": name, "pass": bool(cond), "detail": str(detail)[:200]})

def http_get(path, timeout=20):
    try:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as he:
        # 400/404 是预期响应，按状态码解析 body
        try:
            return he.code, json.loads(he.read().decode("utf-8"))
        except Exception:
            return he.code, {}
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

def wait_port(port, tries=40):
    for _ in range(tries):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.15)
    return False

def main():
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "brain_web.py"), "--port", str(PORT)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            cwd=HERE)
    try:
        if not wait_port(PORT):
            check("服务启动", False, "端口未监听")
            return
        check("服务启动", True, BASE)

        # health
        st, h = http_get("/api/health")
        check("health 200", st == 200 and h.get("ok") is True, f"st={st}")
        check("health 能力列表", isinstance(h.get("capabilities"), list) and "ask" in h["capabilities"], h.get("capabilities"))
        check("health 本机声明", "非公网" in h.get("note", ""), h.get("note"))

        # ask (rag)
        q = urllib.parse.quote("什么是重力")
        st, a = http_get(f"/api/ask?q={q}&k=2")
        check("ask 200", st == 200 and a.get("query") == "什么是重力", f"st={st}")
        check("ask 分流 rag", a.get("route") == "rag", a.get("route"))
        check("ask 带诚实标注", bool(a.get("honesty")), str(a.get("honesty"))[:80])

        # ask 缺参 400
        st, e = http_get("/api/ask")
        check("ask 缺参 400", st == 400, f"st={st}")

        # brain status（重模块，允许降级但须 200 结构）
        st, s = http_get("/api/brain/status")
        check("brain/status 200", st == 200, f"st={st}")

        # understand
        st, u = http_get("/api/understand?q=" + urllib.parse.quote("猫") + "&k=2")
        check("understand 200", st == 200, f"st={st}")

        # map-query
        st, m = http_get("/api/map-query?q=" + urllib.parse.quote("猫") + "&k=2")
        check("map-query 200", st == 200, f"st={st}")

        # maps
        st, mp = http_get("/api/maps")
        check("maps 200", st == 200 and isinstance(mp.get("maps"), dict), f"st={st}")

        # 404
        st, nf = http_get("/api/nonexistent")
        check("未知端点 404", st == 404, f"st={st}")
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except Exception: proc.kill()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "module": "brain_web_integration", "version": "v235",
        "passed": passed, "total": len(results),
        "rate": round(passed / len(results), 4),
        "results": results,
        "honesty": [
            "本机回环 HTTP 集成测试，非公网服务、非外部模型。",
            "ask 走本机 RAG/LLM 模块，答案来自本机语料，须以溯源为准。",
            "brain/status 依赖重模块，失败降级为 ok=false 但不 500，如实标注。",
        ],
        "boundary_and_handling": [
            {"defect": "understand/map-query/maps 端点值依赖本机已落盘的索引/图片资产", "handling": "缺资产时返回 500 带 error 字段；前端桥接失败回退本体大脑，不谎称后台能力可用。"},
            {"defect": "ask 的答案来自本机语料检索/统计续写，非权威事实", "handling": "响应自带 honesty 溯源声明；前端展示时保留溯源，不冒充权威答案。"},
        ],
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if passed == len(results) else 1)

if __name__ == "__main__":
    main()

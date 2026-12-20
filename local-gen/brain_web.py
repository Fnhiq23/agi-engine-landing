#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大脑统一理解入口 · 本地可视化 Web 服务

把 brain_api 的统一理解能力（--understand）暴露成本机 HTTP 接口，
供可视化交互页调用。纯本机、零外部模型/零积分、素材留本机。

用法：
  python3.11 brain_web.py --port 8710
  浏览器打开 http://localhost:8710
"""
import os, sys, argparse, json, base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
IMG_ROOT = os.path.join(HERE, "output", "commons-images")
LOCAL_IMG = os.path.join(HERE, "output")


def img_data_uri(img_name):
    """把图片转成 data URI 供页面直接显示（仅本机素材）。"""
    for root in (IMG_ROOT, LOCAL_IMG):
        for dirpath, _, files in os.walk(root):
            if img_name in files:
                p = os.path.join(dirpath, img_name)
                try:
                    ext = os.path.splitext(img_name)[1].lower().lstrip(".") or "jpeg"
                    if ext == "jpg": ext = "jpeg"
                    with open(p, "rb") as f:
                        b64 = base64.b64encode(f.read()).decode()
                    return f"data:image/{ext};base64,{b64}"
                except Exception:
                    return None
    return None


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # v235 智能前端后台桥接：本机只读端点（承 app.html ←→ brain_web.py 打通）
        if self.path.startswith("/api/health"):
            # 轻量健康检查：不 import 重模块，只探测本机文件/端点可用性
            caps = ["easy/run", "easy/examples", "ask", "understand", "map-query", "maps", "unified-map", "route", "route/selftest", "kit/demo", "prototype", "model/info", "model/train", "generalization/audit", "charvec/info", "charvec/neighbors", "charvec/evaluate", "brain/multimodal", "brain/stat", "capability/scan", "adaptive/run", "sovereignty/get", "sovereignty/decide", "sovereignty/revoke", "sovereignty/consent", "sovereignty/audit", "sovereignty/guard", "sovereignty/download-plan", "sovereignty/undo", "sovereignty/redo"]
            self._send(200, {"ok": True, "status": "ok", "version": "v263",
                             "homepage": "brain_ui.html (v262 技术控制台，应创始人指令回退；傻瓜式界面仍在 /easy)",
                             "capabilities": caps, "at": __import__("datetime").datetime.now().isoformat(),
                             "note": "本机 brain_web.py 只读端点；非公网服务；零外部模型。"})
            return
        # v254 可复用套件在线自测：全新模型只注入 actions/rules/neural_fn 即套用同一框架
        if self.path.startswith("/api/kit/demo"):
            try:
                import genguard_kit_demo as kd
                r = kd.guard.self_test(kd.MAIN, kd.HOLDOUT, kd.OOD)
                self._send(200, {"ok": True, "engine": "genguard_kit/v257",
                                 "model": "sentiment-3class (demo new model)",
                                 "selftest": r,
                                 "note": "新模型零改框架套用；服务端实时跑；非公网；零外部模型。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v255 词表外 paraphrase 端点：暴露词形查表天花板 + 字符原型救援增益
        if self.path.startswith("/api/prototype"):
            try:
                import generalization_guard as gg
                self._send(200, {"ok": True, "engine": "char-prototype/v257",
                                 "paraphrase": gg.self_test()["paraphrase"],
                                 "note": "严格词表外(全零锚点)；服务端实时跑；自造集非开放域保证。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v257 无泄漏泛化审计端点：把"52.5%泛化"按字形泄漏程度分层，揭穿虚高
        if self.path.startswith("/api/generalization/audit"):
            try:
                from urllib.parse import urlparse, parse_qs
                import generalization_guard as gg
                import generalization_audit as ga
                q = parse_qs(urlparse(self.path).query)
                scope = (q.get("scope") or ["global"])[0]
                r = ga.audit(gg.PARAPHRASE_SET, gg.MAIN_SET, gg.reliability, gg.normalize, scope=scope)
                # details 较大，默认只回分层汇总；details=1 时全量
                if not (q.get("details") or ["0"])[0] in ("1", "true", "yes"):
                    r = dict(r); r.pop("details", None)
                self._send(200, {"ok": True, "engine": "generalization-audit/v257",
                                 "audit": r,
                                 "note": "整体52.5%含字形泄漏;干净组仅25%左右;审计只披露不提升能力。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v261 用户主权端点：权力归用户——默认安全(default-deny)，真人授权才写入，撤销前向失效
        if self.path.startswith("/api/sovereignty/"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            sub = self.path[len("/api/sovereignty/"):].split("?")[0]
            try:
                import user_sovereignty as us
                if sub == "get":
                    self._send(200, {"ok": True, "engine": "user_sovereignty/v262",
                                     "sovereignty": us.status(),
                                     "note": "权力归用户:决定权/授权权/撤销权在你;默认安全;项目只给机制与审计。"})
                elif sub == "guard":
                    action = (q.get("action") or ["model.download"])[0]
                    self._send(200, {"ok": True, "engine": "user_sovereignty/v262",
                                     "guard": us.guard(action),
                                     "note": "授权闸实时读策略,撤销后立即生效(前向失效)。"})
                elif sub == "audit":
                    limit = int((q.get("limit") or ["50"])[0])
                    self._send(200, {"ok": True, "engine": "user_sovereignty/v262",
                                     "audit": us.audit_log(limit=limit)})
                elif sub == "download-plan":
                    import model_adapters as ma
                    cap = (q.get("cap") or [None])[0]
                    self._send(200, {"ok": True, "engine": "user_sovereignty/v262",
                                     "plan": ma.download_plan(cap)})
                elif sub == "decide":
                    field = (q.get("field") or [""])[0]
                    raw = (q.get("value") or [""])[0]
                    confirm = (q.get("confirm") or ["0"])[0] in ("1", "true", "yes")
                    # 解析值：布尔/null/字符串
                    if raw.lower() in ("true", "1"): value = True
                    elif raw.lower() in ("false", "0"): value = False
                    elif raw.lower() in ("null", "none", ""): value = None
                    else:
                        try: value = int(raw)
                        except Exception: value = raw
                    note = (q.get("note") or [""])[0]
                    r = us.set_decision(field, value, human_confirmed=confirm, actor="user", note=note)
                    self._send(200, {"ok": r["ok"], "engine": "user_sovereignty/v262", "result": r,
                                     "note": "须 confirm=1 表示真人明确确认;AI/后台自调用一律拒绝。"})
                elif sub == "revoke":
                    field = (q.get("field") or [""])[0]
                    r = us.revoke(field, actor="user", note=(q.get("note") or [""])[0])
                    self._send(200, {"ok": r["ok"], "engine": "user_sovereignty/v262", "result": r,
                                     "note": "撤销后立即恢复默认安全,前向失效。"})
                elif sub == "consent":
                    text = (q.get("text") or [""])[0]
                    confirm = (q.get("confirm") or ["0"])[0] in ("1", "true", "yes")
                    r = us.give_consent(text, human_confirmed=confirm, actor="user")
                    self._send(200, {"ok": r["ok"], "engine": "user_sovereignty/v262", "result": r,
                                     "note": "须 confirm=1 表示真人明确知情同意。"})
                elif sub == "undo":
                    # v262 撤回上一步（撤销/覆盖档位/授权/同意），须真人 confirm=1
                    confirm = (q.get("confirm") or ["0"])[0] in ("1", "true", "yes")
                    r = us.undo(human_confirmed=confirm, actor="user")
                    self._send(200, {"ok": r["ok"], "engine": "user_sovereignty/v262", "result": r,
                                     "sovereignty": us.status(),
                                     "note": "撤回上一步决策变更;须 confirm=1;撤回后立即生效。"})
                elif sub == "redo":
                    # v262 重做被撤回的操作，须真人 confirm=1
                    confirm = (q.get("confirm") or ["0"])[0] in ("1", "true", "yes")
                    r = us.redo(human_confirmed=confirm, actor="user")
                    self._send(200, {"ok": r["ok"], "engine": "user_sovereignty/v262", "result": r,
                                     "sovereignty": us.status(),
                                     "note": "重做上一步撤回;须 confirm=1;立即生效。"})
                else:
                    self._send(404, {"ok": False, "error": "unknown sovereignty action"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        # v260 设备能力自适应端点：以用户设备性能决定能力上限（探测+分级+适配器检测）
        # v263 零摩擦一键端点：说一句话 → 自动探测/自动选档/内置能力默认可用 → 图片+视频
        if self.path.startswith("/api/easy/examples"):
            try:
                import easy_core as ec
                self._send(200, {"ok": True, "engine": "easy_core/v263", "examples": ec.examples()["examples"]})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/easy/run"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("text") or [""])[0].strip()
            if not text:
                self._send(400, {"ok": False, "error": "请先说一句话"})
                return
            seconds = int((q.get("seconds") or ["3"])[0])
            try:
                import easy_core as ec
                r = ec.run_easy(text, seconds=seconds)
                if r.get("ok") and r["result"].get("video"):
                    vp = r["result"]["video"].get("path") or ""
                    rel = vp[len("output/"):] if vp.startswith("output/") else vp
                    r["result"]["video"]["url"] = "/media/" + rel
                self._send(200, r)
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/capability/scan"):
            try:
                import adaptive_core as ac
                self._send(200, {"ok": True, "engine": "adaptive_core/v260",
                                 "capability": ac.capability_report(),
                                 "note": "零网络探测;L1/L2权重由用户设备自备,项目不下载;档位非能力承诺。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        # v260 设备自适应端到端：按当前设备最优适配器跑 语音文本→语义→图片→视频
        if self.path.startswith("/api/adaptive/run"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("text") or [""])[0].strip()
            if not text:
                self._send(400, {"ok": False, "error": "缺少 text"})
                return
            seconds = int((q.get("seconds") or ["4"])[0])
            try:
                import adaptive_core as ac
                r = ac.run(text, seconds=seconds)
                if r.get("video"):
                    vp = r["video"]["path"]
                    rel = vp[len("output/"):] if vp.startswith("output/") else vp
                    r["video"]["url"] = "/media/" + rel
                self._send(200, {"ok": True, "engine": "adaptive_core/v260", "result": r,
                                 "note": "按设备档位自动选最优适配器;本机L0内置模型;L1/L2用户自备权重本地推理。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        # v259 神经大脑多模态端点：语音转写文本→语义理解→图片→视频 端到端（非演示，服务端实跑）
        if self.path.startswith("/api/brain/multimodal"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("text") or [""])[0].strip()
            if not text:
                self._send(400, {"ok": False, "error": "缺少 text（语音转写后的文本）"})
                return
            with_image = (q.get("image") or ["1"])[0] not in ("0", "false", "no")
            with_video = (q.get("video") or ["1"])[0] not in ("0", "false", "no")
            seconds = int((q.get("seconds") or ["4"])[0])
            try:
                import neural_core as nc
                r = nc.run(text, with_image=with_image, with_video=with_video, video_seconds=seconds)
                # 视频给 /media/ 可访问 URL（nc 返回的是相对 HERE 的 output/... 路径）
                if r.get("video"):
                    vp = r["video"]["path"]
                    rel = vp[len("output/"):] if vp.startswith("output/") else vp
                    r["video"]["url"] = "/media/" + rel
                # 图片转 data URI 供前端直接显示；视频给可访问路径
                if r.get("image"):
                    ip = os.path.join(HERE, r["image"]["path"])
                    try:
                        import base64
                        ext = os.path.splitext(ip)[1].lstrip(".") or "png"
                        b64 = base64.b64encode(open(ip, "rb").read()).decode()
                        r["image"]["data_uri"] = f"data:image/{ext};base64,{b64}"
                    except Exception:
                        pass
                self._send(200, {"ok": True, "engine": "neural_core/v259", "result": r,
                                 "note": "语义理解(小型认知网络非AGI)+图片(程序化合成)+视频(ffmpeg编码);语音转文字由前端Web Speech API;零外部模型。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/brain/stat"):
            try:
                import neural_core as nc
                self._send(200, {"ok": True, "engine": "neural_core/v259", "stat": nc.stat()})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v258 中文字符共现向量端点：本机语料训练的共现向量可观测/可查询（非演示，从模型文件加载）
        if self.path.startswith("/api/charvec/info"):
            try:
                import char_cooccur as cc
                self._send(200, {"ok": True, "engine": "char_cooccur/v258",
                                 "model": cc.manifest(),
                                 "note": "本机kb_docs.json语料PPMI+SVD训练;共现分布非语义理解;零外部模型。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        if self.path.startswith("/api/charvec/neighbors"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            chars = (q.get("chars") or ["神经网络数据模型"])[0]
            k = int((q.get("k") or ["6"])[0])
            try:
                import char_cooccur as cc
                self._send(200, {"ok": True, "engine": "char_cooccur/v258",
                                 "neighbors": cc.neighbors(list(chars)[:16], k=k),
                                 "similarity": cc.similarity([("网络", "络"), ("神经", "经"), ("模型", "型")]),
                                 "note": "近邻=共现相似非同义;服务端从模型文件加载。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        if self.path.startswith("/api/charvec/evaluate"):
            try:
                import char_cooccur as cc
                self._send(200, {"ok": True, "engine": "char_cooccur/v258",
                                 "evaluate": cc.evaluate(cc.load()),
                                 "note": "真实相邻字对vs随机字对;共现信号证据非语义理解证据。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v256 模型可观测端点：返回当前加载模型的版本/指纹/样本数/来源（非内存现算的证据）
        if self.path.startswith("/api/model/info"):
            try:
                import generalization_guard as gg
                import prototype_model as pm
                self._send(200, {"ok": True, "engine": "prototype-model/v257",
                                 "loaded_source": gg.MODEL_SOURCE,
                                 "model": gg.MODEL_INFO,
                                 "file_exists": pm.exists(),
                                 "note": "服务端从持久化模型文件加载; 指纹校验; 非运行时现算。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v256 模型训练/热更新端点：GET data=JSON文件路径 可选注入真实标注数据重训并热更新
        # 无 data 参数则用内置主集重训。零外部模型/零网络/零积分。
        if self.path.startswith("/api/model/train"):
            try:
                from urllib.parse import urlparse, parse_qs
                import generalization_guard as gg
                import train_prototype as tp
                q = parse_qs(urlparse(self.path).query)
                data_path = (q.get("data") or [None])[0]
                source = (q.get("source") or [None])[0]
                mf, _ = tp.train(data_path=data_path, source=source)
                reloaded = gg.reload_model()
                self._send(200, {"ok": True, "engine": "prototype-model/v257",
                                 "trained": mf, "reloaded": reloaded,
                                 "loaded_source": gg.MODEL_SOURCE,
                                 "note": "落盘+回读校验+热更新; 旧模型备份.bak可回滚; 非公网。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        # v251 泛化护栏真实部署端点：神经主决策 + 词形护栏（非演示，服务端实跑）
        if self.path.startswith("/api/route/selftest"):
            try:
                import generalization_guard as gg
                self._send(200, {"ok": True, "engine": "generalization_guard/v257",
                                 "selftest": gg.self_test(),
                                 "note": "服务端实时复跑；非预置数字；零外部模型。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        if self.path.startswith("/api/route"):
            # intent 必填；points 可选（当前服务端纯文本意图路由，形状特征置零）
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            intent = (q.get("intent") or [""])[0]
            if not intent:
                self._send(400, {"ok": False, "error": "intent required"})
                return
            try:
                import generalization_guard as gg
                d = gg.reliability(intent)  # v256：决策 + 可靠性分层 + 词表外原型救援（从模型文件加载）
                self._send(200, {"ok": True, "engine": "generalization_guard/v257",
                                 "intent": intent, "decision": d,
                                 "model": {"source": gg.MODEL_SOURCE,
                                           "version": (gg.MODEL_INFO or {}).get("version"),
                                           "fingerprint": (gg.MODEL_INFO or {}).get("fingerprint")},
                                 "reliability": {"tier": d.get('tier'), "reliable": d.get('reliable'),
                                                 "evidence": d.get('evidence'),
                                                 "anchorStrong": d.get('anchorStrong'),
                                                 "anchorWeak": d.get('anchorWeak'),
                                                 "prototypeRescue": d.get('prototypeRescue'),
                                                 "prototypeSim": d.get('prototypeSim')},
                                 "note": "本机神经路由+词形护栏+可靠性分层；非公网；零外部模型。"})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        if self.path.startswith("/api/brain/status"):
            # 大脑状态汇总（import 重模块，失败降级为 available=false，不 500）
            try:
                import brain_api as ba
                st = ba.status()
                self._send(200, {"ok": True, "status": st})
            except Exception as e:
                self._send(200, {"ok": False, "error": f"{type(e).__name__}: {e}",
                                 "note": "状态汇总暂不可用，不影响 ask/understand 端点。"})
            return
        if self.path.startswith("/api/ask"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("q") or [""])[0].strip()
            k = int((q.get("k") or ["3"])[0])
            if not text:
                self._send(400, {"error": "缺少查询文本"}); return
            try:
                import brain_api as ba
                r = ba.ask(text, top_k=k)
                self._send(200, r)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/unified-map"):
            # 图文同空间统一地图数据（1471点：图片+仓库描述，含图片data URI）
            p = os.path.join(HERE, "output", "unified-map", "unified_map_data.json")
            try:
                d = json.load(open(p, encoding="utf-8"))
                self._send(200, d)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/map-query"):
            # 句级检索实时映射：输入句子→投影到共享空间→近似2D位置+最相似点
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("q") or [""])[0].strip()
            k = int((q.get("k") or ["5"])[0])
            if not text:
                self._send(400, {"error": "缺少查询文本"}); return
            try:
                import unified_map as um
                d = json.load(open(os.path.join(HERE, "output", "unified-map", "unified_map_data.json"), encoding="utf-8"))
                r = um.map_query(text, d, k)
                self._send(200, r)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return
        if self.path.startswith("/api/maps"):
            # 返回语义地图 PNG（data URI）+ 报告数据，供交互页展示整体理解空间
            sm = os.path.join(HERE, "output", "semantic-map")
            out = {"at": None, "maps": {}}
            try:
                rep = json.load(open(os.path.join(sm, "semantic_map_report.json"), encoding="utf-8"))
                out["at"] = rep.get("at")
                out["method"] = rep.get("method")
                out["honesty"] = rep.get("honesty")
                out["stats"] = {k: rep.get(k) for k in ("image_map", "word_map")}
            except Exception:
                pass
            for key, fn in (("image", "image_semantic_map.png"), ("word", "word_semantic_map.png")):
                p = os.path.join(sm, fn)
                try:
                    with open(p, "rb") as f:
                        b64 = base64.b64encode(f.read()).decode()
                    out["maps"][key] = f"data:image/png;base64,{b64}"
                except Exception:
                    out["maps"][key] = None
            self._send(200, out)
            return
        if self.path.startswith("/api/understand"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            text = (q.get("q") or [""])[0].strip()
            top_k = int((q.get("k") or ["3"])[0])
            if not text:
                self._send(400, {"error": "缺少查询文本"}); return
            try:
                import unified_understanding as uu
                r = uu.understand(text, top_k)
                # 给图片结果补上可直接显示的 data URI
                for it in r["channels"]["images"]["items"]:
                    it["data_uri"] = img_data_uri(it["img"])
                self._send(200, r)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            return
        # v259 神经大脑语音演示页
        if self.path in ("/easy", "/easy.html"):
            try:
                with open(os.path.join(HERE, "easy.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        if self.path in ("/neural_voice", "/neural_voice.html"):
            try:
                with open(os.path.join(HERE, "neural_voice.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        # v259 生成本地媒体文件（图片/视频）静态访问，限定 output 目录内
        if self.path.startswith("/media/"):
            rel = self.path[len("/media/"):].split("?")[0]
            safe = os.path.normpath(rel).lstrip("/")
            full = os.path.join(HERE, "output", safe)
            if not os.path.abspath(full).startswith(os.path.abspath(os.path.join(HERE, "output"))):
                self._send(403, {"error": "forbidden"}); return
            if not os.path.isfile(full):
                self._send(404, {"error": "not found"}); return
            ext = os.path.splitext(full)[1].lower()
            mime = {".png":"image/png", ".jpg":"image/jpeg", ".jpeg":"image/jpeg",
                    ".mp4":"video/mp4", ".json":"application/json"}.get(ext, "application/octet-stream")
            try:
                with open(full, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        if self.path in ("/map", "/unified_map.html"):
            try:
                with open(os.path.join(HERE, "unified_map.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        # 创始人指令：换回大改前的产品——默认首页恢复为 v262 技术控制台（大脑统一理解入口）
        # /console 为其别名；傻瓜式界面仍保留在 /easy，不删除、可随时访问
        if self.path in ("/console", "/brain_ui.html"):
            try:
                with open(os.path.join(HERE, "brain_ui.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        # 默认首页 = v262 技术控制台（应创始人"换回大改前的产品"指令回退）
        if self.path in ("/", "/index.html"):
            try:
                with open(os.path.join(HERE, "brain_ui.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        self._send(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        pass  # 静默日志


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8710)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"大脑可视化入口已启动：http://{a.host}:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

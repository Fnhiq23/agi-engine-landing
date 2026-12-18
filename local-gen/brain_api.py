#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
brain_api.py —— 大脑统一问答入口（接通 LLM 层 + RAG 记忆层 + v6 认知路由）

把此前分散的能力整合为一个大脑级 API ask()：
  - RAG 记忆层（memory_rag）：知识库/向量库/逐字复述/事实溯源 —— 事实型问题走这里
  - LLM 层（llm_layer）：token 级自回归续写 —— 创作/续写型问题走这里
  - v6 认知路由（neural_chain_v6）：intent/style/engine 认知决策 —— 保持既有

路由纪律（诚实）：
  - "是什么/哪条/复述/根据"等事实型 → RAG 溯源（答案锚定语料、带出处、语料外拒答）
  - "写/续写/创作/生成一段"等创作型 → LLM 层续写（词元统计，不保证事实）
  - 两者都标注能力边界，绝不把小模型续写冒充事实回答。

宪法 v4.2 TI1-TI4：全部本机组件、零外部模型/API/积分；各层报告可审计。
"""
import os
import sys
import json
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

_FACT_RE = __import__("re").compile(
    r"(是什么|什么是|哪条|哪部分|根据|依据|复述|原文|出处|规定|怎么理解|含义|定义|宪法|铁律|条款)")


def _route(text):
    """认知分流：事实型→rag，创作型→llm。"""
    return "rag" if _FACT_RE.search(text) else "llm"


def ask(text, top_k=5, max_new=60):
    """大脑统一问答：自动分流到 RAG 溯源或 LLM 续写，返回带能力标注的结果。

    创作型通道优先用规模化 LLM v2（llm_layer_v2），无 v2 权重则自动回退 v1。
    """
    route = _route(text)
    result = {"query": text, "route": route, "brain": "local-gen unified"}
    if route == "rag":
        import memory_rag as mr
        r = mr.answer(text, top_k=top_k)
        result.update({"found": r["found"], "answer": r["answer"],
                       "evidence": r["evidence"], "honesty": r["honesty"]})
    else:
        import llm_layer_v2 as ll2
        out, err, ver = ll2.generate(text, max_new=max_new)
        result.update({"found": err is None, "answer": out or "",
                       "error": err, "llm_version": ver,
                       "honesty": ("LLM层%s token级自回归续写，属词元统计，事实以溯源层为准；"
                                   "本机规模化LM定位为千万级语言统计层，规模与指标见训练报告；"
                                   "事实问题请用'为什么/是什么/根据'走溯源层" % (ver or "未训练"))})
    return result


def status():
    import memory_rag as mr, llm_layer as ll, llm_layer_v2 as ll2, compute_connector as cc
    import multimodal_brain as mb, paper_brain as pb, github_brain as gb
    import semantic_word2vec as sw, vision_understanding as vu, crossmodal_understanding as cu
    import sentence_understanding as se
    import unified_understanding as uu
    import reverse_understanding as ru
    import json as _json
    eval_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "eval", "retrieval_eval_report.json")
    eval_stat = {"available": os.path.exists(eval_path)}
    if eval_stat["available"]:
        _d = _json.load(open(eval_path, encoding="utf-8"))
        eval_stat.update({"text_to_image_recall@1": _d["text_to_image"]["recall@1"],
                          "image_to_image_recall@1": _d["image_to_image"]["recall@1"],
                          "genre_top1": _d["genre_classify"]["top1_accuracy"], "at": _d["at"]})
    return {"rag": mr.stat(), "llm_v1": ll.stat(), "llm_v2": ll2.stat(),
            "compute_connector": cc.stat(), "multimodal": mb.stat(),
            "paper": pb.stat(), "github": gb.stat(),
            "semantic_understanding": sw.stat(),
            "vision_understanding": vu.stat(),
            "crossmodal_understanding": cu.stat(),
            "sentence_understanding": se.stat(),
            "unified_understanding": {"available": True, "entry": "--understand"},
            "reverse_understanding": {"available": True, "entry": "--understand-image"},
            "retrieval_eval": eval_stat}


def main():
    ap = argparse.ArgumentParser(description="大脑统一问答入口（LLM层+RAG记忆层）")
    ap.add_argument("text", nargs="?", help="问题或续写提示")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--max-new", type=int, default=60)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--connector", action="store_true", help="显示算力连接器扫描与合规判定")
    ap.add_argument("--image", metavar="PATH", help="用多模态大脑对一张本机图片推理题材")
    ap.add_argument("--paper", metavar="TEXT", help="用论文馆藏文本层续写（词元统计，事实以溯源层为准）")
    ap.add_argument("--paper-stat", action="store_true", help="查看论文文本层状态")
    ap.add_argument("--github", metavar="TEXT", help="用GitHub馆藏文本层续写（词元统计，事实以溯源层为准）")
    ap.add_argument("--word-near", metavar="WORD", help="语义理解：查一个词的近邻词（分布式语义向量）")
    ap.add_argument("--understand", metavar="TEXT", help="统一理解：一句话同时返回相关仓库+相关图片（语义检索+以文搜图）")
    ap.add_argument("--understand-image", metavar="PATH", help="反向理解：一张本机图片→题材识别+相似图+相关仓库")
    ap.add_argument("--semantic-search", metavar="TEXT", help="句子级语义检索：输入一句自然语言，返回最相关的真实仓库")
    ap.add_argument("--text2image", nargs="*", help="图文理解：输入词检索最相关的本机图片")
    ap.add_argument("--vision-demo", action="store_true", help="图片理解：以图搜图实测")
    a = ap.parse_args()
    if a.status:
        print(json.dumps(status(), ensure_ascii=False, indent=2)); return 0
    if a.understand:
        import unified_understanding as uu
        print(json.dumps(uu.understand(a.understand, a.top_k), ensure_ascii=False, indent=2)); return 0
    if a.understand_image:
        import reverse_understanding as ru
        print(json.dumps(ru.understand_image(a.understand_image, a.top_k), ensure_ascii=False, indent=2)); return 0
    if a.semantic_search:
        import sentence_understanding as se
        r = se.search(a.semantic_search, a.top_k)
        r["honesty"] = "句子级语义检索，基于馆藏真实仓库描述的语义向量相似度；检索到的是公开元数据条目，规模与指标见训练报告"
        print(json.dumps(r, ensure_ascii=False, indent=2)); return 0
    if a.word_near:
        import semantic_word2vec as sw
        import numpy as np
        vecs = np.load(os.path.join(sw.OUT, "vectors.npy"))
        vocab = json.load(open(os.path.join(sw.OUT, "vocab.json"), encoding="utf-8"))
        w2i = {w: i for i, w in enumerate(vocab)}
        if a.word_near not in w2i:
            print(json.dumps({"word": a.word_near, "found": False,
                              "hint": "该词不在词表（可能过低频），换一个常见词如 neural/image/learning"},
                             ensure_ascii=False, indent=2)); return 0
        norm = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
        sim = norm @ norm[w2i[a.word_near]]
        sim[w2i[a.word_near]] = -1
        inv = {v: k for k, v in w2i.items()}
        top = np.argsort(-sim)[:10]
        print(json.dumps({"word": a.word_near, "found": True,
                          "neighbors": [{"word": inv[int(t)], "cos": round(float(sim[t]), 3)} for t in top],
                          "honesty": "近邻来自本机词向量空间的共现语义相关，能力随馆藏语料与词向量质量而定"},
                         ensure_ascii=False, indent=2)); return 0
    if a.text2image:
        import crossmodal_understanding as cu
        r = cu._demo()
        out = {w: r["text_to_image"].get(w, []) for w in a.text2image}
        print(json.dumps({"query": a.text2image, "text_to_image": out,
                          "honesty": "图文对齐为线性投影共享空间+弱监督题材词，检索范围为本机素材，效果以实测为准"},
                         ensure_ascii=False, indent=2)); return 0
    if a.vision_demo:
        import vision_understanding as vu
        vu.demo(); return 0
    if a.github:
        import github_brain as gb
        out, err = gb.generate(a.github, a.max_new)
        print(json.dumps({"prompt": a.github, "output": out, "error": err,
                          "honesty": "GitHub馆藏文本层next-token续写，属词元统计，事实以溯源层为准；收录仅表示公开元数据存在；规模与指标见训练报告"},
                         ensure_ascii=False, indent=2)); return 0
    if a.paper_stat:
        import paper_brain as pb
        print(json.dumps(pb.stat(), ensure_ascii=False, indent=2)); return 0
    if a.paper:
        import paper_brain as pb
        out, err = pb.generate(a.paper, a.max_new)
        print(json.dumps({"prompt": a.paper, "output": out, "error": err,
                          "honesty": "论文馆藏文本层next-token续写，属词元统计，事实以溯源层为准；收录仅表示公开元数据存在；规模与指标见训练报告"},
                         ensure_ascii=False, indent=2)); return 0
    if a.image:
        import multimodal_brain as mb
        print(json.dumps(mb.infer(a.image), ensure_ascii=False, indent=2)); return 0
    if a.connector:
        import compute_connector as cc
        r = cc.scan()
        print(json.dumps({"local_compute": r["local_compute"],
                          "summary": r["summary"]}, ensure_ascii=False, indent=2))
        return 0
    if not a.text:
        ap.print_help(); return 0
    r = ask(a.text, a.top_k, a.max_new)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print("=== 大脑 · %s 通道 ===" % ("RAG溯源" if r["route"] == "rag" else "LLM续写"))
        print(r["answer"])
        print("\n[能力边界]", r["honesty"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

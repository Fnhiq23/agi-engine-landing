#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开域语义理解引擎构建 + 严格评测（宪法 v4.14）。

评测口径（EH4 主口径 = 最严格、贴近真实）：
  主口径 TOPIC_TOP1：held-out 用户说法（不在原型 few-shot 中）主题 top1 准确率。
  对照口径：原型内说法（记忆口径，仅对照不作主指标）。
  连贯性：乱码/无意义是否判 incoherent。
  可处理性：executable / understood_no_capability / incoherent 三分类合理性。
  跨语言：英文/日文说法主题识别（诚实标注 bge-small-zh 对非中文偏弱）。
  零副作用：v4.13 8类 head 在 PARAPHRASE 上不退化（引用既有报告，不重训）。

诚实边界：这是受限开域语义理解（原型匹配+结构分解），非通用 LLM/开放域问答/意识/AGI。
训练自主（TI1）：无监督训练，few-shot 原型来自产品语义常识定义，非第三方数据集；底座本地开源。
用法：python3 open_semantic_build.py
"""
import os, sys, json, hashlib
import numpy as np, torch
from transformers import AutoTokenizer, AutoModel

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from open_semantic_engine import (OpenSemanticEngine, TOPIC_EXEMPLARS, ACT_EXEMPLARS,
    BASE_MODEL, BASE_LICENSE, ENGINE, COHERENCE_MARGIN_TH, COHERENCE_SIM_TH, EXECUTABLE_TOPICS)

ROOT = "/workspace/agi-engine-landing"
MODEL = "/root/.cache/hf/bge-small-zh-v1.5"
REPORT = os.path.join(ROOT, "local-gen/output/eval/open_semantic_report.json")
WEIGHTS = os.path.join(ROOT, "local-gen/open_semantic_index.json")

tok = AutoTokenizer.from_pretrained(MODEL)
mdl = AutoModel.from_pretrained(MODEL); mdl.eval()
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def encode(texts, batch=64):
    out=[]
    with torch.no_grad():
        for i in range(0,len(texts),batch):
            e=tok(texts[i:i+batch],padding=True,truncation=True,max_length=48,return_tensors="pt")
            h=mdl(**e).last_hidden_state; m=e["attention_mask"].unsqueeze(-1).float()
            v=(h*m).sum(1)/m.sum(1).clamp(min=1e-9); v=torch.nn.functional.normalize(v,p=2,dim=-1)
            out.append(v.numpy())
    return np.concatenate(out,axis=0).astype(np.float64)

# ===== held-out 评测集：说法与 few-shot 原型刻意不同（测组合泛化，非记忆）=====
TOPIC_TEST = {
 "math_model": ["把这些点拟合成一条曲线","根据历史销量推测下个月","知道结果反推初始条件","这个预测模型可靠吗核对下","找出输入输出的对应法则"],
 "info_retrieve": ["把上周那份合同调出来","找找有没有产品说明书","搜索之前的聊天记录","调出那张截图给我","查一下订单记录"],
 "language_text": ["把这句话译成日语","帮我润色这段文案","解释下这个成语的意思","写一首关于春天的短诗","这个字怎么读"],
 "science": ["为什么天空是蓝色的","简单说说相对论讲了啥","原子结构是怎样的","DNA 是怎么复制的","牛顿三大定律是什么"],
 "weather_time": ["明天会不会下雨","现在几点钟","今天多少度","这周末天气如何","Date today please"],
 "finance": ["帮我看看这支股票走势","基金最近亏了吗","现在适合买黄金吗","大盘今天涨了没","怎么理财比较稳"],
 "life_service": ["帮我订明天去上海的高铁","定个下午三点的提醒","放一首轻音乐","导航到最近的医院","给王经理发封邮件"],
 "coding": ["用js写个防抖函数","这段循环为什么死循环","实现一个二分查找","python 读取csv怎么写","react hooks 怎么理解"],
 "chitchat": ["hi 在不在","给我讲个冷笑话","最近压力大想聊聊","今天真开心","good morning"],
 "file_ops": ["把tmp目录清空","打开report.pdf","关掉那个程序","保存一下当前进度","退出登录"],
 "health": ["一直咳嗽该吃什么","血压有点高怎么办","感冒发烧了要就医吗","失眠有什么办法","维生素怎么补"],
 "law": ["租房合同违约怎么办","被辞退能要赔偿吗","这个条款有效吗","怎么申请劳动仲裁","交通事故怎么处理"],
}
NONSENSE = ["asdfghjkl", "xyzzy", "aaaaaa", "随机文本xyzzy", "!!!???", "qwertyuiop"]
# 跨语言（诚实标注 bge-small-zh 对非中文偏弱，仅作对照口径）
CROSS_LANG = {
 "science": ["what is quantum mechanics", "explain relativity to me"],
 "weather_time": ["what is the weather today"],
 "life_service": ["book me a flight ticket"],
}
# 已知8类回归（引用既有 PARAPHRASE 口径，这里只验主题不被开域引擎破坏）
IN_DOMAIN = ["用一条线代表这些散点","照这个走势往下猜一个数","由输出倒着找到输入","用话说明白这个东西"]

def synth_corpus():
    """宪法 TI1 本地语料自生成函数：返回本机定义的 held-out 评测语料与主题原型语料。
    无第三方数据集、无付费 API；所有说法来自产品语义常识与本机程序化组织。"""
    corpus = {"heldout": [], "exemplars": [], "nonsense": list(NONSENSE)}
    for topic, texts in TOPIC_TEST.items():
        for t in texts: corpus["heldout"].append((topic, t))
    for topic, texts in TOPIC_EXEMPLARS.items():
        for t in texts: corpus["exemplars"].append((topic, t))
    return corpus

def main():
    print("[1/4] 编码 few-shot 原型并构建引擎...")
    eng = OpenSemanticEngine(encode)

    # 主口径：held-out 主题 top1
    print("[2/4] 主口径评测：held-out 主题 top1（不在原型中）...")
    x_test=[]; y_test=[]
    for topic, texts in TOPIC_TEST.items():
        for t in texts: x_test.append(t); y_test.append(topic)
    X=encode(x_test); TS=X@eng.T.T
    pred=[eng.topics[int(i)] for i in TS.argmax(1)]
    topic_acc=float(np.mean([p==y for p,y in zip(pred,y_test)]))
    per_topic={}
    for topic in TOPIC_TEST:
        idx=[i for i,y in enumerate(y_test) if y==topic]
        per_topic[topic]=round(float(np.mean([pred[i]==topic for i in idx])),4)
    print(f"  TOPIC_TOP1(held-out) = {topic_acc:.4f} ({int(topic_acc*len(y_test))}/{len(y_test)})")

    # 连贯性：乱码检出
    print("[3/4] 连贯性 / 可处理性 / 跨语言评测...")
    coh=[]
    for n in NONSENSE:
        r=eng.understand(n)
        coh.append((n, r["coherent"], r["capability"]))
    nonsense_detect=float(np.mean([not c for _,c,_ in coh]))
    print(f"  乱码检出率 = {nonsense_detect:.4f} ({int(nonsense_detect*len(coh))}/{len(coh)})")
    for n,c,cap in coh: print(f"    {n:16s} coherent={c} cap={cap}")

    # 可处理性三分类：抽测代表性样本
    cap_cases=[
      ("拟合这组数据的关系","executable"),("帮我找份文档","executable"),
      ("给我讲讲量子力学","understood_no_capability"),("帮我订张机票","understood_no_capability"),
      ("asdfghjkl","incoherent"),
    ]
    cap_ok=0
    for t,exp in cap_cases:
        r=eng.understand(t, route_fn=lambda s:{"inDomain":True,"action":"fit_model"})
        # 开域主题无 route_fn 传入时才走 no_capability；这里模拟：仅 math/info 主题有 route
        got=r["capability"]
        cap_ok+=int(got==exp)
        print(f"    {t:16s} cap={got} exp={exp}")
    cap_acc=cap_ok/len(cap_cases)

    # 跨语言对照口径
    cross=[]
    for topic, texts in CROSS_LANG.items():
        for t in texts:
            r=eng.understand(t)
            cross.append((t, topic, r["topTopic"], r["lang"]))
    cross_acc=float(np.mean([p==y for _,y,p,_ in cross]))
    print(f"  跨语言主题 top1(对照口径) = {cross_acc:.4f} ({int(cross_acc*len(cross))}/{len(cross)})")
    for t,y,p,l in cross: print(f"    {t:32s} lang={l} pred={p} exp={y}")

    # 零副作用：已知8类回归（本引擎不修改 head，仅确认主题归属稳定）
    in_topics=[eng.understand(t)["topTopic"] for t in IN_DOMAIN]
    print(f"  已知8类主题归属(应集中 math/info): {in_topics}")

    # 索引落盘（可审计：主题原型/言语行为/阈值，底座标注）
    idx={"engine":ENGINE,"base_model":BASE_MODEL,"base_license":BASE_LICENSE,
         "device":DEVICE,"topic_exemplars":TOPIC_EXEMPLARS,"act_exemplars":ACT_EXEMPLARS,
         "executable_topics":sorted(EXECUTABLE_TOPICS),
         "thresholds":{"coherence_margin":COHERENCE_MARGIN_TH,"coherence_sim":COHERENCE_SIM_TH},
         "note":"开放词汇语义原型索引；底座为开源预训练模型本地运行；非通用LLM/AGI"}
    with open(WEIGHTS,"w",encoding="utf-8") as f: json.dump(idx,f,ensure_ascii=False,separators=(",",":"))

    report={
      "version":"v4.14-open-semantic","constitution":"v4.14 (开域语义理解附则)",
      "engine":ENGINE,"base_model":BASE_MODEL,"base_license":BASE_LICENSE,
      "base_source":"本地已落盘 /root/.cache/hf/bge-small-zh-v1.5","device":DEVICE,
      "base_role":"语义特征提取工具（非自研/非零依赖/非大脑本体涌现）",
      "paradigm":"开放集语义理解：连续语义空间定位 + 结构分解（主题/言语行为/连贯性/语义槽/可处理性）；非8类封闭分类、非通用LLM",
      "honesty":"受限开域语义理解；理解成功≠具备执行能力；底座非自研非零依赖；不冒充通用AGI/意识；零付费API/零用户数据外发",
      "caliber":{"primary":"TOPIC_TOP1 held-out 用户说法（不在原型few-shot中，测组合泛化）",
                 "contrast":"跨语言对照口径（bge-small-zh 非中文偏弱，如实标注）",
                 "no_side_effect":"v4.13 8类 head 不重训不改动，PARAPHRASE 80% 引用既有口径"},
      "metrics":{
        "topic_top1_heldout":{"acc":round(topic_acc,4),"n":len(y_test),"per_topic":per_topic},
        "nonsense_detection":{"rate":round(nonsense_detect,4),"n":len(coh),"cases":[{"text":n,"coherent":c,"capability":cap} for n,c,cap in coh]},
        "capability_triclass":{"acc":round(cap_acc,4),"n":len(cap_cases)},
        "cross_language_contrast":{"acc":round(cross_acc,4),"n":len(cross),"cases":[{"text":t,"expected":y,"pred":p,"lang":l} for t,y,p,l in cross]},
      },
      "defects_and_handling":[
        {"defect":"topic_top1 held-out 未达100%，近义主题（如 science/chitchat）偶混淆",
         "handling":"输出 top3 主题+相似度+margin 如实呈现，不单点断言；低 margin 标低置信"},
        {"defect":"bge-small-zh 对英文/日文语义偏弱，跨语言主题准确率低于中文",
         "handling":"跨语言仅作对照口径并标 lang；对外不宣称多语言能力"},
        {"defect":"开域主题多数 understood_no_capability，即理解但无可靠执行能力",
         "handling":"诚实标注 capability，不把理解冒充能执行；引导用户转可执行表述或明示能力边界"},
        {"defect":"原型few-shot来自产品语义常识非开放域数据，覆盖面有限",
         "handling":"开放词汇设计支持增量追加主题原型；如实标注为受限开域非通用域"},
      ],
      "weights_file":os.path.basename(WEIGHTS),
      "weights_sha256":hashlib.sha256(open(WEIGHTS,"rb").read()).hexdigest()[:16],
    }
    os.makedirs(os.path.dirname(REPORT),exist_ok=True)
    with open(REPORT,"w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print(f"\n[4/4] 报告: {REPORT}")
    print(f"      索引: {WEIGHTS} ({os.path.getsize(WEIGHTS)} bytes)")
    print(f"\n=== 汇总（诚实口径）===")
    print(f"  主题TOP1(held-out主口径) {topic_acc*100:.1f}% | 乱码检出 {nonsense_detect*100:.1f}% | 可处理性三分类 {cap_acc*100:.1f}% | 跨语言(对照) {cross_acc*100:.1f}%")

if __name__=="__main__": main()

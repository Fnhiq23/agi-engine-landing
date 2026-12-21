#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开域语义理解引擎（宪法 v4.14 · Open-Domain Semantic Understanding）。

第一性原理：语义是连续流形，标签是人为切片。理解 = 在连续语义空间定位 + 结构分解，
而非强迫输入归入有限封闭标签（v4.13 的 8 类 head 只能"识别是否在盒子里"，不是理解）。

本引擎与 v4.13 8类 head 的关系（零副作用）：
  - 域内可执行的 8 类意图：仍由现有 head 裁决（PARAPHRASE 80% 不退化），本引擎只做理解增强。
  - 域外/开域输入：本引擎接管，输出结构化理解（主题域/言语行为/连贯性/语义槽/可处理性），
    明确标注"理解了什么"与"能否可靠执行"——绝不把"理解"冒充"能执行"（A4/A5）。

开放词汇：主题原型用用户口吻 few-shot 说法定义（query-to-query 对齐），新增主题只需追加说法，
无需重训分类头——这是相对封闭 softmax 的本质升级。

诚实边界（A4/A5/A6/TI4）：
  - 底座 bge-small-zh-v1.5（Apache-2.0，本地已落盘）是语义特征提取工具，非自研/非零依赖。
  - 这是"受限开域语义理解"（原型匹配 + 结构分解），不是通用 LLM/开放域问答/意识/AGI。
  - 理解成功 ≠ 具备执行能力；无对应能力的主题如实标注 understood_no_capability。
  - 零付费 API、零用户数据外发（承第零铁律 T0）。

依赖：注入 encode(texts)->np.ndarray（归一化句向量），不自行加载模型（复用推理服务已加载底座）。
"""
import re
import numpy as np

BASE_MODEL = "BAAI/bge-small-zh-v1.5"
BASE_LICENSE = "Apache-2.0"
ENGINE = "open-semantic-v1"

# 主题域原型：用户口吻 few-shot 说法（非抽象定义，query-to-query 对齐更稳）。
# 键 = 主题域标签；值 = 一组典型说法。新增主题只需追加一组，无需重训。
TOPIC_EXEMPLARS = {
    "math_model": ["拟合这组数据 找出关系式", "预测下一个数值是多少", "反解出x的值", "验证这个公式准不准", "从散点归纳出方程"],
    "info_retrieve": ["帮我找份文档", "搜索相关图片", "查一下这条记录", "调出之前的资料", "检索文件内容"],
    "language_text": ["翻译成英文", "这个词什么意思", "帮我写首诗", "润色这段文字", "这个单词怎么拼写"],
    "science": ["讲讲量子力学", "解释相对论", "什么是黑洞", "物理原理是什么", "化学元素周期表"],
    "weather_time": ["今天天气怎么样", "现在几点了", "明天会下雨吗", "今天几号", "气温多少度"],
    "finance": ["股票行情怎么样", "基金涨跌情况", "这支股票能买吗", "最近大盘走势", "理财收益"],
    "life_service": ["帮我订张机票", "设个早上7点闹钟", "播放周杰伦的歌", "导航去火车站", "发邮件给张三"],
    "coding": ["用python写个冒泡排序", "这段代码报错了", "怎么实现这个算法", "写个函数处理数据", "javascript 教程"],
    "chitchat": ["你好在吗", "讲个笑话听听", "聊聊人生", "我今天心情不好", "我们一起聊聊"],
    "file_ops": ["删除这个文件", "打开这个文档", "退出程序", "保存当前文件", "关闭应用"],
    "health": ["头疼应该吃什么药", "这个症状是什么病", "我要看病", "身体不舒服怎么办", "感冒了怎么办"],
    "law": ["劳动合同纠纷怎么处理", "起诉流程是什么", "这个行为合法吗", "找律师咨询", "法律条款解释"],
}

# 言语行为原型（5 类）
ACT_EXEMPLARS = {
    "question": ["这是什么", "为什么会这样", "怎么样才能", "是什么原理", "多少钱"],
    "request": ["请帮我一下", "能不能帮我", "麻烦你处理", "我想要这个", "可否"],
    "command": ["打开文件", "删除它", "播放音乐", "设置闹钟", "立即执行"],
    "chit": ["你好", "在吗", "讲个笑话", "聊聊", "早上好"],
    "reject": ["不要做这个", "不能执行", "不允许", "禁止", "别这么做"],
}

# 可执行主题（映射到 v4.13 的 8 类动作域）：只有这些主题可进入可执行裁决。
# 其余主题是"理解但不承诺执行"——当前能力集不覆盖可靠执行，如实标注。
EXECUTABLE_TOPICS = {"math_model", "info_retrieve"}

# 判据阈值（来源：探针 + train_report 内部标定，未在 OOD 测试集上调参）
COHERENCE_MARGIN_TH = 0.05   # top1-top2 间隔低于此且 maxSim 偏低 → 疑似无意义
COHERENCE_SIM_TH = 0.55      # maxSim 低于此 → 疑似无意义
TOPIC_CONF_MIN = 0.0         # 主题相似度下限（输出始终给 top，置信度如实呈现）

NONSENSE_PAT = re.compile(r'^[a-zA-Z]{1,6}$|^[\W_]+$|^[xyzqwertyasdfghjkl]{4,}$', re.I)


def _normalize_rows(M):
    n = np.linalg.norm(M, axis=1, keepdims=True)
    return M / np.clip(n, 1e-12, None)


class OpenSemanticEngine:
    def __init__(self, encode):
        self.encode = encode
        self.topics = list(TOPIC_EXEMPLARS.keys())
        self.acts = list(ACT_EXEMPLARS.keys())
        # 每个主题：多说法向量取质心（query-to-query 更稳）
        tvec = _normalize_rows(np.array([
            _normalize_rows(np.array(encode(TOPIC_EXEMPLARS[k]))).mean(0) for k in self.topics
        ]))
        avec = _normalize_rows(np.array([
            _normalize_rows(np.array(encode(ACT_EXEMPLARS[k]))).mean(0) for k in self.acts
        ]))
        self.T = tvec  # (n_topics, dim)
        self.A = avec  # (n_acts, dim)

    def _lang(self, text):
        zh = len(re.findall(r'[\u4e00-\u9fff]', text))
        ja = len(re.findall(r'[\u3040-\u30ff]', text))
        en = len(re.findall(r'[A-Za-z]', text))
        if ja > 2: return "ja"
        if zh > 0 and en > zh: return "mixed"
        if zh > 0: return "zh"
        if en > 0: return "en"
        return "unknown"

    def _slots(self, text):
        nums = re.findall(r'-?\d+(?:\.\d+)?', text)
        return {
            "numbers": nums[:8],
            "has_negation": bool(re.search(r'不|别|没|非|不要|禁止|不能|不要', text)),
            "question_mark": ('?' in text or '？' in text),
            "length": len(text),
        }

    def understand(self, text, route_fn=None, action_defs=None):
        """对任意输入做结构化语义理解。route_fn(text)->现有8类head结果（可选）。"""
        s = str(text or "").strip()
        if not s:
            return {"ok": False, "error": "empty-text", "engine": ENGINE}
        x = _normalize_rows(np.array(self.encode([s])))[0]
        ts = self.T @ x
        asim = self.A @ x
        to = np.argsort(-ts)
        t1, t2 = int(to[0]), int(to[1])
        top_sim = float(ts[t1]); margin = float(ts[t1] - ts[t2])
        ao = int(np.argsort(-asim)[0])
        lang = self._lang(s)
        slots = self._slots(s)

        # 连贯性：低 maxSim + 低 margin + 短/纯符号 → 无意义
        nonsense_shape = bool(NONSENSE_PAT.match(s)) and lang in ("unknown", "en")
        coherent = not ((top_sim < COHERENCE_SIM_TH and margin < COHERENCE_MARGIN_TH) or nonsense_shape)
        coherence_conf = round(float(min(1.0, top_sim * 0.6 + margin * 2.0)), 4)

        topic = self.topics[t1]
        act = self.acts[ao]
        act_conf = round(float(asim[ao]), 4)

        # 可处理性（理解 ≠ 执行）
        if not coherent:
            capability = "incoherent"
            exec_action = None
            understand_zh = "未识别为有意义的请求：内容过短、无明显语义或疑似无意义字符。"
        elif topic in EXECUTABLE_TOPICS and route_fn is not None:
            # 交给现有 v4.13 8类 head 裁决具体动作（零副作用）
            r = None
            try: r = route_fn(s)
            except Exception: r = None
            if r and r.get("inDomain"):
                capability = "executable"
                exec_action = r.get("action")
                understand_zh = "已理解：属于%s类任务，可进入现有可执行流程（%s）。" % (topic, exec_action)
            else:
                capability = "understood_no_capability"
                exec_action = None
                understand_zh = "已理解主题为%s，但当前未判定为可执行，交回符号护栏裁决。" % topic
        else:
            capability = "understood_no_capability"
            exec_action = None
            understand_zh = "已理解你谈论的是%s（言语行为：%s），但当前能力集不覆盖对此类请求的可靠执行。" % (topic, act)

        topics_out = [{"label": self.topics[int(i)], "sim": round(float(ts[int(i)]), 4)} for i in to[:3]]
        return {
            "ok": True, "engine": ENGINE, "text": s[:300], "lang": lang,
            "coherent": coherent, "coherenceConf": coherence_conf,
            "act": {"label": act, "conf": act_conf},
            "topTopic": topic, "topics": topics_out,
            "topicSim": round(top_sim, 4), "topicMargin": round(margin, 4),
            "slots": slots, "capability": capability, "executableAction": exec_action,
            "understanding": understand_zh,
            "base": BASE_MODEL, "baseLicense": BASE_LICENSE,
            "honesty": [
                "受限开域语义理解：语义原型匹配 + 结构分解，非通用大语言模型/开放域问答/意识/AGI。",
                "底座为开源预训练模型（非自研/非零依赖），本体原型与判据本机定义、可审计。",
                "理解成功不等于具备执行能力；无对应能力时如实标注 understood_no_capability。",
            ],
        }

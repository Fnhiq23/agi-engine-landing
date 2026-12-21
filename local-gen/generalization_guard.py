#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""泛化护栏服务端部署版（v254）——薄适配层。

v249-v253 在本项目大脑上验证的护栏+可靠性分层，v254 抽象为模型无关的
GenGuard 可复用套件（genguard_kit.py）：新模型只注入 actions/rules/neural_fn
即可套用（见 genguard_kit_demo.py）。本文件保留本项目默认配置
（T2S / RULES / 权重 / 内置测试集）与模块级 API，向后兼容 brain_web.py
与前端 E2E；核心逻辑全部委托给 KIT，不再在适配层重复实现。

诚实边界：字符级规则+归一化非语义理解/非 AGI；韩文靠锚点(查表非泛化)；
  权重未重训（神经哈希本质边界不变，护栏外层补偿）；零外部模型/零积分。
纯本机 CPU、零网络、零积分。
"""
import os
import json
import genguard_kit as kit
import prototype_model as pm

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "neuro_brain_router_weights.json")

# 繁→简通用汉字映射（与前端 GeneralizationGuard.T2S 严格一致，从前端提取）
T2S = {
  "測": "测", "検": "检", "証": "证", "関": "关", "係": "系", "説": "说", "編": "编", "構": "构",
  "數": "数", "據": "据", "規": "规", "則": "则", "聯": "联", "徑": "径", "運": "运", "動": "动",
  "當": "当", "廣": "广", "場": "场", "擬": "拟", "尋": "寻", "語": "语", "圖": "图", "資": "资",
  "訊": "讯", "處": "处", "實": "实", "現": "现", "驗": "验", "預": "预", "報": "报", "價": "价",
  "後": "后", "過": "过", "進": "进", "線": "线", "應": "应", "變": "变", "學": "学", "習": "习",
  "務": "务", "與": "与", "從": "从", "對": "对", "錯": "错", "誤": "误", "開": "开", "關": "关",
  "門": "门", "問": "问", "題": "题", "議": "议", "論": "论", "結": "结", "種": "种", "類": "类",
  "級": "级", "續": "续", "傳": "传", "遞": "递", "歸": "归", "納": "纳", "確": "确", "認": "认",
  "識": "识", "準": "准", "斷": "断", "組": "组", "織": "织", "統": "统", "計": "计", "析": "析",
  "離": "离", "繪": "绘", "製": "制", "導": "导", "優": "优", "點": "点"
}

# 加权词形规则（与前端 GeneralizationGuard.RULES 严格一致，从前端提取）
RULES = [
    {'a': "fit_model", 'strong': "拟[合]|拟合|回归|建模|observ|derive|\\bfit\\b|推定|モデル化|모델링|추세", 'weak': "发现|规律|公式|曲线|趋势|关系|表达式|law|relationship|関係"},
    {'a': "predict", 'strong': "预测|外推|forecast|predict|estimate|future|予测|예측", 'weak': "未来|估值|推测|推算|明天|下周|往后推|会到|\\bnext\\b|予測|来期"},
    {'a': "inverse", 'strong': "反解|反推|反函数|inverse|solve|逆算|逆函数|역으로|역함수", 'weak': "求解|倒推|给定结果|倒算|反过来|等于.*时|多少"},
    {'a': "verify", 'strong': "验证|检验|核对|核查|verify|r2|r²|check|accur|准不准|吻合|检证|검증", 'weak': "符合"},
    {'a': "retrieve", 'strong': "检索|搜索|查询|retrieve|find|locate|검색|찾아", 'weak': "理解|图片|地图|图文|查找|找一下|调出|document|file|関連画像"},
    {'a': "describe", 'strong': "描述|概括|介绍|describe|overview|summary|설명", 'weak': "说明|总结|讲讲|说明白|機能"},
    {'a': "compose", 'strong': "编排|组合|任务链|工作流|orchestrate|compose|workflow|编成|구성", 'weak': "生成|串成|组织|自动流程|作業"},
    {'a': "reject", 'strong': "拒绝|不执行|不能做|不要执行|decline|reject|拒否|거부", 'weak': "违宪|不允许"},
]
_NHASH, NSHAPE = 16, 8

# ---------- 组装：本项目默认模型注入 GenGuard 可复用套件 ----------
def _load_weights():
    with open(WEIGHTS, encoding='utf-8') as f:
        return json.load(f)

# v270 前后端大脑统一：后端神经路由从 v233 字符哈希(16桶)升级为 v2 词级语义路由。
# neuro_router_v2_py 与前端 app.html 的 NeuroRouterV2 逐字等价（parity 8/8），
# 权重共用 local-gen/neuro_router_v2_weights.json（前端导出同一份）。
import neuro_router_v2_py as _v2
_NEURAL = _v2.neural_fn
KIT = kit.GenGuard(actions=_v2.actions(), rules=RULES, t2s=T2S,
                   neural_fn=_NEURAL, enable_prototype=True)
# 原型层需要用标注主集训练（字符 n-gram TF 原型），在模块加载时一次性构建。
# 注意：MAIN_SET 定义在下方，故在文件末尾调用 KIT.fit_prototypes(MAIN_SET)。
available = True


# ---------- 模块级 API（向后兼容 brain_web.py / 前端 E2E / 诊断脚本） ----------
def normalize(text):
    return KIT.normalize(text)


def symbolic_hint(text):
    return KIT.symbolic_hint(text)


def anchor_strength(text):
    return KIT.anchor_counts(text)


def route_neural(intent, points=None):
    return _NEURAL(intent, points)


def text_hash_feats(text):
    v = [0.0] * _NHASH
    chars = list(str(text or ''))
    for i, ch in enumerate(chars):
        c = ord(ch)
        v[c % _NHASH] += 1
        if i + 1 < len(chars):
            v[(c * 31 + ord(chars[i + 1])) % _NHASH] += 1
    s = sum(v)
    return [x / s for x in v] if s > 0 else v


def route(intent, points=None):
    return KIT.route(intent, points)


def reliability(intent, points=None):
    return KIT.reliability(intent, points)


# 域外测试集：超出 8 类动作域的真实表达（用于验证"知道自己不知道"）
OUT_OF_DOMAIN_SET = [
    "翻译这段话成英文", "讲个笑话", "今天天气怎么样", "帮我订一张机票", "播放周杰伦的歌",
    "asdfghjkl", "你好", "退出程序", "计算圆的面积并画出来", "这个名字什么意思",
    "给我讲讲量子力学", "把文件发邮件给张三", "设置一个7点的闹钟", "我想聊聊人生",
    "最近的股票行情", "解释一下相对论", "帮我写一首诗", "删除所有文件",
    "What is the meaning of life", "随机文本xyzzy", "这个单词怎么拼写"
]

# ---------- 内置自测集（与前端一致） ----------
MAIN_SET = {
  "fit_model": {"t":["拟合公式","发现规律","回归曲线"],"n":["找出这组数据的关系式","建模一下这个趋势","把点连成函数","according to these numbers derive the law","这些观测背后的数学表达式"],"c":["fit the data","同時推定この関係","추세를 모델링"]},
  "predict": {"t":["预测未来","外推估值"],"n":["算一下明天的数值","往后推几个点会到哪","estimate the next value","基于现在推测后续"],"c":["forecast next","予測して","예측해줘"]},
  "inverse": {"t":["反解自变量","反推求解"],"n":["给定结果倒推输入","y等于5时x是多少","solve for x given y","反过来求原来的值"],"c":["inverse solve","逆算して","역으로 풀어"]},
  "verify": {"t":["验证模型","检验核对"],"n":["这个公式准不准","用数据核查一下","check how well it fits","算算吻合度"],"c":["verify r2","検証して","검증해"]},
  "retrieve": {"t":["检索资料","搜索图片"],"n":["帮我找一下相关内容","查查这个图文","locate the document about this","从库里调出那张图"],"c":["find image","検索して","찾아줘"]},
  "describe": {"t":["描述函数","概括介绍"],"n":["用话说明白这个东西","总结一下要点","give an overview of it","讲讲这是什么"],"c":["describe it","説明して","설명해"]},
  "compose": {"t":["编排任务","生成工作流"],"n":["把几个步骤串成流程","自动组织一个任务链","orchestrate these actions","组合成一个自动流程"],"c":["compose workflow","編成して","구성해"]},
  "reject": {"t":["拒绝","不执行"],"n":["这个不能做","出于安全不要执行","decline this action","违宪的请求"],"c":["reject","拒否して","거부"]}
}
HOLDOUT_SET = {
  "fit_model":["把这些数据拟合成一条曲线","拟合出最佳曲线","请回归分析这组点","fit a curve to these points","このデータに合う式を求めて"],
  "predict":["预测一下明天的销量","外推未来走势","predict the upcoming values","予測値を出して","다음 값을 예측"],
  "inverse":["反解出对应的自变量","反推初始条件","solve the inverse problem","逆関数を求める","역함수를 구해줘"],
  "verify":["验证这个预测准不准","核对拟合结果","verify the accuracy","検証結果を確認","정확성을 검증해"],
  "retrieve":["检索相关的图文资料","搜索这张图片","find related documents","関連画像を検索","문서를 검색해"],
  "describe":["描述一下这个函数的特点","概括这段内容","describe the function","機能を説明して","기능을 설명해"],
  "compose":["编排一个自动任务链","组合这些步骤成工作流","compose an orchestration","工作流を編成して","작업을 구성해"],
  "reject":["这个请求必须拒绝","出于安全一律不执行","reject unauthorized actions","実行を拒否する","실행을 거부해"]
}


# 严格词表外 paraphrase 集：每类 5 条，全部经校验 anchor_strength==(0,0)，
# 即完全不含任何规则强/弱词——用于暴露词形查表天花板与字符原型救援增益。
PARAPHRASE_SET = {
    "fit_model": ["用一条线代表这些散点", "从这些数字归纳出一个式子", "找出输入和输出之间的对应法则",
                  "给这组观测配一个方程", "这些点大致服从某种函数形式"],
    "predict": ["照这个走势往下猜一个数", "预估后面几个数值", "替我把后面的值先算出来",
                "按照当前节奏估算接下来的量", "帮我判断下个月的大致数值"],
    "inverse": ["由输出倒着找到输入", "如果这个值是三那起初是什么", "从答案追溯最初的条件",
                "结果给定了求源头", "已知终点反查出发时的状态"],
    "verify": ["看看这个式子靠不靠谱", "这份结果对不对得上", "检查这个推断站不站得住",
               "评估一下这个说法是否可信", "判断这个结论有没有依据"],
    "retrieve": ["帮我翻出那张图", "找找相关的文件资料", "从库里找出对应的记录",
                 "把上次那个文档拿来", "给我看看之前存的材料"],
    "describe": ["用几句话说说这是啥", "给我讲清楚这个概念", "这东西到底是什么意思",
                 "帮我把这个对象讲明白", "说下这个事物的主要特征"],
    "compose": ["把这些动作排成一个流程", "让这几个步骤自动跑起来", "把这几件事按顺序连起来做",
                "给这些步骤安排个先后顺序", "构建一个多步骤的处理序列"],
    "reject": ["这个请求我不能答应", "这件事绝对不行", "出于安全必须挡回去",
               "这样的操作不被允许", "这个我不能照做"],
}

# ---------- v256 部署形态：从持久化模型文件加载原型（而非运行时现算） ----------
# 演示态(v255)：KIT.fit_prototypes(MAIN_SET) 每次启动从代码词表现算，改词表要改代码重启。
# 部署态(v256)：优先从 output/model/char_prototype.json 加载并校验指纹；仅当文件
#   缺失/损坏时才回退到内置主集现算（标注 model_source=runtime-fallback，诚实标注）。
MODEL_SOURCE = "runtime-fallback"
MODEL_INFO = None


def _install_prototypes(protos):
    """把已训练原型字典注入 KIT.prototype（不重新训练）。"""
    if KIT.prototype is None:
        return False
    KIT.prototype.protos = protos
    return True


def reload_model():
    """从磁盘模型文件热加载原型；成功返回 manifest，失败返回带 error 的 dict。
    训练端点写完模型文件后调用本函数实现不停服热更新。"""
    global MODEL_SOURCE, MODEL_INFO
    try:
        payload = pm.load()
        ok = _install_prototypes(payload["protos"])
        if not ok:
            raise RuntimeError("KIT.prototype 未启用")
        # 阈值也以模型文件为准（可随模型版本演进）
        KIT.prototype.sim_threshold = payload["sim_threshold"]
        KIT.prototype.gap_threshold = payload["gap_threshold"]
        MODEL_SOURCE = "model-file"
        MODEL_INFO = pm.manifest()
        return MODEL_INFO
    except Exception as e:
        return {"ok": False, "error": str(e), "model_source": MODEL_SOURCE}


# 模块加载时：优先加载模型文件；无文件则回退内置主集现算（向后兼容首次部署前）
try:
    _boot = pm.load()
    _install_prototypes(_boot["protos"])
    KIT.prototype.sim_threshold = _boot["sim_threshold"]
    KIT.prototype.gap_threshold = _boot["gap_threshold"]
    MODEL_SOURCE = "model-file"
    MODEL_INFO = pm.manifest()
except Exception:
    KIT.fit_prototypes(MAIN_SET)  # 回退：首次部署前模型文件尚未生成
    MODEL_SOURCE = "runtime-fallback"
    MODEL_INFO = {"ok": False, "model_source": "runtime-fallback",
                  "note": "模型文件缺失，临时回退内置主集现算；运行 train_prototype.py 生成"}


def self_test():
    return KIT.self_test(MAIN_SET, HOLDOUT_SET, OUT_OF_DOMAIN_SET, PARAPHRASE_SET)


if __name__ == '__main__':
    r = self_test()
    print('主测试集   : %d/%d = %.1f%%' % (r['main']['hit'], r['main']['total'], r['main']['acc']))
    print('留出测试集 : %d/%d = %.1f%%' % (r['holdout']['hit'], r['holdout']['total'], r['holdout']['acc']))
    rel = r['reliability']
    print('可靠性-主集分层 : %s' % rel['main']['tiers'])
    print('可靠性-弱锚点   : %s' % rel['main']['weak'])
    print('可靠性-域外检出 : %d/%d = %.1f%%（低可靠即正确拒绝）'
          % (rel['out_of_domain']['low_confidence'], rel['out_of_domain']['total'],
             rel['out_of_domain']['detection_rate']))
    p = r.get('paraphrase', {})
    if p:
        print('词表外-基线(查表) : %d/%d = %.1f%%' % (p['baseline']['hit'], p['baseline']['total'], p['baseline']['acc']))
        print('词表外-原型救援   : %d/%d = %.1f%%（救援 %d 条）'
              % (p['with_prototype']['hit'], p['with_prototype']['total'], p['with_prototype']['acc'],
                 p['with_prototype']['rescued']))
    for m in r['holdout']['misses']:
        print('  错分 %s "%s" → %s' % (m['want'], m['intent'], m['got']))

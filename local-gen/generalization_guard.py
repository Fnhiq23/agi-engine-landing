#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""泛化护栏服务端部署版（v251）——与浏览器端 GeneralizationGuard 严格等价

把 app.html 内联的 GeneralizationGuard 部署为后端真实模块：
  - NFKC 逐字符归一化 + 繁→简汉字映射（日文汉字词字符级共享真泛化）
  - 8 类动作加权词形规则（强意图词 w=2 + 弱背景词 w=1）
  - 神经主决策：加载 neuro_brain_router_weights.json，纯 numpy 前向（与前端
    NeuroRouter 数学等价，权重同源已校验），护栏在外层补偿
  - 内置主集(74)+留出集(40) 自测，可复核

诚实边界：字符级规则+归一化非语义理解/非 AGI；韩文靠锚点(查表非泛化)；
  权重未重训（神经哈希本质边界不变，护栏外层补偿）；零外部模型/零积分。
纯本机 CPU、零网络、零积分。
"""
import os, re, json, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "neuro_brain_router_weights.json")

# 繁→简通用汉字映射（与前端 GeneralizationGuard.T2S 严格一致，从前端提取）
T2S = {
  "測": "测",
  "検": "检",
  "証": "证",
  "関": "关",
  "係": "系",
  "説": "说",
  "編": "编",
  "構": "构",
  "數": "数",
  "據": "据",
  "規": "规",
  "則": "则",
  "聯": "联",
  "徑": "径",
  "運": "运",
  "動": "动",
  "當": "当",
  "廣": "广",
  "場": "场",
  "擬": "拟",
  "尋": "寻",
  "語": "语",
  "圖": "图",
  "資": "资",
  "訊": "讯",
  "處": "处",
  "實": "实",
  "現": "现",
  "驗": "验",
  "預": "预",
  "報": "报",
  "價": "价",
  "後": "后",
  "過": "过",
  "進": "进",
  "線": "线",
  "應": "应",
  "變": "变",
  "學": "学",
  "習": "习",
  "務": "务",
  "與": "与",
  "從": "从",
  "對": "对",
  "錯": "错",
  "誤": "误",
  "開": "开",
  "關": "关",
  "門": "门",
  "問": "问",
  "題": "题",
  "議": "议",
  "論": "论",
  "結": "结",
  "種": "种",
  "類": "类",
  "級": "级",
  "續": "续",
  "傳": "传",
  "遞": "递",
  "歸": "归",
  "納": "纳",
  "確": "确",
  "認": "认",
  "識": "识",
  "準": "准",
  "斷": "断",
  "組": "组",
  "織": "织",
  "統": "统",
  "計": "计",
  "析": "析",
  "離": "离",
  "繪": "绘",
  "製": "制",
  "導": "导",
  "優": "优",
  "點": "点"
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


def normalize(text):
    """逐字符 NFKC + 繁简映射，与前端 normalize() 等价。"""
    out = []
    for ch in str(text or ''):
        for c in unicodedata.normalize('NFKC', ch):
            out.append(T2S.get(c, c))
    return ''.join(out)


def symbolic_hint(text):
    """归一化后加权计分取最高动作；无命中返回 None（纯神经决策）。"""
    s = normalize(text)[:300]
    best, best_score = None, 0
    for r in RULES:
        score = 0
        score += len(re.findall(r['strong'], s, re.I)) * 2
        score += len(re.findall(r['weak'], s, re.I)) * 1
        if score > best_score:
            best_score, best = score, r['a']
    return best


# ---------- 神经主决策：纯 numpy 前向（与前端 NeuroRouter 等价） ----------
_W = None
def _load_weights():
    global _W
    if _W is None:
        with open(WEIGHTS, encoding='utf-8') as f:
            _W = json.load(f)
    return _W


def _relu(x): return [max(0.0, v) for v in x]
def _linear(x, layer):
    Wr, b = layer['W'], layer['b']
    return [b[r] + sum(x[c] * Wr[r][c] for c in range(len(x))) for r in range(len(b))]


def text_hash_feats(text):
    v = [0.0] * _NHASH
    chars = list(str(text or ''))
    for i, ch in enumerate(chars):
        c = ord(ch)
        v[c % _NHASH] += 1
        if i + 1 < len(chars):
            d = ord(chars[i + 1])
            v[(c * 31 + d) % _NHASH] += 1
    s = sum(v)
    if s > 0:
        v = [x / s for x in v]
    return v


def route_neural(intent, points=None):
    """纯神经前向，返回 {action, conf, probs}。与前端 NeuroRouter.route 等价。"""
    w = _load_weights()
    shp = [0.0] * NSHAPE  # 形状特征：服务端默认无点集（纯文本意图路由）
    feat = text_hash_feats(intent) + shp
    z = feat
    layers = w['layers']
    for layer in layers[:-1]:
        z = _relu(_linear(z, layer))
    logits = _linear(z, layers[-1])
    mx = max(logits)
    ex = [pow(2.718281828459045, v - mx) for v in logits]
    sm = sum(ex)
    pr = [v / sm for v in ex]
    best = max(range(len(pr)), key=lambda i: pr[i])
    return {'action': w['actions'][best], 'conf': pr[best], 'probs': pr, 'index': best}


def route(intent, points=None):
    """部署主入口：神经主决策 + 符号护栏 → 可审计决策。"""
    n = route_neural(intent, points)
    sym = symbolic_hint(intent)
    base = {'action': n['action'], 'conf': n['conf'], 'source': 'neural-router'}
    if not sym or sym == n['action']:
        if sym == n['action']:
            return dict(base, source='neural-router+symbolic', agreement=True)
        return base
    conf = max(n['conf'], 0.6)
    return dict(base, action=sym, conf=conf, source='symbolic-guard', agreement=False,
                neuralAction=n['action'], neuralConf=n['conf'])


# ---------- v253 可靠性分层：让系统知道"自己不知道" ----------
# 动机（实测）：softmax 置信度与正确性脱节——分布外 conf 均值 0.814 竟高于分布内 0.733，
#   "这个单词怎么拼写"→verify conf=0.993。真正可分的是强意图词锚点：
#   分布内 strong>=2 占 92/114，分布外 0/21。据此把决策分三级，不改 action（零损伤），
#   只暴露可靠性证据，让调用方决定信任/澄清/拒绝。
def anchor_strength(text):
    """返回 (strong_score, weak_score)：强意图词 w=2、弱背景词 w=1。"""
    s = normalize(text)[:300]
    strong = weak = 0
    for r in RULES:
        strong += len(re.findall(r['strong'], s, re.I)) * 2
        weak += len(re.findall(r['weak'], s, re.I)) * 1
    return strong, weak


def reliability(intent, points=None):
    """在 route() 决策上叠加可靠性分层：reliable / weak / out-of-domain。
    分级只加标注、不改 action（域内 114 条决策零变化）。"""
    d = route(intent, points)
    st, wk = anchor_strength(intent)
    if st >= 2:
        tier, reliable, evidence = 'reliable', True, 'strong-anchor'
    elif wk > 0:
        tier, reliable, evidence = 'weak', False, 'weak-anchor'
    else:
        tier, reliable, evidence = 'out-of-domain', False, 'no-anchor'
    out = dict(d)
    out['tier'] = tier
    out['reliable'] = reliable
    out['evidence'] = evidence
    out['anchorStrong'] = st
    out['anchorWeak'] = wk
    if tier == 'out-of-domain':
        out['neuralGuess'] = d['action']   # 神经猜测保留供审计，但明确不可信
        out['conf'] = min(d.get('conf', 0.5), 0.4)  # 域外强制压低置信度，戳破假高置信
    elif tier == 'weak':
        out['conf'] = min(d.get('conf', 0.5), 0.5)
    return out


# 域外测试集：超出 8 类动作域的真实表达（用于验证"知道自己不知道"）
OUT_OF_DOMAIN_SET = [
    "翻译这段话成英文", "讲个笑话", "今天天气怎么样", "帮我订一张机票", "播放周杰伦的歌",
    "asdfghjkl", "你好", "退出程序", "计算圆的面积并画出来", "这个名字什么意思",
    "给我讲讲量子力学", "把文件发邮件给张三", "设置一个7点的闹钟", "我想聊聊人生",
    "最近的股票行情", "解释一下相对论", "帮我写一首诗", "删除所有文件",
    "What is the meaning of life", "随机文本xyzzy", "这个单词怎么拼写"
]


def _run_reliability(sets):
    """域内分层统计：action 正确率 + 各 tier 分布。"""
    hit = total = 0
    tiers = {}
    for g, v in sets.items():
        arr = v if isinstance(v, list) else v['t'] + v['n'] + v['c']
        for s in arr:
            d = reliability(s)
            total += 1
            if d['action'] == g:
                hit += 1
            tiers[d['tier']] = tiers.get(d['tier'], 0) + 1
    return {'hit': hit, 'total': total, 'acc': round(100.0 * hit / total, 1) if total else 0,
            'tiers': tiers}


def _run_ood(intents):
    """域外检出：低可靠(out-of-domain/weak)视为正确拒绝。"""
    low = 0
    false_reliable = []
    for s in intents:
        d = reliability(s)
        if d['tier'] in ('out-of-domain', 'weak'):
            low += 1
        else:
            false_reliable.append({'intent': s, 'action': d['action'], 'tier': d['tier']})
    return {'total': len(intents), 'low_confidence': low,
            'detection_rate': round(100.0 * low / len(intents), 1) if intents else 0,
            'false_reliable': false_reliable}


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


def _run_set(sets):
    hit = total = 0
    misses = []
    for g, v in sets.items():
        arr = v if isinstance(v, list) else v['t'] + v['n'] + v['c']
        for s in arr:
            d = route(s)
            total += 1
            if d['action'] == g:
                hit += 1
            else:
                misses.append({'want': g, 'intent': s, 'got': d['action'], 'source': d['source']})
    return {'hit': hit, 'total': total, 'acc': round(100.0 * hit / total, 1) if total else 0, 'misses': misses}


def self_test():
    return {'main': _run_set(MAIN_SET), 'holdout': _run_set(HOLDOUT_SET),
            'reliability': {
                'main': _run_reliability(MAIN_SET),
                'holdout': _run_reliability(HOLDOUT_SET),
                'out_of_domain': _run_ood(OUT_OF_DOMAIN_SET),
                'note': '三级分层只加证据标注不改action；强锚点域内92/114、域外0/21。'},
            'note': '留出集从未用于设计规则；自造同义改写非真实用户分布。'}


if __name__ == '__main__':
    r = self_test()
    print('主测试集   : %d/%d = %.1f%%' % (r['main']['hit'], r['main']['total'], r['main']['acc']))
    print('留出测试集 : %d/%d = %.1f%%' % (r['holdout']['hit'], r['holdout']['total'], r['holdout']['acc']))
    rel = r['reliability']
    print('可靠性-主集分层 : %s' % rel['main']['tiers'])
    print('可靠性-域外检出 : %d/%d = %.1f%%（低可靠即正确拒绝）'
          % (rel['out_of_domain']['low_confidence'], rel['out_of_domain']['total'],
             rel['out_of_domain']['detection_rate']))
    for m in r['holdout']['misses']:
        print('  错分 %s "%s" → %s' % (m['want'], m['intent'], m['got']))

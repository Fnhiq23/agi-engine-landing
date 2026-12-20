#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GenGuard Kit 套用示例（v254）——全新模型零改框架直接套用。

演示：一个与本项目 8 类动作完全无关的「情感三分类」新模型
（positive / negative / neutral），只注入 actions + rules + neural_fn 三样配置，
其余归一化/符号护栏/可靠性分层/自测全部继承 GenGuard，无需改一行框架代码。
这回答创始人要求①「把方案写成可复用的代码，以后新模型直接套」。

零外部模型、零网络、零积分；纯本机 CPU。
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genguard_kit as kit

# ① 新模型的动作集（与本项目 fit_model/predict/... 8 类完全不同）
ACTIONS = ['positive', 'negative', 'neutral']

# ② 新模型的锚点规则（字符串正则，格式与本项目通用）
RULES = [
    {'a': 'positive', 'strong': '喜欢|满意|太棒|超赞|love|great|推荐', 'weak': '不错|还行|可以|好评'},
    {'a': 'negative', 'strong': '讨厌|失望|垃圾|退款|hate|terrible|差评', 'weak': '不好|一般|有点差|糟心'},
    {'a': 'neutral',  'strong': '客观|事实|数据|如实|neutral|fact', 'weak': '据称|据说|据报道'},
]

# ③ 新模型的神经前向（任意 callable；这里故意用一个很弱的确定性哈希，
#    以证明即使神经猜测很差，护栏层也能把决策纠正到正确动作）
def toy_neural(text, points=None):
    s = str(text or '')
    scores = [0.0] * len(ACTIONS)
    for ch in s:
        scores[ord(ch) % len(ACTIONS)] += 1.0
    tot = sum(scores) or 1.0
    pr = [x / tot for x in scores]
    best = max(range(len(pr)), key=lambda i: pr[i])
    return {'action': ACTIONS[best], 'conf': pr[best], 'probs': pr, 'index': best}

# ④ 一行组装：框架能力全部继承
guard = kit.GenGuard(ACTIONS, RULES, neural_fn=toy_neural)

# 新模型自带的主集/留出集/域外集
MAIN = {
    'positive': ['太棒了', '我很喜欢', 'great product', '超赞体验'],
    'negative': ['非常失望', '垃圾产品', 'terrible service', '我要退款'],
    'neutral':  ['客观地说', '据称如此', 'the fact is', '数据如此'],
}
HOLDOUT = {
    'positive': ['这个我喜欢', '满意的一次购物', 'love it', '值得推荐'],
    'negative': ['糟心的一天', '不好用', 'hate this', '有点差'],
    'neutral':  ['如实报道', '据说如此', 'neutral tone', '据报道'],
}
OOD = ['今天天气怎么样', '帮我订机票', '翻译这段话', 'asdfghjkl', '讲个笑话']


def main():
    r = guard.self_test(MAIN, HOLDOUT, OOD)
    print('新模型套用 GenGuard Kit（情感三分类，与本项目 8 类动作无关）')
    print('  主集     : %d/%d = %.1f%%' % (r['main']['hit'], r['main']['total'], r['main']['acc']))
    print('  留出集   : %d/%d = %.1f%%' % (r['holdout']['hit'], r['holdout']['total'], r['holdout']['acc']))
    ood = r['reliability']['out_of_domain']
    print('  域外检出 : %d/%d = %.1f%%' % (ood['low_confidence'], ood['total'], ood['detection_rate']))
    print('  主集分层 : %s' % r['reliability']['main']['tiers'])
    print('样例决策（同一套 reliability，新模型直接可用）:')
    for s in ['我很喜欢', '垃圾产品', '据称如此', '讲个笑话']:
        d = guard.reliability(s)
        print('  %-10s -> %-10s tier=%-14s reliable=%-5s conf=%.2f evidence=%s'
              % (s, d['action'], d['tier'], d['reliable'], d['conf'], d['evidence']))
    ok = (r['main']['acc'] >= 95 and r['holdout']['acc'] >= 95
          and ood['detection_rate'] == 100)
    print('\n' + ('新模型套用通过' if ok else '新模型套用存在失败'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

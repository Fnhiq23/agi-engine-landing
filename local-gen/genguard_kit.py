#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""泛化护栏可复用套件 GenGuard Kit（v254）——新模型注入配置即可套用。

设计目标
--------
把 v249-v253 在本项目大脑上验证过的「神经主决策 + 词形符号护栏 + 可靠性分层」
抽象成与模型无关的通用组件。新模型只需注入三样东西：
  1. actions   —— 动作标签列表
  2. rules     —— 每类动作的强/弱锚点正则（字符串，统一大小写不敏感）
  3. neural_fn —— 任意神经前向 callable(text, points=None) -> {action, conf, ...}
其余（归一化、符号计分、护栏覆盖、审计字段、可靠性分层、自测）全部复用，
无需改一行框架代码。见 genguard_kit_demo.py（全新情感三分类模型直接套用）。

v254 相对 v253 的规则改进
------------------------
v253 用 strong>=2 作为唯一可靠信号，把弱锚点域内表达一律降级为 reliable=false、
conf=0.5。实测发现：19 条弱锚点域内表达全部被符号规则命中且全部正确，却被埋没；
而域外「给我讲讲量子力学」与域内「用话说明白这个东西」在所有可观测信号上同构
（wk=1 / 符号命中 describe / 神经 verify / 符号覆盖 / agreement=False），
故不能把弱锚点一律升为高可靠（那是虚报）。v254 让弱锚点走同一符号确认规则：
  - 强锚点 st>=2                       -> reliable,      conf 原值
  - 弱锚点 + 符号与神经双重一致         -> weak-confirmed, reliable=True,  conf 原值
  - 弱锚点 + 仅符号确认（覆盖神经）     -> weak-confirmed, reliable=False, conf=0.6
  - 弱锚点 + 符号未确认                -> weak-confirmed, reliable=False, conf<=0.5
  - 无锚点                             -> out-of-domain, reliable=False, conf<=0.4
既承认符号确认价值（0.5→0.6），又不冒充高可靠，域外检出保持 21/21。

诚实边界
--------
- 词形锚点 + NFKC/繁简归一不等于语义理解，更不是 AGI。
- 可靠性分层基于锚点/符号确认，非概率校准；弱锚点域内与域外弱词误命中在符号
  层面不可分，故弱符号确认只给中可靠，不冒充高可靠。
- 零外部模型、零网络、零积分；纯本机 CPU。
"""
import os
import re
import json
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))


class GenGuard:
    """可复用泛化护栏：actions / rules / neural_fn 注入即套用。"""

    VERSION = "v254"

    def __init__(self, actions, rules, t2s=None, neural_fn=None, *,
                 strong_w=2, weak_w=1, max_len=300,
                 guard_conf_floor=0.6, ood_conf_cap=0.4, weak_conf_cap=0.5,
                 weak_symbol_conf=0.6, reliable_threshold=2):
        self.actions = list(actions)
        self.rules = [
            {'a': r['a'],
             'strong': re.compile(r['strong'], re.I),
             'weak': re.compile(r['weak'], re.I)}
            for r in rules
        ]
        self.t2s = dict(t2s or {})
        self.neural_fn = neural_fn
        self.strong_w = strong_w
        self.weak_w = weak_w
        self.max_len = max_len
        self.guard_conf_floor = guard_conf_floor
        self.ood_conf_cap = ood_conf_cap
        self.weak_conf_cap = weak_conf_cap
        self.weak_symbol_conf = weak_symbol_conf
        self.reliable_threshold = reliable_threshold

    # ---------- 归一化与符号层 ----------
    def normalize(self, text):
        """逐字符 NFKC + 繁简映射（字符级共享，非查表式整词翻译）。"""
        out = []
        for ch in str(text or ''):
            for c in unicodedata.normalize('NFKC', ch):
                out.append(self.t2s.get(c, c))
        return ''.join(out)

    def anchor_counts(self, text):
        """(strong_score, weak_score)：强锚点 w=2，弱锚点 w=1。"""
        s = self.normalize(text)[:self.max_len]
        strong = weak = 0
        for r in self.rules:
            strong += len(r['strong'].findall(s)) * self.strong_w
            weak += len(r['weak'].findall(s)) * self.weak_w
        return strong, weak

    def symbolic_hint(self, text):
        """加权计分取最高动作；无命中返回 None（纯神经决策）。"""
        s = self.normalize(text)[:self.max_len]
        best, best_score = None, 0
        for r in self.rules:
            score = (len(r['strong'].findall(s)) * self.strong_w
                     + len(r['weak'].findall(s)) * self.weak_w)
            if score > best_score:
                best_score, best = score, r['a']
        return best

    # ---------- 决策层 ----------
    def route(self, text, points=None):
        """神经主决策 + 符号护栏 → 可审计决策（从不改神经原始前向）。"""
        n = self.neural_fn(text, points) if self.neural_fn else None
        if not n:
            return None
        sym = self.symbolic_hint(text)
        base = {'action': n['action'], 'conf': n['conf'], 'source': 'neural-router'}
        if not sym or sym == n['action']:
            if sym == n['action']:
                return dict(base, source='neural-router+symbolic', agreement=True)
            return base
        conf = (max(n['conf'], self.guard_conf_floor)
                if isinstance(n.get('conf'), (int, float)) else self.guard_conf_floor)
        return dict(base, action=sym, conf=conf, source='symbolic-guard', agreement=False,
                    neuralAction=n['action'], neuralConf=n.get('conf'))

    def reliability(self, text, points=None):
        """v254：弱锚点域内表达按同一符号确认规则处理（见类文档分层表）。"""
        d = self.route(text, points)
        if not d:
            return None
        st, wk = self.anchor_counts(text)
        sym = self.symbolic_hint(text)
        out = dict(d)
        out['anchorStrong'] = st
        out['anchorWeak'] = wk
        conf = d.get('conf', 0.5)
        if st >= self.reliable_threshold:
            tier, reliable, evidence = 'reliable', True, 'strong-anchor'
        elif wk > 0:
            if sym and d.get('agreement') is True:
                tier, reliable, evidence = 'weak-confirmed', True, 'weak-anchor+neural-agree'
            elif sym:
                tier, reliable, evidence = 'weak-confirmed', False, 'weak-anchor+symbol-confirmed'
                out['conf'] = self.weak_symbol_conf
            else:
                tier, reliable, evidence = 'weak-confirmed', False, 'weak-anchor+no-symbol'
                out['conf'] = min(conf, self.weak_conf_cap)
        else:
            tier, reliable, evidence = 'out-of-domain', False, 'no-anchor'
            out['neuralGuess'] = d['action']
            out['conf'] = min(conf, self.ood_conf_cap)
        out['tier'] = tier
        out['reliable'] = reliable
        out['evidence'] = evidence
        return out

    # ---------- 通用自测 ----------
    @staticmethod
    def _items(sets):
        for g, v in sets.items():
            arr = v if isinstance(v, list) else v['t'] + v['n'] + v['c']
            for s in arr:
                yield g, s

    def self_test(self, main_set, holdout_set, ood_set=None):
        ood_set = ood_set or []

        def run_set(sets, use_rel=False):
            hit = total = 0
            tiers = {}
            weak = {'total': 0, 'hit': 0, 'symbol_confirmed': 0, 'neural_agree': 0}
            misses = []
            for g, s in self._items(sets):
                d = self.reliability(s) if use_rel else self.route(s)
                total += 1
                if d and d['action'] == g:
                    hit += 1
                else:
                    misses.append({'want': g, 'intent': s,
                                   'got': d and d['action'],
                                   'source': d and d.get('source')})
                if use_rel and d:
                    tiers[d['tier']] = tiers.get(d['tier'], 0) + 1
                    st, wk = self.anchor_counts(s)
                    if st < self.reliable_threshold and wk > 0:
                        weak['total'] += 1
                        if d['action'] == g:
                            weak['hit'] += 1
                        if self.symbolic_hint(s):
                            weak['symbol_confirmed'] += 1
                        if d.get('agreement') is True:
                            weak['neural_agree'] += 1
            r = {'hit': hit, 'total': total, 'misses': misses,
                 'acc': round(100.0 * hit / total, 1) if total else 0}
            if use_rel:
                r['tiers'] = tiers
                r['weak'] = weak
            return r

        low, false_reliable = 0, []
        for s in ood_set:
            d = self.reliability(s)
            if d and not d['reliable']:
                low += 1
            else:
                false_reliable.append({'intent': s, 'action': d and d['action'],
                                        'tier': d and d['tier']})
        return {
            'main': run_set(main_set),
            'holdout': run_set(holdout_set),
            'reliability': {
                'main': run_set(main_set, True),
                'holdout': run_set(holdout_set, True),
                'out_of_domain': {
                    'total': len(ood_set), 'low_confidence': low,
                    'detection_rate': round(100.0 * low / len(ood_set), 1) if ood_set else 0,
                    'false_reliable': false_reliable,
                },
                'note': ('v254：弱锚点域内表达按同一符号确认规则处理；'
                         'reliable=True 仅强锚点或弱锚点+神经双重一致；'
                         '弱符号确认给中可靠(conf=0.6)不冒充高可靠。'),
            },
            'note': '留出集从未用于设计规则；自造同义改写非真实用户分布。',
        }


def weights_neural(weights_path, nhash=16, nshape=8):
    """本项目默认神经前向工厂：从 neuro_brain_router_weights.json 构造 callable。
    新模型不需要这个函数——可提供任意 neural_fn（见 genguard_kit_demo.py）。"""
    with open(weights_path, encoding='utf-8') as f:
        w = json.load(f)

    def relu(x):
        return [max(0.0, v) for v in x]

    def linear(x, layer):
        Wr, b = layer['W'], layer['b']
        return [b[r] + sum(x[c] * Wr[r][c] for c in range(len(x))) for r in range(len(b))]

    def feats(text):
        v = [0.0] * nhash
        chars = list(str(text or ''))
        for i, ch in enumerate(chars):
            c = ord(ch)
            v[c % nhash] += 1
            if i + 1 < len(chars):
                v[(c * 31 + ord(chars[i + 1])) % nhash] += 1
        s = sum(v)
        return [x / s for x in v] if s > 0 else v

    def fn(text, points=None):
        z = feats(text) + [0.0] * nshape
        for layer in w['layers'][:-1]:
            z = relu(linear(z, layer))
        logits = linear(z, w['layers'][-1])
        mx = max(logits)
        ex = [pow(2.718281828459045, v - mx) for v in logits]
        sm = sum(ex)
        pr = [v / sm for v in ex]
        best = max(range(len(pr)), key=lambda i: pr[i])
        return {'action': w['actions'][best], 'conf': pr[best], 'probs': pr, 'index': best}

    return fn

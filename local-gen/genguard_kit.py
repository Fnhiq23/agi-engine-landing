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
- v255 字符原型层同样是基于字符共享的相似度，非语义向量/非开放域理解；
  严格词表外 paraphrase 集仍是自造，67.5% 不是开放域泛化保证。
- 零外部模型、零网络、零积分；纯本机 CPU。
"""
import os
import re
import json
import math
import unicodedata
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))


class CharPrototype:
    """v255 字符 n-gram 原型相似度层（可复用，新模型可选启用）。

    动机（实测）：v249-v254 的符号护栏是整词查表，对词表外同义改写泛化很差
    （严格词表外 paraphrase 仅 40%，而主集 98.6%）。本层把每个动作类的已知
    表达聚成字符 unigram+bigram TF 原型，用余弦相似度找最相似类别——靠字符
    级共享（"行/不能/拒绝"、"流程/编排/组合"）而非整词命中，能救援词表外表达。

    它不是语义理解：对完全无共享字符的同义词仍无效；仅在"无强锚点 + 相似度
    足够 + 与次名有区分度"时救援，阈值由鲁棒性扫描 + 域外零误救援约束确定。
    """
    def __init__(self, sim_threshold=0.14, gap_threshold=0.03):
        self.sim_threshold = sim_threshold
        self.gap_threshold = gap_threshold
        self.protos = {}

    @staticmethod
    def feats(normalized_text):
        s = str(normalized_text or '').lower()
        grams = []
        for ch in s:
            if not ch.isspace():
                grams.append(ch)
        for i in range(len(s) - 1):
            if not (s[i].isspace() or s[i + 1].isspace()):
                grams.append(s[i] + s[i + 1])
        return Counter(grams)

    def fit(self, sets, normalize_fn):
        """从每个动作类的标注表达构建原型（新模型喂自己的训练集即可）。"""
        self.protos = {}
        for g, v in sets.items():
            arr = v if isinstance(v, list) else v['t'] + v['n'] + v['c']
            c = Counter()
            for s in arr:
                c.update(self.feats(normalize_fn(s)))
            self.protos[g] = c
        return self

    @staticmethod
    def _cosine(a, b):
        common = set(a) & set(b)
        num = sum(a[k] * b[k] for k in common)
        da = math.sqrt(sum(x * x for x in a.values()))
        db = math.sqrt(sum(x * x for x in b.values()))
        return num / (da * db) if da and db else 0.0

    def top(self, normalized_text):
        """返回 (best_action, sim, gap)；gap = 第一名与第二名相似度差。"""
        if not self.protos:
            return None, 0.0, 0.0
        q = self.feats(normalized_text)
        scores = sorted(((g, self._cosine(q, c)) for g, c in self.protos.items()),
                        key=lambda x: -x[1])
        best, sim = scores[0]
        gap = sim - scores[1][1] if len(scores) > 1 else sim
        return best, sim, gap

    def rescue(self, normalized_text, strong_score, weak_score):
        """仅完全无锚点(st=0且wk=0)且原型相似度高、有区分度时返回 (action, sim, gap)。
        刻意不碰弱锚点表达——它们是 v254 的 weak-confirmed 语义，由符号护栏负责。
        v270: 返回值新增 gap，供 reliability 的神经+原型集成门控使用。"""
        if strong_score > 0 or weak_score > 0:
            return None
        best, sim, gap = self.top(normalized_text)
        if best and sim >= self.sim_threshold and gap >= self.gap_threshold:
            return best, round(sim, 3), round(gap, 3)
        return None

    def rescue_ensemble(self, normalized_text, neural_action, gate=0.02):
        """v270 无锚点集成：神经主决策与字符原型双通道。
        两者一致→采用；分歧→原型 gap>=gate 用原型，否则保留神经。
        第一性原理：无锚点时神经 softmax 置信度与正确性脱节，原型 gap 反映字符相似度区分度，
        二者错误集合互补。与前端 app.html 的 CharPrototype.rescueEnsemble 逐字等价。"""
        best, sim, gap = self.top(normalized_text)
        if not best:
            return None
        agree = (neural_action == best)
        final_action = best if agree else (best if gap >= gate else neural_action)
        return {'action': final_action, 'protoAction': best, 'neuralAction': neural_action,
                'agree': agree, 'sim': round(sim, 3), 'gap': round(gap, 3),
                'usedProto': (not agree and gap >= gate), 'gate': gate}


class GenGuard:
    """可复用泛化护栏：actions / rules / neural_fn 注入即套用。"""

    VERSION = "v255"

    def __init__(self, actions, rules, t2s=None, neural_fn=None, *,
                 strong_w=2, weak_w=1, max_len=300,
                 guard_conf_floor=0.6, ood_conf_cap=0.4, weak_conf_cap=0.5,
                 weak_symbol_conf=0.6, reliable_threshold=2,
                 enable_prototype=False, prototype_sim=0.14, prototype_gap=0.03):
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
        self.prototype = (CharPrototype(prototype_sim, prototype_gap)
                          if enable_prototype else None)

    def fit_prototypes(self, train_sets):
        """用标注训练集构建字符原型（新模型可选调用，喂自己的主集/训练集）。"""
        if self.prototype is not None:
            self.prototype.fit(train_sets, self.normalize)
        return self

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
        # v270: 透传 v2 神经的特征覆盖信号，供 reliability 做 OOD 校准（弱锚点虚报修复）。
        base = {'action': n['action'], 'conf': n['conf'], 'source': 'neural-router',
                'oovRate': n.get('oovRate'), 'vocabHit': n.get('vocabHit'),
                'nTokens': n.get('nTokens')}
        if not sym or sym == n['action']:
            if sym == n['action']:
                return dict(base, source='neural-router+symbolic', agreement=True)
            return base
        conf = (max(n['conf'], self.guard_conf_floor)
                if isinstance(n.get('conf'), (int, float)) else self.guard_conf_floor)
        return dict(base, action=sym, conf=conf, source='symbolic-guard', agreement=False,
                    neuralAction=n['action'], neuralConf=n.get('conf'))

    def reliability(self, text, points=None):
        """v255：v254 分层 + 字符原型救援（仅无强锚点时，见类文档）。"""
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
            # v270 OOD 校准：弱锚点+神经一致升可靠，须额外要求低 OOV 率。
            # 根因：v2 词级神经变强后，域外输入的弱锚点误命中(如"给我讲讲量子力学"的"讲讲")
            # 会被神经以高置信确认→虚报可靠。实测域内弱锚点 oovRate=0.00，域外误命中 oovRate=0.58，
            # oovRate 是干净合法的区分信号（v2 修复 vocabHit 后可用）。不碰测试集。
            oov = d.get('oovRate')
            if oov is None:
                oov = 0.0  # 旧神经模型无 oovRate 字段，保持 v254 原行为
            if sym and d.get('agreement') is True and oov <= 0.4:
                tier, reliable, evidence = 'weak-confirmed', True, 'weak-anchor+neural-agree'
            elif sym and d.get('agreement') is True and oov > 0.4:
                tier, reliable, evidence = 'weak-confirmed', False, 'weak-anchor+neural-agree-but-high-oov'
                out['conf'] = min(conf, self.weak_conf_cap)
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
        # v255 字符原型救援：仅完全无锚点(st=0,wk=0)时（词表外 paraphrase 救援）；
        # v270 升级为『神经+原型集成门控』：无锚点时神经 softmax 置信度与正确性脱节，
        # 原型 gap 可作区分度信号；二者错误集合互补。不碰弱锚点表达；不把 reliable 抬成 true。
        # 与前端 app.html reliability() 无锚点分支逐字等价。
        if self.prototype is not None and st == 0 and wk == 0:
            ens = self.prototype.rescue_ensemble(self.normalize(text), d['action'], gate=0.02)
            if ens:
                if not ens['agree']:
                    out['neuralAction'] = d['action']
                out['action'] = ens['action']
                out['source'] = 'neural+proto-ensemble' if ens['usedProto'] else 'neural-router-v2'
                out['prototypeRescue'] = ens['usedProto']
                out['prototypeSim'] = ens['sim']
                out['prototypeGap'] = ens['gap']
                out['protoAction'] = ens['protoAction']
                out['agreement'] = ens['agree']
                out['tier'] = 'reliable-agree' if ens['agree'] else 'prototype-rescued'
                out['evidence'] = ('neural-proto-agree' if ens['agree']
                                   else ('proto-gap-gated' if ens['usedProto'] else 'neural-on-low-gap'))
                out['reliable'] = False
        # 若未救援，确保 v254 分层字段落地（救援分支已写入 tier/evidence/reliable）
        if not out.get('prototypeRescue'):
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

    def self_test(self, main_set, holdout_set, ood_set=None, paraphrase_set=None):
        ood_set = ood_set or []
        paraphrase_set = paraphrase_set or {}

        def run_set(sets, use_rel=False):
            # v255：准确率统一走 reliability（与在线部署同口径，含原型救援）；
            # use_rel 仅控制在结果里附带 tiers/weak 细分（main/holdout 各附一份）。
            hit = total = 0
            tiers = {}
            weak = {'total': 0, 'hit': 0, 'symbol_confirmed': 0, 'neural_agree': 0}
            rescued = 0
            misses = []
            for g, s in self._items(sets):
                d = self.reliability(s)
                total += 1
                if d and d['action'] == g:
                    hit += 1
                else:
                    misses.append({'want': g, 'intent': s,
                                   'got': d and d['action'],
                                   'source': d and d.get('source')})
                if d:
                    tiers[d['tier']] = tiers.get(d['tier'], 0) + 1
                    if d.get('prototypeRescue'):
                        rescued += 1
                    st, wk = self.anchor_counts(s)
                    if st < self.reliable_threshold and wk > 0:
                        weak['total'] += 1
                        if d['action'] == g:
                            weak['hit'] += 1
                        if self.symbolic_hint(s):
                            weak['symbol_confirmed'] += 1
                        if d.get('agreement') is True:
                            weak['neural_agree'] += 1
            r = {'hit': hit, 'total': total, 'misses': misses, 'rescued': rescued,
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
        main_rel = run_set(main_set, True)
        hold_rel = run_set(holdout_set, True)
        result = {
            'main': main_rel,
            'holdout': hold_rel,
            'reliability': {
                'main': main_rel,
                'holdout': hold_rel,
                'out_of_domain': {
                    'total': len(ood_set), 'low_confidence': low,
                    'detection_rate': round(100.0 * low / len(ood_set), 1) if ood_set else 0,
                    'false_reliable': false_reliable,
                },
                'note': ('v255：弱锚点按同一符号确认规则 + 无强锚点时字符原型救援；'
                         'reliable=True 仅强锚点或弱锚点+神经双重一致（原型救援不冒充高可靠）；'
                         '弱符号确认给中可靠(conf=0.6)。'),
            },
            'note': '留出集从未用于设计规则；自造同义改写非真实用户分布。',
        }
        # v255 词表外 paraphrase 严格测试（暴露词形查表天花板 + 原型救援增益）
        if paraphrase_set:
            def para_result(use_prototype):
                hit = total = rescued = 0
                for g, s in self._items(paraphrase_set):
                    if use_prototype:
                        d = self.reliability(s)
                        if d and d.get('prototypeRescue'):
                            rescued += 1
                    else:
                        # 关闭原型：直接走 v254 reliability（临时置空）
                        saved = self.prototype
                        self.prototype = None
                        try:
                            d = self.reliability(s)
                        finally:
                            self.prototype = saved
                    total += 1
                    if d and d['action'] == g:
                        hit += 1
                return {'hit': hit, 'total': total,
                        'acc': round(100.0 * hit / total, 1) if total else 0,
                        'rescued': rescued}
            result['paraphrase'] = {
                'baseline': para_result(False),   # 无原型（v254 词形查表水平）
                'with_prototype': para_result(True),  # 启用字符原型救援
                'note': ('严格词表外 paraphrase：表达刻意避开全部规则词；'
                         'baseline 暴露词形查表天花板，with_prototype 为字符共享救援增益；'
                         '两集均为自造，非开放域泛化保证。'),
            }
        return result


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

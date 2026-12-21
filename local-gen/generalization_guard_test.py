#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""generalization_guard.py + genguard_kit.py 单元测试（v254）——零外部依赖，纯本机。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generalization_guard as gg
import genguard_kit_demo as demo

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    return bool(cond)

def main():
    ok = True
    # ---- 基础回归（v249-v253 既有能力） ----
    ok &= check("模块可用", gg.available if hasattr(gg,'available') else True)
    ok &= check("NFKC繁简归一", gg.normalize("検索説明編成") == "检索说明编成" and gg.normalize("検証") == "检证", gg.normalize("検索説明編成"))
    ok &= check("神经前向可用", gg.route_neural("拟合公式")["action"] in gg._load_weights()["actions"])
    cases = [("预测明天的数值","predict"),("检索那张图片","retrieve"),("这个不能做","reject"),("拟合公式","fit_model")]
    hit = sum(1 for s,w in cases if gg.route(s)["action"] == w)
    ok &= check("中文同义改写4类", hit == 4, f"{hit}/4")
    cross = [("検証して","verify"),("予測して","predict"),("検索資料","retrieve"),("예측해줘","predict")]
    hit = sum(1 for s,w in cross if gg.route(s)["action"] == w)
    ok &= check("跨语言4类", hit == 4, f"{hit}/4")
    d = gg.route("预测明天的数值")
    # v270: v2 神经已能正确判 predict，"预测明天的数值"神经与符号一致→source=neural-router+symbolic，
    # 无需 guard 覆盖（旧断言要求 symbolic-guard 是 v233 神经判错时的行为）。仍要求可审计字段齐全。
    ok &= check("路由可审计字段齐全", d["source"] in ("neural-router+symbolic", "symbolic-guard")
                and "conf" in d and "agreement" in d, d)
    st = gg.self_test()
    ok &= check("主测试集≥95%", st["main"]["acc"] >= 95, f"{st['main']['acc']}%")
    ok &= check("留出集≥90%", st["holdout"]["acc"] >= 90, f"{st['holdout']['acc']}%")

    # ---- v254 弱锚点域内表达按同一符号规则处理 ----
    rel = st["reliability"]
    ok &= check("v254弱锚点层存在", rel["main"]["tiers"].get("weak-confirmed", 0) > 0, rel["main"]["tiers"])
    weak = rel["main"]["weak"]
    ok &= check("弱锚点符号确认全覆盖", weak["total"] > 0 and weak["symbol_confirmed"] == weak["total"], weak)
    ok &= check("弱锚点域内零损伤", weak["hit"] == weak["total"], f"{weak['hit']}/{weak['total']}")
    d = gg.reliability("算一下明天的数值")
    # v270: v2 神经对域内弱锚点"算一下明天的数值"(oovRate=0)判 predict 与符号一致，
    # 按 v254 规则升 reliable=True（旧断言要求 conf=0.6 是 v233 神经判错时的行为）。
    ok &= check("域内弱锚点神经一致升可靠",
                d["tier"] == "weak-confirmed" and d["reliable"] is True and d.get("oovRate", 1) <= 0.4,
                f"{d['evidence']} oov={d.get('oovRate')}")
    d = gg.reliability("找出这组数据的关系式")
    ok &= check("弱锚点+神经双重一致升可靠",
                d["tier"] == "weak-confirmed" and d["reliable"] is True, d["evidence"])
    d = gg.reliability("给我讲讲量子力学")
    ok &= check("域外弱锚点误命中不虚报",
                d["reliable"] is False and d["tier"] != "reliable", d["evidence"])
    ood = rel["out_of_domain"]
    ok &= check("域外检出21/21", ood["detection_rate"] == 100, f"{ood['low_confidence']}/{ood['total']}")

    # ---- v255 词表外 paraphrase：暴露查表天花板 + 原型救援增益 ----
    para = st["paraphrase"]
    ok &= check("词表外集全部零锚点", all(gg.anchor_strength(s) == (0, 0)
                     for arr in gg.PARAPHRASE_SET.values() for s in arr), gg.normalize("校验"))
    # v270: 基线从 v233 字符哈希的≤25% 提升为 v2 词级神经的 60%（词形天花板抬高）；
    # 集成门控(神经+原型)再提升到 72.5%（+12.5点）。旧断言"基线≤25%/增益≥30点"是 v233 口径，已过时。
    ok &= check("词表外基线>=55%(v2词级天花板)", para["baseline"]["acc"] >= 55, f"{para['baseline']['acc']}%")
    ok &= check("原型救援词表外>=70%", para["with_prototype"]["acc"] >= 70,
                f"{para['with_prototype']['acc']}% (救援{para['with_prototype']['rescued']}条)")
    ok &= check("集成增益>=10点(v270)", para["with_prototype"]["acc"] - para["baseline"]["acc"] >= 10,
                f"+{para['with_prototype']['acc']-para['baseline']['acc']:.1f}")
    ok &= check("救援不碰弱锚点", gg.reliability("算一下明天的数值").get("prototypeRescue") is not True, "弱锚点走weak-confirmed")
    ok &= check("主集准确率100%(零损伤)", st["main"]["acc"] == 100, f"{st['main']['acc']}%")

    # ---- v256 部署形态：模型文件加载 / 指纹校验 / 热更新 / 回滚 ----
    import prototype_model as pm
    import json as _json, tempfile as _tf
    ok &= check("模型文件已落盘", pm.exists(), pm.MODEL_PATH)
    mi = pm.manifest()
    ok &= check("manifest版本v256", mi["version"] == "v256", mi["version"])
    ok &= check("manifest含指纹/样本/来源", all(k in mi for k in ("fingerprint","train_samples","source")), mi["source"])
    ok &= check("适配器从模型文件加载", gg.MODEL_SOURCE == "model-file", gg.MODEL_SOURCE)
    # 指纹校验：篡改后拒绝加载
    _d = _json.load(open(pm.MODEL_PATH, encoding="utf-8"))
    _d["protos"]["reject"]["断"] = 999
    _bad = os.path.join(_tf.gettempdir(), "bad_proto.json")
    _json.dump(_d, open(_bad, "w", encoding="utf-8"), ensure_ascii=False)
    _rejected = False
    try:
        pm.load(_bad)
    except ValueError:
        _rejected = True
    ok &= check("坏模型指纹校验拒绝", _rejected, "篡改原型→ValueError")
    os.remove(_bad)
    # 热更新：reload_model 返回 ok 且 source=model-file
    _r = gg.reload_model()
    ok &= check("热更新reload_model", _r.get("ok") is True and gg.MODEL_SOURCE == "model-file", gg.MODEL_SOURCE)

    # ---- 无泄漏泛化审计 ----
    # v257 原断言锁死"整体52.5% / 干净组≤30% / leak>clean"，用来揭穿旧模型(v233字符哈希)靠字形泄漏。
    # v270 神经大脑升级为词级 v2 + 无锚点神经/原型集成门控，整体提升到 72.5%，clean 组(仅4条小样本)
    # 亦达 100%——leak>clean 不再成立，恰恰说明决策不再依赖字形重叠。旧断言已过时，更新为 v270 口径。
    import generalization_audit as ga
    au = ga.audit(gg.PARAPHRASE_SET, gg.MAIN_SET, gg.reliability, gg.normalize, scope="global")
    ok &= check("审计分层完整", all(k in au["bins"] for k in ("leak", "mid", "clean")), list(au["bins"].keys()))
    ok &= check("整体泛化>=65%(v270)", au["overall"]["acc"] >= 65, f"{au['overall']['acc']}%（v270集成提升）")
    ok &= check("clean组不再靠字形泄漏(>=50%)", au["bins"]["clean"]["acc"] >= 50,
                f"clean={au['bins']['clean']['acc']}（小样本，非开放域保证）")
    au2 = ga.audit(gg.PARAPHRASE_SET, gg.MAIN_SET, gg.reliability, gg.normalize, scope="per_action")
    ok &= check("per_action整体>=65%(v270)", au2["overall"]["acc"] >= 65, f"{au2['overall']['acc']}%")

    # ---- 可复用套件：新模型零改框架直接套 ----
    r = demo.guard.self_test(demo.MAIN, demo.HOLDOUT, demo.OOD)
    ok &= check("新模型主集=100%", r["main"]["acc"] == 100, f"{r['main']['acc']}%")
    ok &= check("新模型留出集=100%", r["holdout"]["acc"] == 100, f"{r['holdout']['acc']}%")
    ok &= check("新模型域外检出=100%", r["reliability"]["out_of_domain"]["detection_rate"] == 100, r["reliability"]["out_of_domain"]["detection_rate"])
    print("\n" + ("全部通过" if ok else "存在失败"))
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())

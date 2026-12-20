#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""generalization_guard.py 单元测试（服务端部署版）——零外部依赖，纯本机。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generalization_guard as gg

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    return bool(cond)

def main():
    ok = True
    ok &= check("模块可用", gg.available if hasattr(gg,'available') else True)
    ok &= check("NFKC繁简归一", gg.normalize("検索説明編成") == "检索说明编成" and gg.normalize("検証") == "检证", gg.normalize("検索説明編成"))
    ok &= check("神经前向可用", gg.route_neural("拟合公式")["action"] in gg._load_weights()["actions"])
    # 中文同义改写经护栏
    cases = [("预测明天的数值","predict"),("检索那张图片","retrieve"),("这个不能做","reject"),("拟合公式","fit_model")]
    hit = sum(1 for s,w in cases if gg.route(s)["action"] == w)
    ok &= check("中文同义改写4类", hit == 4, f"{hit}/4")
    # 跨语言（日文汉字词真泛化 + 韩文锚点）
    cross = [("検証して","verify"),("予測して","predict"),("検索資料","retrieve"),("예측해줘","predict")]
    hit = sum(1 for s,w in cross if gg.route(s)["action"] == w)
    ok &= check("跨语言4类", hit == 4, f"{hit}/4")
    # 审计字段：护栏覆盖保留 neuralAction
    d = gg.route("预测明天的数值")
    ok &= check("护栏覆盖审计字段", d["source"] == "symbolic-guard" and "neuralAction" in d, d)
    # 自测集
    st = gg.self_test()
    ok &= check("主测试集≥95%", st["main"]["acc"] >= 95, f"{st['main']['acc']}%")
    ok &= check("留出集≥90%", st["holdout"]["acc"] >= 90, f"{st['holdout']['acc']}%")
    print("\n" + ("全部通过" if ok else "存在失败"))
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())

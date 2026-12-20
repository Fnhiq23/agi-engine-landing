#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""char_cooccur_test.py —— 中文字符共现向量模块单测（v258）。

覆盖：模型落盘/指纹校验/坏模型拒绝、近邻、相似度、共现评估信号、manifest。
零网络、零外部模型；依赖已训练的 char_cooccur.json（由 --train 产出）。
"""
import os, sys, json, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import char_cooccur as cc

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS", name)
    else:
        FAIL += 1
        print("  FAIL", name, detail)


def main():
    print("=== 中文字符共现向量单测 ===")
    # 1. 模型存在 + 指纹校验通过
    p = cc.load()
    check("模型可加载", p.get("schema") == cc.SCHEMA, p.get("schema"))
    check("指纹字段存在", len(p.get("fingerprint", "")) == 64)
    check("向量维度一致", len(p["vectors"]) == p["vocab_size"] and
          all(len(v) == p["cfg"]["dim"] for v in p["vectors"]))

    # 2. 坏模型拒绝（篡改向量 → 指纹不符）
    tmpd = tempfile.mkdtemp()
    bad = os.path.join(tmpd, "bad.json")
    q = json.loads(json.dumps(p))
    q["vectors"][0][0] = q["vectors"][0][0] + 0.123456
    json.dump(q, open(bad, "w", encoding="utf-8"))
    try:
        cc.load(bad)
        check("坏模型被拒绝", False, "篡改后仍加载成功")
    except ValueError as e:
        check("坏模型被拒绝", "指纹" in str(e), str(e))
    shutil.rmtree(tmpd)

    # 3. manifest 只含元数据，不含向量
    m = cc.manifest()
    check("manifest 无向量", "vectors" not in m and "vocab" not in m)

    # 4. 近邻：网络→络 应排第一（构词共现）
    nb = cc.neighbors(["网", "模", "数"], k=6)
    check("网络近邻含络", nb["网"]["in_vocab"] and
          nb["网"]["neighbors"][0]["char"] == "络", nb["网"].get("neighbors"))
    check("模块近邻含型", nb["模"]["neighbors"][0]["char"] == "型", nb["模"].get("neighbors"))
    check("数据近邻含据", nb["数"]["neighbors"][0]["char"] == "据", nb["数"].get("neighbors"))

    # 5. 相似度：共现字对 > 非共现字对
    sim = cc.similarity([("网", "络"), ("神", "络")])
    check("共现对相似度更高", sim["网~络"] > sim["神~络"], sim)

    # 6. 评估：lift > 0（共现信号真实存在）
    ev = cc.evaluate(p)
    check("共现lift>0", ev["lift"] > 0, ev)

    # 7. 诚实边界字段存在
    check("诚实标注存在", "非语义理解" in p.get("honesty", ""))

    print("\n=== 结果: %d PASS / %d FAIL ===" % (PASS, FAIL))
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字符原型模型的离线训练入口（v256）——可注入真实标注数据重训。

用法：
  # 用内置主集训练（初始交付）
  python3.11 train_prototype.py
  # 注入真实标注数据重训（生产更新）：data.json = {"action": ["用户表达", ...], ...}
  python3.11 train_prototype.py --data /path/to/data.json --source "真实反馈-2026Q4"

训练流程：读标注集 → 字符 n-gram TF 原型 → 固化模型文件（含版本/指纹/样本数）
→ 落盘后回读校验指纹 → 打印 manifest。旧模型自动备份为 .bak 可回滚。
零外部模型、零网络、零积分，纯本机 CPU。
"""
import os
import sys
import json
import shutil
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import genguard_kit as kit
import prototype_model as pm
import generalization_guard as gg


def load_dataset(data_path=None):
    """默认用内置主集；--data 注入外部标注 JSON（{action: [表达, ...]}）。"""
    if not data_path:
        return gg.MAIN_SET, "builtin:MAIN_SET"
    with open(data_path, encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict) or not raw:
        raise ValueError("--data 必须是非空 JSON 对象 {action: [表达, ...]}")
    # 校验：action 必须在模型动作集合内，值为非空字符串列表
    allowed = set(gg.KIT.actions)
    cleaned = {}
    for g, arr in raw.items():
        if g not in allowed:
            raise ValueError("未知 action: %s（合法: %s）" % (g, sorted(allowed)))
        if not isinstance(arr, list) or not arr:
            raise ValueError("action %s 的表达列表为空" % g)
        cleaned[g] = [str(s) for s in arr if str(s).strip()]
        if not cleaned[g]:
            raise ValueError("action %s 无有效表达" % g)
    return cleaned, "external:%s" % os.path.basename(data_path)


def count_samples(sets):
    n = 0
    for v in sets.values():
        arr = v if isinstance(v, list) else v['t'] + v['n'] + v['c']
        n += len(arr)
    return n


def train(data_path=None, source=None, sim=0.14, gap=0.03, path=pm.MODEL_PATH):
    sets, default_source = load_dataset(data_path)
    src = source or default_source
    proto = kit.CharPrototype(sim_threshold=sim, gap_threshold=gap)
    proto.fit(sets, gg.KIT.normalize)
    samples = count_samples(sets)
    # 备份旧模型（可回滚）
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    mf = pm.save(proto.protos, gg.KIT.actions, sim, gap, samples, src, path=path)
    # 落盘后回读校验
    back = pm.load(path)
    assert back["fingerprint"] == mf["fingerprint"], "回读指纹不一致"
    return mf, proto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="外部标注 JSON: {action: [表达, ...]}")
    ap.add_argument("--source", help="数据来源标记（写入 manifest）")
    ap.add_argument("--sim", type=float, default=0.14)
    ap.add_argument("--gap", type=float, default=0.03)
    a = ap.parse_args()
    mf, _ = train(a.data, a.source, a.sim, a.gap)
    print("模型已训练并落盘：")
    print(json.dumps(mf, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

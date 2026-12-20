#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字符原型模型的持久化层（v256）——把"运行时从词表现算"变成"版本化模型文件"。

v255 的 CharPrototype 原型在模块加载时从代码内硬编码 MAIN_SET 现算，属于演示态：
改词表要改代码、重启服务，无版本、无校验和、无可注入真实数据的训练入口。
本模块把原型固化为独立模型文件 + manifest（版本/指纹/样本数/来源/阈值），
服务端从文件加载并校验指纹，实现"模型可交付、可回滚、可审计"的部署形态。

诚实边界：模型内容仍是字符 n-gram TF 原型，机制不变（字符共享，非语义理解、
非 AGI）；持久化只是部署形态升级，不改变能力上限。零外部模型/零网络/零积分。
"""
import os
import json
import hashlib
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(HERE, "output", "model")
MODEL_PATH = os.path.join(MODEL_DIR, "char_prototype.json")
SCHEMA = "char_prototype/1"
VERSION = "v256"


def _fingerprint_payload(protos, actions, sim_threshold, gap_threshold,
                         train_samples, source):
    """参与指纹的字段：决定路由行为的全部内容 + 样本来源元数据。"""
    return {
        "schema": SCHEMA,
        "actions": list(actions),
        "protos": {g: dict(c) for g, c in protos.items()},
        "sim_threshold": sim_threshold,
        "gap_threshold": gap_threshold,
        "train_samples": train_samples,
        "source": source,
    }


def compute_fingerprint(payload):
    """对决定模型行为的规范字段做 sha256（sort_keys + ensure_ascii 保证跨语言稳定）。"""
    core = _fingerprint_payload(
        payload["protos"], payload["actions"], payload["sim_threshold"],
        payload["gap_threshold"], payload["train_samples"], payload["source"])
    blob = json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def save(protos, actions, sim_threshold, gap_threshold, train_samples, source,
         path=MODEL_PATH):
    """把原型 Counter 字典固化为版本化模型文件，返回 manifest。"""
    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "train_samples": train_samples,
        "actions": list(actions),
        "sim_threshold": sim_threshold,
        "gap_threshold": gap_threshold,
        "protos": {g: dict(c) for g, c in protos.items()},
    }
    payload["fingerprint"] = compute_fingerprint(payload)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, path)  # 原子写，避免半截文件
    return manifest(path)


def load(path=MODEL_PATH):
    """加载并校验模型文件；指纹不符或 schema 不符则抛错（拒绝加载坏模型）。"""
    if not os.path.exists(path):
        raise FileNotFoundError("模型文件不存在: %s" % path)
    with open(path, encoding="utf-8") as f:
        payload = json.load(f)
    if payload.get("schema") != SCHEMA:
        raise ValueError("模型 schema 不符: %s" % payload.get("schema"))
    want = compute_fingerprint(payload)
    if payload.get("fingerprint") != want:
        raise ValueError("模型指纹校验失败：文件可能被篡改或截断")
    return payload


def manifest(path=MODEL_PATH):
    """只返回元数据，不返回庞大的 protos（供 /api/model/info 可观测）。"""
    p = load(path)
    return {
        "ok": True,
        "version": p["version"],
        "schema": p["schema"],
        "created_at": p["created_at"],
        "source": p["source"],
        "train_samples": p["train_samples"],
        "actions": p["actions"],
        "sim_threshold": p["sim_threshold"],
        "gap_threshold": p["gap_threshold"],
        "fingerprint": p["fingerprint"],
        "path": os.path.relpath(path, HERE),
    }


def exists(path=MODEL_PATH):
    return os.path.exists(path)


if __name__ == "__main__":
    if exists():
        print(json.dumps(manifest(), ensure_ascii=False, indent=2))
    else:
        print("模型文件不存在，请先运行 python3.11 train_prototype.py")

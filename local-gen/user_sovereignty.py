#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""user_sovereignty.py —— 用户主权控制层（v261）。

创始人指令："这个要改，权力应给到用户，深度推进"。
针对 v260 的问题：v260 把"项目绝不下载任何权重、L1/L2 权重由用户设备自备"
写成项目单方面的硬规则——等于 AI 替用户做了决定。本模块纠正这一点：

  决定权、授权权、撤销权全部归用户。项目只提供"机制 + 透明审计"，
  默认安全（default-deny），但任何可选项都由用户显式授权，且随时可撤销。

设计原则（对齐本项目既有治理体系 governance_system.js / unified_authorizer.js 的 humanGate）：
  1. 用户主权：owner = user，所有决策字段由用户授权写入，项目不替用户预置选择。
  2. 默认安全 default-deny：未授权 = 不下载、不加载外部权重、不覆盖档位。
  3. 人类授权闸 human_confirmed：任何授权写入必须 human_confirmed=True（真人明确确认），
     AI/后台自调用一律拒绝（与治理体系"高危动作须人授权"一致）。
  4. 前向失效：撤销后立即生效，每次决策实时读策略文件，不缓存授权结果。
  5. 全程审计：每次授权/撤销/覆盖/知情同意都留痕（谁、何时、改了什么、旧值→新值）。
  6. 诚实：本模块不下载任何权重、不联网、不消耗积分；是否下载/加载由用户设备
     在用户授权下执行；项目只记录决定并提供可审计状态。

用户可决定的决策点（decisions）：
  - allow_model_download  是否授权在本机下载开源权重（默认 False；项目不代为执行）
  - allow_local_load      是否授权加载用户设备上的本地开源权重（默认 False）
  - tier_override         用户覆盖设备档位 None/L0/L1/L2（默认 None=自动探测）
  - model_selection       每类能力选用哪个模型/目录（默认全 None）

用法：
  python3 user_sovereignty.py --show       # 查看当前用户策略
  python3 user_sovereignty.py --selftest   # 自检
"""
import os, sys, json, hashlib, datetime, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TZ = datetime.timezone(datetime.timedelta(hours=8))
VERSION = "v261"
SCHEMA = "user_sovereignty/1"
POLICY_PATH = os.path.join(HERE, "output", "model", "user_policy.json")

# 用户可决定的决策点及其默认值（默认安全）
DEFAULT_DECISIONS = {
    "allow_model_download": False,
    "allow_local_load": False,
    "tier_override": None,
    "model_selection": {"semantic": None, "asr": None, "t2i": None, "t2v": None},
}
DECISION_FIELDS = tuple(DEFAULT_DECISIONS.keys())
ACTIONABLE = ("model.download", "model.local_load", "tier.override", "generate.basic")


def _now():
    return datetime.datetime.now(TZ).isoformat(timespec="seconds")


def _fingerprint(obj):
    """对除 fingerprint 外的策略体计算稳定 SHA256（排序键、保中文）。"""
    body = dict(obj)
    body.pop("fingerprint", None)
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def default_policy():
    """出厂策略：权力归用户，默认安全，无任何预置授权。"""
    p = {
        "schema": SCHEMA, "version": VERSION,
        "created_at": _now(), "updated_at": _now(),
        "owner": "user",
        "principle": (
            "用户主权：决定权/授权权/撤销权归用户；项目只提供机制与透明审计，"
            "默认安全(default-deny)，不替用户预置任何模型选择，不下载/不联网/不消耗积分。"),
        "decisions": json.loads(json.dumps(DEFAULT_DECISIONS)),
        "consent": {"informed": False, "text": "", "at": None, "actor": None},
        "audit": [],
    }
    p["fingerprint"] = _fingerprint(p)
    return p


def load(path=None):
    """实时读取策略文件（不缓存→撤销前向失效）。坏指纹/坏结构 fail-closed 回出厂策略。"""
    path = path or POLICY_PATH
    try:
        with open(path, encoding="utf-8") as f:
            p = json.load(f)
        if not isinstance(p, dict) or p.get("schema") != SCHEMA:
            return default_policy()
        expect = p.get("fingerprint")
        if not expect or expect != _fingerprint(p):
            # 指纹不符：拒绝加载被篡改的策略，回落到默认安全
            return default_policy()
        # 补齐缺失字段（向后兼容）
        for k, v in DEFAULT_DECISIONS.items():
            if k not in p.get("decisions", {}):
                p.setdefault("decisions", {})[k] = json.loads(json.dumps(v))
        return p
    except Exception:
        return default_policy()


def save(policy, path=None):
    """原子写 + 落盘指纹校验。"""
    path = path or POLICY_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    p = dict(policy)
    p["fingerprint"] = _fingerprint(p)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return p


def _audit(policy, actor, action, field, old, new, note=""):
    policy.setdefault("audit", []).append({
        "at": _now(), "actor": str(actor)[:80], "action": action,
        "field": field, "old": old, "new": new, "note": str(note)[:200],
    })
    # 只保留最近 200 条，避免无限增长
    policy["audit"] = policy["audit"][-200:]


def set_decision(field, value, human_confirmed=False, actor="user", note="", path=None):
    """用户授权写入一个决策点。必须 human_confirmed=True，否则 default-deny 拒绝。

    返回 {ok, decision, reason, field, old, new}。AI/后台自调用（无真人确认）一律拒绝。
    """
    if field not in DECISION_FIELDS:
        return {"ok": False, "decision": "deny", "reason": "unknown-field", "field": field}
    if not human_confirmed:
        p = load(path)
        _audit(p, actor, "decision-denied", field, None, value, "human_confirmation_required")
        save(p, path)
        return {"ok": False, "decision": "deny", "reason": "human-confirmation-required",
                "field": field, "note": "须真人明确确认；AI/后台不得自授权"}
    p = load(path)
    old = p["decisions"].get(field)
    p["decisions"][field] = value
    p["updated_at"] = _now()
    _audit(p, actor, "decision", field, old, value, note)
    save(p, path)
    return {"ok": True, "decision": "allow", "field": field, "old": old, "new": value}


def revoke(field, actor="user", note="", path=None):
    """撤销一个决策点到默认安全值。前向失效：下次 guard 实时读即生效。"""
    if field not in DECISION_FIELDS:
        return {"ok": False, "decision": "deny", "reason": "unknown-field", "field": field}
    p = load(path)
    old = p["decisions"].get(field)
    new = json.loads(json.dumps(DEFAULT_DECISIONS[field]))
    p["decisions"][field] = new
    p["updated_at"] = _now()
    _audit(p, actor, "revoke", field, old, new, note or "用户撤销")
    save(p, path)
    return {"ok": True, "decision": "allow", "action": "revoke", "field": field,
            "old": old, "new": new, "note": "已恢复默认安全，立即生效"}


def give_consent(text, human_confirmed=False, actor="user", path=None):
    """用户知情同意：确认理解本地推理/设备资源/数据边界说明。必须真人确认。"""
    if not human_confirmed:
        p = load(path)
        _audit(p, actor, "consent-denied", "consent", None, None, "human_confirmation_required")
        save(p, path)
        return {"ok": False, "decision": "deny", "reason": "human-confirmation-required"}
    p = load(path)
    old = dict(p.get("consent", {}))
    p["consent"] = {"informed": True, "text": str(text)[:600], "at": _now(), "actor": str(actor)[:80]}
    p["updated_at"] = _now()
    _audit(p, actor, "consent", "consent", old.get("informed"), True, text)
    save(p, path)
    return {"ok": True, "decision": "allow", "consent": p["consent"]}


def guard(action, path=None):
    """统一授权闸：default-deny。每次实时读策略，撤销后立即生效（前向失效）。

    返回 {ok, decision, reason, checks}。
      generate.basic    —— 内置能力，始终允许（本机、零外部、零积分）
      model.download    —— 须 allow_model_download 且 consent.informed
      model.local_load  —— 须 allow_local_load 且 consent.informed
      tier.override     —— 须 tier_override 非 None
    """
    p = load(path)
    d = p["decisions"]
    consented = bool(p.get("consent", {}).get("informed"))
    checks = {"action": action, "owner": p.get("owner"), "consent_informed": consented}
    if action == "generate.basic":
        checks["builtin"] = True
        return {"ok": True, "decision": "allow", "reason": "内置能力，本机零外部", "checks": checks}
    if action == "model.download":
        checks["allow_model_download"] = bool(d.get("allow_model_download"))
        ok = checks["allow_model_download"] and consented
        return {"ok": ok, "decision": "allow" if ok else "deny",
                "reason": "用户授权" if ok else "未授权下载或未知情同意（默认拒绝）", "checks": checks}
    if action == "model.local_load":
        checks["allow_local_load"] = bool(d.get("allow_local_load"))
        ok = checks["allow_local_load"] and consented
        return {"ok": ok, "decision": "allow" if ok else "deny",
                "reason": "用户授权" if ok else "未授权加载外部权重或未知情同意（默认拒绝）", "checks": checks}
    if action == "tier.override":
        checks["tier_override"] = d.get("tier_override")
        ok = d.get("tier_override") in ("L0", "L1", "L2")
        return {"ok": ok, "decision": "allow" if ok else "deny",
                "reason": "用户覆盖档位" if ok else "用户未覆盖档位（沿用自动探测）", "checks": checks}
    return {"ok": False, "decision": "deny", "reason": "unknown-action", "checks": checks}


def effective_tier(autodetected, path=None):
    """用户覆盖档位优先；未覆盖则沿用设备自动探测。"""
    g = guard("tier.override", path)
    return g["checks"]["tier_override"] if g["ok"] else autodetected


def can_download(path=None):
    return guard("model.download", path)["ok"]


def can_local_load(path=None):
    return guard("model.local_load", path)["ok"]


def status(path=None):
    """给用户看的当前主权状态（不含敏感信息，可前端展示）。"""
    p = load(path)
    d = p["decisions"]
    return {
        "schema": SCHEMA, "version": VERSION, "at": _now(),
        "owner": p.get("owner"), "principle": p.get("principle"),
        "decisions": d,
        "consent": p.get("consent"),
        "guards": {a: guard(a, path) for a in ACTIONABLE},
        "audit_count": len(p.get("audit", [])),
        "fingerprint": p.get("fingerprint"),
    }


def audit_log(limit=50, path=None):
    p = load(path)
    return list(reversed(p.get("audit", [])))[:limit]


def selftest():
    """自检：默认拒绝/人授权闸/撤销前向失效/审计/坏指纹 fail-closed。"""
    import tempfile
    checks = []
    def ck(name, cond, detail=""):
        checks.append({"name": name, "ok": bool(cond), "detail": str(detail)[:160]})

    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "policy.json")
        # 1. 出厂默认安全
        p = default_policy()
        ck("默认不下载", p["decisions"]["allow_model_download"] is False)
        ck("默认不加载外部权重", p["decisions"]["allow_local_load"] is False)
        ck("默认不覆盖档位", p["decisions"]["tier_override"] is None)
        ck("默认未知情同意", p["consent"]["informed"] is False)
        ck("owner=user", p["owner"] == "user")
        # 2. 默认拒绝闸
        ck("未授权下载拒绝", guard("model.download", fp)["decision"] == "deny")
        ck("内置生图允许", guard("generate.basic", fp)["decision"] == "allow")
        # 3. AI 自授权被拒（human_confirmed=False）
        r = set_decision("allow_model_download", True, human_confirmed=False, actor="ai", path=fp)
        ck("AI自授权被拒", r["decision"] == "deny", r.get("reason"))
        ck("自授权未生效", guard("model.download", fp)["decision"] == "deny")
        # 4. 真人授权生效
        r = set_decision("allow_model_download", True, human_confirmed=True, actor="user", path=fp)
        ck("真人授权成功", r["ok"])
        ck("知情同意前仍拒绝下载", guard("model.download", fp)["decision"] == "deny")
        give_consent("我已了解本地推理使用本机资源", human_confirmed=True, actor="user", path=fp)
        ck("同意后允许下载", guard("model.download", fp)["decision"] == "allow")
        # 5. 档位覆盖
        set_decision("tier_override", "L2", human_confirmed=True, actor="user", path=fp)
        ck("用户覆盖档位生效", effective_tier("L0", fp) == "L2")
        # 6. 撤销前向失效
        rv = revoke("allow_model_download", actor="user", path=fp)
        ck("撤销成功", rv["ok"])
        ck("撤销后立即拒绝（前向失效）", guard("model.download", fp)["decision"] == "deny")
        revoke("tier_override", actor="user", path=fp)
        ck("撤销档位后回自动探测", effective_tier("L0", fp) == "L0")
        # 7. 审计留痕
        al = audit_log(limit=100, path=fp)
        ck("审计含授权", any(a["action"] == "decision" for a in al), "n=%d" % len(al))
        ck("审计含拒绝", any(a["action"] == "decision-denied" for a in al))
        ck("审计含撤销", any(a["action"] == "revoke" for a in al))
        ck("审计含同意", any(a["action"] == "consent" for a in al))
        # 8. 坏指纹 fail-closed
        bad = default_policy(); bad["decisions"]["allow_local_load"] = True; bad["fingerprint"] = "deadbeef"
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(bad, f, ensure_ascii=False)
        ck("坏指纹回落默认安全", load(fp)["decisions"]["allow_local_load"] is False)
        # 9. 指纹一致性
        good = save(default_policy(), fp)
        ck("落盘指纹可校验", good["fingerprint"] == _fingerprint(good))

    passed = sum(1 for c in checks if c["ok"])
    return {"schema": SCHEMA, "version": VERSION, "passed": passed, "total": len(checks),
            "all_ok": passed == len(checks), "checks": checks}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        print(json.dumps(selftest(), ensure_ascii=False, indent=2))
    elif a.show:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(status(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

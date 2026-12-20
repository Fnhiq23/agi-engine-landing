#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""user_sovereignty_test.py —— v262 用户主权控制层端到端单测（含撤回/重做）。"""
import os, sys, json, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import user_sovereignty as us

PASS = []
def check(name, cond, detail=""):
    PASS.append((name, bool(cond), detail))
    print(("  OK  " if cond else " FAIL ") + name + (" | " + str(detail)[:120] if detail else ""))

def main():
    print("=== v262 用户主权控制层单测（含撤回/重做）===")
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "policy.json")
        # 出厂策略
        p = us.default_policy()
        check("owner=user", p["owner"] == "user")
        check("出厂默认全拒绝", not any([
            p["decisions"]["allow_model_download"], p["decisions"]["allow_local_load"],
            p["decisions"]["tier_override"], p["consent"]["informed"]]))
        check("principle 含用户主权", "用户主权" in p["principle"])
        # 落盘+指纹
        us.save(p, fp)
        check("文件已生成", os.path.isfile(fp))
        check("指纹一致", us.load(fp)["fingerprint"] == us._fingerprint(us.load(fp)))
        # AI 自授权
        r = us.set_decision("allow_local_load", True, human_confirmed=False, actor="ai", path=fp)
        check("AI自授权拒绝", r["decision"] == "deny")
        check("自授权未生效", not us.can_local_load(fp))
        # 真人授权 + 知情同意
        us.set_decision("allow_local_load", True, human_confirmed=True, actor="user", path=fp)
        check("授权后未同意仍拒绝", not us.can_local_load(fp))
        us.give_consent("知情同意文本", human_confirmed=True, actor="user", path=fp)
        check("同意后本地加载放行", us.can_local_load(fp))
        check("下载仍未授权", not us.can_download(fp))
        # 档位覆盖
        check("默认不覆盖", us.effective_tier("L0", fp) == "L0")
        us.set_decision("tier_override", "L2", human_confirmed=True, actor="user", path=fp)
        check("用户覆盖L2生效", us.effective_tier("L0", fp) == "L2")
        # 撤销前向失效
        us.revoke("tier_override", actor="user", path=fp)
        check("撤销档位回自动", us.effective_tier("L0", fp) == "L0")
        us.revoke("allow_local_load", actor="user", path=fp)
        check("撤销加载后立即拒绝", not us.can_local_load(fp))
        # 撤回/重做（v262）：最近一次撤销是 allow_local_load，撤回应恢复授权
        st0 = us.status(fp)
        check("状态暴露undo_count", st0["history"]["undo_count"] > 0, st0["history"])
        check("next_undo指向撤销", st0["history"]["next_undo"]["action"] == "revoke", st0["history"]["next_undo"])
        u = us.undo(human_confirmed=True, actor="user", path=fp)
        check("撤回撤销成功", u["ok"], u.get("reason"))
        check("撤回后加载恢复授权", us.can_local_load(fp))
        rd = us.redo(human_confirmed=True, actor="user", path=fp)
        check("重做成功", rd["ok"])
        check("重做后加载回到拒绝", not us.can_local_load(fp))
        # AI 自撤回/自重做被拒
        check("AI自撤回被拒", us.undo(human_confirmed=False, actor="ai", path=fp)["decision"] == "deny")
        check("AI自重做被拒", us.redo(human_confirmed=False, actor="ai", path=fp)["decision"] == "deny")
        # 覆盖档位后撤回
        us.set_decision("tier_override", "L1", human_confirmed=True, actor="user", path=fp)
        check("覆盖L1生效", us.effective_tier("L0", fp) == "L1")
        us.undo(human_confirmed=True, actor="user", path=fp)
        check("撤回覆盖后档位回退", us.effective_tier("L0", fp) == "L0")
        # 新操作使 redo 失效
        us.set_decision("allow_model_download", True, human_confirmed=True, actor="user", path=fp)
        check("新操作后redo失效", us.redo(human_confirmed=True, actor="user", path=fp)["reason"] == "nothing-to-redo")
        # 未知字段/动作
        check("未知字段拒绝", us.set_decision("hack", True, human_confirmed=True, path=fp)["decision"] == "deny")
        check("未知动作拒绝", us.guard("hack", fp)["decision"] == "deny")
        # 审计
        al = us.audit_log(limit=100, path=fp)
        acts = set(a["action"] for a in al)
        check("审计含授权", "decision" in acts, acts)
        check("审计含拒绝", "decision-denied" in acts)
        check("审计含撤销", "revoke" in acts)
        check("审计含同意", "consent" in acts)
        check("审计含撤回", "undo" in acts)
        check("审计含重做", "redo" in acts)
        check("审计含撤回拒绝", "undo-denied" in acts)
        check("审计倒序(最新在前)", al[0]["at"] >= al[-1]["at"])
        # 坏指纹 fail-closed
        bad = us.default_policy(); bad["decisions"]["allow_model_download"] = True; bad["fingerprint"] = "x"
        with open(fp, "w", encoding="utf-8") as f: json.dump(bad, f, ensure_ascii=False)
        check("坏指纹回落安全", not us.load(fp)["decisions"]["allow_model_download"])
        # 篡改结构 fail-closed
        with open(fp, "w", encoding="utf-8") as f: f.write("{bad json")
        check("坏JSON回落安全", us.load(fp)["decisions"]["allow_model_download"] is False)
        # 内置能力始终允许
        check("内置生图不受授权影响", us.guard("generate.basic", fp)["decision"] == "allow")

    # 内置 selftest
    st = us.selftest()
    check("内置 selftest 全过", st["all_ok"], "%d/%d" % (st["passed"], st["total"]))

    ok = sum(1 for _, c, _ in PASS if c)
    print("\n结果: %d/%d 通过" % (ok, len(PASS)))
    return 0 if ok == len(PASS) else 1

if __name__ == "__main__":
    sys.exit(main())

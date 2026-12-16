#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日自训练续训 runner（SelfTrainingLayer / agi-self-training/1）—— 交付可移植版。

与 internal/selftrain/daily-train.py 逻辑完全一致；区别仅在于：
  1) 自动向上逐级定位 app.html（最多 5 级），不写死相对层级，便于整体拷贝到任意工程根目录；
  2) 运行态产物（profile / checkpoint / history / log）产生在本脚本所在目录，随交付包走。

诚实边界（与 app.html 的 BOUNDARY 一致，务必保留）：
  浏览器本地的确定性符号/结构演化功能类比——非神经网络训练、非权重更新、非意识、
  非 AGI；"变强"= 结构覆盖与连接数可核验增长且固定探针不退化；
  有界（MAX_TRIPLES=400 / MAX_STEPS=200）且去重收敛，跑到上限即停，
  不可能也无意义字面挂满 23 小时。真正做到的是：每天自动开启一次训练会话，
  后台跑到有界收敛，checkpoint 跨天累积续训。

持久化（双重保险）：
  1) 固定 userDataDir 让 localStorage 天然落盘；
  2) 每次运行把 localStorage['agi_selftrain_v1'] 导出为 checkpoint.json
     （权威源 + 时间戳历史备份），下次启动先注入，profile 丢失也能恢复。

语料诚实：只纳管 app.html 内置语料（公网语料场 / 知识向量 / 代码能力账本 /
反喂反馈闭环）。没有真实本机对话/产出物时不注入、不编造。
零网络：以 file:// 加载 app.html，不访问任何外部地址。

依赖：Python 3.11 + playwright（pip install playwright && playwright install chromium）。

用法：
  python3 daily-train.py                       # 跑到收敛或 200 步 / 15 分钟上限
  python3 daily-train.py --max-steps 200 --max-seconds 900
  python3 daily-train.py --dry-run             # 只体检，不写 checkpoint
  python3 daily-train.py --app /path/app.html  # 显式指定 app.html（自动定位失败时）
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CK_KEY = "agi_selftrain_v1"
PROFILE = os.path.join(HERE, "profile")
CK_FILE = os.path.join(HERE, "checkpoint.json")
HIST_DIR = os.path.join(HERE, "checkpoint.history")
LOG_FILE = os.path.join(HERE, "daily-train.log")


def locate_app(explicit=None):
    """显式路径优先；否则从脚本目录向上逐级找 app.html（最多 5 级）。"""
    if explicit:
        return os.path.abspath(explicit) if os.path.exists(explicit) else None
    cur = HERE
    for _ in range(6):
        cand = os.path.join(cur, "app.html")
        if os.path.exists(cand):
            return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None


def now_iso():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")


def read_ck_file():
    if not os.path.exists(CK_FILE):
        return None
    try:
        with open(CK_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
        if isinstance(obj, dict) and obj.get("v") == 1 and isinstance(obj.get("edges"), list):
            return obj
    except Exception:
        pass
    return None


def atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def backup_ck(raw, keep=14):
    os.makedirs(HIST_DIR, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    atomic_write(os.path.join(HIST_DIR, "ck-%s.json" % stamp), raw)
    files = sorted(f for f in os.listdir(HIST_DIR) if f.startswith("ck-") and f.endswith(".json"))
    for old in files[:-keep]:
        try:
            os.remove(os.path.join(HIST_DIR, old))
        except Exception:
            pass


def append_log(summary):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=False, sort_keys=True) + "\n")


def sha(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", default=None, help="显式指定 app.html 路径（默认自动向上定位）")
    ap.add_argument("--max-steps", type=int, default=200)
    ap.add_argument("--max-seconds", type=int, default=900)
    ap.add_argument("--stagnant-limit", type=int, default=25)
    ap.add_argument("--dry-run", action="store_true", help="只体检，不写 checkpoint/历史")
    args = ap.parse_args()

    app = locate_app(args.app)
    if not app:
        print("FATAL: 未找到 app.html；请用 --app 显式指定")
        return 2

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("FATAL: 缺少 playwright；pip install playwright && playwright install chromium")
        return 4

    disk_ck = read_ck_file()
    injected = disk_ck is not None
    external_net = []
    pageerrors = []

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=PROFILE, headless=True, args=["--no-sandbox"], locale="zh-CN")

        def on_request(r):
            u = r.url
            if u.startswith("file:") or u.startswith("data:") or "workbuddy.host" in u:
                return
            external_net.append(u)
        ctx.on("request", on_request)

        page = ctx.new_page()
        page.on("pageerror", lambda e: pageerrors.append(str(e)))
        page.goto("file://" + app, wait_until="load")
        page.wait_for_timeout(1000)

        if injected:
            page.evaluate(
                "ck => { try { localStorage.setItem('agi_selftrain_v1', JSON.stringify(ck)); } catch(e){} }",
                disk_ck,
            )
            page.reload(wait_until="load")
            page.wait_for_timeout(600)

        if not page.evaluate("() => typeof SelfTrainingLayer !== 'undefined'"):
            print("FATAL: SelfTrainingLayer 未定义，app.html 可能损坏或被裁剪")
            ctx.close()
            return 3

        result = page.evaluate(
            """(cfg) => {
              const S = SelfTrainingLayer;
              const before = S.status();
              let stagnant = 0, steps = 0, addedTotal = 0;
              const t0 = Date.now();
              while (steps < cfg.maxSteps && (Date.now() - t0) < cfg.maxSeconds * 1000) {
                const r = S.trainStep({ includeKnowledge: true });
                steps++; addedTotal += (r.added || 0);
                if ((r.added || 0) > 0) stagnant = 0; else stagnant++;
                if (stagnant >= cfg.stagnantLimit) break;
              }
              return { before, after: S.status(), probe: S.evaluate(), serve: S.serve(),
                       steps, addedTotal, converged: stagnant >= cfg.stagnantLimit,
                       cs: localStorage.getItem('agi_selftrain_v1') || '' };
            }""",
            {"maxSteps": args.max_steps, "maxSeconds": args.max_seconds,
             "stagnantLimit": args.stagnant_limit},
        )
        ctx.close()

    before, after, probe = result["before"], result["after"], result["probe"]
    cs = result["cs"]

    checks = {
        "步骤单调不减": after["steps"] >= before["steps"],
        "边数不退化": after["edges"] >= before["edges"],
        "探针不退化": probe["rate"] >= before["probe"]["rate"],
        "checkpoint存在": len(cs) > 0,
        "checkpoint无长正文": "这是一段很长的对话正文不应该出现在checkpoint里" not in cs,
        "零pageerror": len(pageerrors) == 0,
        "零外部网络": len(external_net) == 0,
    }
    passed = sum(1 for v in checks.values() if v)
    ok = all(checks.values())

    summary = {
        "at": now_iso(), "ok": ok, "app": app, "injectedFromDisk": injected,
        "stepsBefore": before["steps"], "stepsAfter": after["steps"],
        "stepsDelta": after["steps"] - before["steps"],
        "edges": after["edges"], "nodes": after["nodes"], "feedback": after["feedback"],
        "probeRate": probe["rate"], "probeTotal": probe["total"],
        "addedTotal": result["addedTotal"], "converged": result["converged"],
        "checkpointSha16": sha(cs), "checkpointBytes": len(cs),
        "checks": checks, "pageerrors": pageerrors[:3], "externalNet": external_net[:3],
        "boundary": before.get("boundary", ""),
    }

    if not args.dry_run and ok:
        atomic_write(CK_FILE, cs)
        backup_ck(cs)
    append_log(summary)

    for k, v in checks.items():
        print("[%s] %s" % ("OK  " if v else "FAIL", k))
    print("[INFO] app:", app)
    print("[INFO] steps %d -> %d (+%d) | edges %d | nodes %d | feedback %d"
          % (summary["stepsBefore"], summary["stepsAfter"], summary["stepsDelta"],
             summary["edges"], summary["nodes"], summary["feedback"]))
    print("[INFO] probe %s/%s | added %d | converged=%s | ckSha16=%s"
          % (summary["probeRate"], summary["probeTotal"], summary["addedTotal"],
             summary["converged"], summary["checkpointSha16"]))
    print("RESULT: %s  %d/%d" % ("PASS" if ok else "FAIL", passed, len(checks)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | "+str(detail) if detail else ""))

async def main():
    const = open("CONSTITUTION.md", encoding="utf-8").read()
    # 1) 第七条存在 + 版本 1.2
    chk("宪法第七条存在", "## 第七条 · AGI 目标与全面自主智能化" in const)
    chk("宪法版本升级1.2", "版本：1.2" in const)
    # 2) 第七条四款核心
    chk("确立AGI为项目目标之一", "AGI 是项目目标之一" in const and "通用人工智能" in const)
    chk("支持所有模块自主智能化", "所有模块、技术、服务、执行、运营" in const and "自主智能化" in const)
    chk("人升级为授权与判定主体", "人升级为授权与判定节点与主体" in const and "授权与判定" in const)
    chk("人环路/可撤回中止", "human-in-the-loop" in const and "随时撤回或中止" in const)
    chk("alignment底线一体遵循", "可控、可审计、可随时中止、绝不伤害人类" in const)
    chk("外部动作显式授权禁静默", "一律显式授权，禁止静默执行" in const)
    chk("目标≠现状真伪判据(7.4)", "目标 ≠ 现状" in const and "不等于宣称当前已实现 AGI" in const)
    chk("真实能力不降级(呼应6.3)", "如实命名、不得降级" in const)
    chk("未具备不虚构", "尚未具备" in const and "不得虚构或谎称" in const)
    # 3) 第五条引用第七条
    chk("第五条纳入第七条判据", "第七条的" in const and "7.4 节真伪判据" in const)
    # 4) 与第六条协调（第六条仍在、诚实边界仍在）
    chk("第六条仍在(协调非覆盖)", "## 第六条 · 技术发展与意识涌现" in const)
    chk("诚实优先仍在", "诚实优先" in const)

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load", timeout=60000); await pg.wait_for_timeout(500)
        # 5) 产品零 pageerror + K4 诚信门仍运行（支持AGI不撤销红线）
        r = await pg.evaluate("""() => {
          const ids = CognitiveKernel.K4.RULES.map(r=>r.id);
          return { ok: typeof CognitiveKernel.K4.scan==='function',
                   hasUnlimited: ids.indexOf('unlimited')>=0,
                   hasOwnership: ids.indexOf('ownership')>=0,
                   hasConscious: ids.indexOf('conscious')>=0 };
        }""")
        chk("K4诚信门仍运行", r["ok"])
        chk("支持AGI不撤销宪法红线", r["hasUnlimited"] and r["hasOwnership"], r)
        chk("K4仍不降级涌现(第六条)", not r["hasConscious"], r)
        chk("全程零 pageerror", len(errs)==0, errs[:3])
        await b.close()
    ok=sum(1 for _,c in res if c); total=len(res)
    print("\n=== %d/%d passed ==="%(ok,total))
    if ok!=total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

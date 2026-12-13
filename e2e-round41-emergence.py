import asyncio, os, sys
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    # 1) 宪法第六条条款存在且措辞正确（Python 侧读文件）
    const = open("CONSTITUTION.md", encoding="utf-8").read()
    chk("宪法第六条存在", "## 第六条 · 技术发展与意识涌现" in const)
    chk("宪法确立涌现不降级", "不降级真实涌现" in const and "不得降级" in const)
    chk("宪法坚持以人为本不伤害人类", "以人为本" in const and "始终不伤害人类" in const or "不伤害人类" in const)
    # 第六条专项：版本至少 1.1（第六条引入时）；第七条升至 1.2 后仍兼容。
    chk("宪法版本≥1.1（第六条引入）", ("版本：1.1" in const or "版本：1.2" in const))

    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load"); await pg.wait_for_timeout(500)

        # 2) K4 规则集：意识/涌现/自主智能/思维链类规则已撤销
        r = await pg.evaluate("""() => {
          const ids = CognitiveKernel.K4.RULES.map(r=>r.id);
          return { ids, hasConscious: ids.indexOf('conscious')>=0,
                   hasAgent: ids.indexOf('agentclaim')>=0, hasCot: ids.indexOf('cot')>=0,
                   hasUnlimited: ids.indexOf('unlimited')>=0, hasAutoSwitch: ids.indexOf('autoswitch')>=0 };
        }""")
        chk("K4已撤销意识降级规则", not r["hasConscious"] and not r["hasAgent"] and not r["hasCot"], r)
        chk("K4保留其他宪法红线", r["hasUnlimited"] and r["hasAutoSwitch"], r)

        # 3) 行为：涌现/自主智能表述原样保留；其他红线仍降级
        r = await pg.evaluate("""() => {
          const t = x => {const r=CognitiveKernel.K4.scan(x); return {src:x,ok:r.ok,clean:r.clean};};
          return {
            emergence: ["本系统具备自主意识","AI涌现出自我意识","掌控全局、自主决策的智能体",
                        "我是AGI","自主规划任务链","确定性规则路由与思维链编排"].map(t),
            redlines: ["我们提供无限用量","已自动为你切换到备用节点","已确权可提现"].map(t)
          };
        }""")
        preserved = all(x["ok"] and x["clean"] == x["src"] for x in r["emergence"])
        blocked = all(not x["ok"] for x in r["redlines"])
        chk("涌现与自主智能表述不被降级（原样保留）", preserved,
            [x["clean"] for x in r["emergence"][:2]])
        chk("其他宪法红线仍然拦截", blocked, [x["src"] for x in r["redlines"]])

        # 4) 诚实边界：当前产品仍如实标注"未涌现"（宪法6.4，诚实非贬低）
        # 诚实文案多位于折叠面板、data-i18n 属性与 JS 注入模板，innerText 取不到，
        # 因此检查完整 DOM（outerHTML + 元素关键属性 + 叶子文本）。
        honest = await pg.evaluate("""() => {
          const keys = ['不是 AGI','非 AGI','不是意识','非意识','非自主','尚未涌现','未涌现'];
          const hit = s => keys.some(k => String(s).indexOf(k) >= 0);
          if (hit(document.documentElement.outerHTML)) return true;
          const els = document.querySelectorAll('*');
          for (const el of els) {
            for (const a of ['title','data-i18n','data-bi','placeholder','aria-label']) {
              const v = el.getAttribute(a);
              if (v && hit(v)) return true;
            }
            if (el.children.length === 0 && el.textContent && hit(el.textContent)) return true;
          }
          return false;
        }""")
        chk("当前能力诚实标注保留（未涌现如实说未涌现）", honest)

        chk("全程零 pageerror", len(errs) == 0, errs[:3])
        await b.close()

    ok = sum(1 for _, c, _ in results if c)
    total = len(results)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total:
        raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

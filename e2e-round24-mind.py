import asyncio, os
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        # 自动接受所有 confirm（清空用）
        pg.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await pg.goto(APP, wait_until="domcontentloaded")
        await pg.wait_for_timeout(700)

        # 1) 新方法存在 + DOM 容器存在
        r1 = await pg.evaluate("""() => ({
          render: typeof HyperPool.renderMindList === 'function',
          remove: typeof HyperPool.removeItem === 'function',
          clear: typeof HyperPool.clearAll === 'function',
          list: !!document.getElementById('hpMindList'),
          search: !!document.getElementById('hpMindSearch'),
          count: !!document.getElementById('hpMindCount')
        })""")
        chk("新方法+DOM容器齐备", all(r1.values()), r1)

        # 2) 空池时列表显示空态、不报错
        r2 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          HyperPool.renderMindList();
          const t = document.getElementById('hpMindList').textContent;
          const c = document.getElementById('hpMindCount').textContent;
          return { t: t, c: c };
        }""")
        chk("空池显示空态提示", "空的" in r2["t"] or "empty" in r2["t"].lower(), r2["t"][:80])

        # 3) 写入真实要点后列表可见正文
        r3 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('订阅如何收费', '订阅采用每月 9.9 元的定价方案，含长期记忆。', null);
          fns.forEach(f => HyperPool.pool.functions[f.id] = f);
          HyperPool.renderMindList();
          return {
            html: document.getElementById('hpMindList').innerHTML,
            count: document.getElementById('hpMindCount').textContent,
            n: Object.keys(HyperPool.pool.functions).length
          };
        }""")
        chk("写入后列表出现真实正文", "9.9" in r3["html"] and r3["n"] >= 1, r3["count"])

        # 4) 搜索过滤：命中显示、不命中隐藏
        r4 = await pg.evaluate("""() => {
          const s = document.getElementById('hpMindSearch');
          s.value = '9.9'; HyperPool.renderMindList();
          const hit = document.getElementById('hpMindList').textContent;
          s.value = 'zzz不存在的词'; HyperPool.renderMindList();
          const miss = document.getElementById('hpMindList').textContent;
          s.value = '';
          return { hit: hit, miss: miss };
        }""")
        chk("搜索过滤命中/隐藏", "9.9" in r4["hit"] and ("没有匹配" in r4["miss"] or "no matching" in r4["miss"].lower()), r4["miss"][:60])

        # 5) 单条删除：节点减少、列表同步、簇/超边引用被清理
        r5 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('数据库连接', 'PostgreSQL 连接池设置为 20，用于生产。', null);
          fns.forEach(f => HyperPool.pool.functions[f.id] = f);
          HyperPool.cluster(HyperPool.pool);
          const id = fns[0].id;
          const before = Object.keys(HyperPool.pool.functions).length;
          const hadInCluster = Object.keys(HyperPool.pool.clusters).some(c => HyperPool.pool.clusters[c].members.indexOf(id) >= 0);
          const ok = HyperPool.removeItem(id);
          const after = Object.keys(HyperPool.pool.functions).length;
          const stillInCluster = Object.keys(HyperPool.pool.clusters).some(c => HyperPool.pool.clusters[c].members.indexOf(id) >= 0);
          return { ok, before, after, hadInCluster, stillInCluster };
        }""")
        chk("单条删除生效且清理簇引用", r5["ok"] and r5["after"] == r5["before"] - 1 and not r5["stillInCluster"], r5)

        # 6) 清空：二次确认后池清空、localStorage 快照移除
        r6 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('定价策略', '订阅价格每月 9.9 元。', null);
          fns.forEach(f => HyperPool.pool.functions[f.id] = f);
          HyperPool.persist();
          const before = Object.keys(HyperPool.pool.functions).length;
          const lsBefore = !!localStorage.getItem('agi_hyperpool_v1');
          const ok = HyperPool.clearAll();
          const after = Object.keys(HyperPool.pool.functions).length;
          const lsAfter = !!localStorage.getItem('agi_hyperpool_v1');
          return { ok, before, after, lsBefore, lsAfter };
        }""")
        chk("清空全部生效且移除本地快照", r6["ok"] and r6["before"] > 0 and r6["after"] == 0 and r6["lsBefore"] and not r6["lsAfter"], r6)

        # 7) 取消清空不应删除（拦截 confirm 返回 false）
        r7 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('保留测试', '这条要点应被保留。', null);
          fns.forEach(f => HyperPool.pool.functions[f.id] = f);
          const orig = window.confirm;
          window.confirm = () => false;
          const ok = HyperPool.clearAll();
          window.confirm = orig;
          return { ok, n: Object.keys(HyperPool.pool.functions).length };
        }""")
        chk("取消清空不删除", r7["ok"] == False and r7["n"] >= 1, r7)

        # 8) 双语：清空按钮文案随语言切换
        r8 = await pg.evaluate("""() => {
          const el = Array.from(document.querySelectorAll('#kb-graph button')).find(b => (b.getAttribute('data-bi')||'').indexOf('清空全部') >= 0);
          return el ? el.getAttribute('data-bi') : null;
        }""")
        chk("清空按钮含双语data-bi", r8 and "|" in r8, r8)

        # 9) 权重排序：高权重节点排前面
        r9 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const a = HyperPool.extract('低权重', '这是低权重要点 alpha。', null)[0];
          const b = HyperPool.extract('高权重', '这是高权重要点 beta。', null)[0];
          b.w = 9; b.uses = 9;
          HyperPool.pool.functions[a.id] = a; HyperPool.pool.functions[b.id] = b;
          HyperPool.renderMindList();
          const html = document.getElementById('hpMindList').innerHTML;
          return html.indexOf('beta') < html.indexOf('alpha');
        }""")
        chk("高权重要点排在前面", r9, r9)

        # 10) 零页面错误
        chk("零页面错误", len(errs) == 0, errs[:5])

        ok = sum(1 for _, c, _ in results if c)
        print("\n=== %d/%d PASS ===" % (ok, len(results)))
        await b.close()
        return 0 if ok == len(results) else 1

    return 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

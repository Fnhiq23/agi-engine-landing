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
        await pg.goto(APP, wait_until="domcontentloaded")
        await pg.wait_for_timeout(700)

        # 1) recall 方法存在
        r1 = await pg.evaluate("() => typeof HyperPool.recall === 'function' && typeof HyperPool._tokens === 'function'")
        chk("HyperPool.recall/_tokens 存在", r1, r1)

        # 2) 空池安全：不报错、返回空、绝不虚构
        r2 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          return HyperPool.recall('完全不相关的追问', 4);
        }""")
        chk("空池召回返回空(不虚构)", isinstance(r2, list) and len(r2)==0, r2)

        # 3) 命中召回：写入一条知识后能按问题召回
        r3 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('我的项目用什么数据库', '我的项目使用 PostgreSQL 数据库存储订阅数据。', null);
          const f = fns[0];
          HyperPool.pool.functions[f.id] = f;
          const hit = HyperPool.recall('项目用的数据库是什么', 4);
          return { total: fns.length, hit: hit };
        }""")
        hit = r3.get("hit") or []
        chk("相关知识可被召回", len(hit)>=1 and any("数据库" in str(x.get("body","")) for x in hit), r3)

        # 4) 零重合不召回（不虚构）
        r4 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('数据库选型', '我们使用 PostgreSQL 存储订阅。', null);
          HyperPool.pool.functions[fns[0].id] = fns[0];
          return HyperPool.recall('今天天气怎么样适合出去玩吗', 4);
        }""")
        chk("无关问题不召回(不虚构)", isinstance(r4, list) and len(r4)==0, r4)

        # 5) 命中升温 uses/w 增加
        r5 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('数据库连接', 'PostgreSQL 连接池设置为 20。', null);
          const id = fns[0].id;
          HyperPool.pool.functions[id] = fns[0];
          const before = { uses: fns[0].uses, w: fns[0].w };
          HyperPool.recall('数据库连接池', 4);
          const after = { uses: HyperPool.pool.functions[id].uses, w: HyperPool.pool.functions[id].w };
          return { before, after };
        }""")
        chk("命中后uses/w升温", r5["after"]["uses"]>r5["before"]["uses"] and r5["after"]["w"]>=r5["before"]["w"], r5)

        # 6) buildPersonalContext 注入总池知识（真实命中时）
        r6 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('订阅如何收费', '订阅采用每月 9.9 元的定价方案。', null);
          HyperPool.pool.functions[fns[0].id] = fns[0];
          GAME.memories = [];
          window.chatRecallSources = [];
          chatRecallSources = [];
          return buildPersonalContext('订阅定价是多少钱', {lang:'zh'});
        }""")
        chk("personal上下文注入总池知识", ("长期知识沉淀" in r6 and "9.9" in r6), r6[:300])

        # 7) 无命中时不出现总池段落（不注入空壳）
        r7 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('订阅如何收费', '订阅采用每月 9.9 元的定价方案。', null);
          HyperPool.pool.functions[fns[0].id] = fns[0];
          GAME.memories = [];
          return buildPersonalContext('今天晚饭吃什么好', {lang:'zh'});
        }""")
        chk("无命中不注入空壳段落", "长期知识沉淀" not in r7, r7[:200])

        # 8) 回执写入 chatRecallSources
        r8 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('项目前端框架', '前端使用 React 框架构建。', null);
          HyperPool.pool.functions[fns[0].id] = fns[0];
          GAME.memories = [];
          chatRecallSources = [];
          const ctx = buildPersonalContext('前端用什么框架', {lang:'zh'});
          return { ctx: ctx, sources: chatRecallSources.slice() };
        }""")
        chk("回执记录总池来源", any("知识沉淀" in str(s.get("title","")) for s in r8["sources"]), r8["sources"])

        # 9) 双语：英文 personal 用英文标题
        r9 = await pg.evaluate("""() => {
          HyperPool.pool = HyperPool._empty();
          const fns = HyperPool.extract('deployment framework', 'The frontend uses React framework.', null);
          HyperPool.pool.functions[fns[0].id] = fns[0];
          GAME.memories = [];
          return buildPersonalContext('which frontend framework', {lang:'en'});
        }""")
        chk("英文上下文用英文标题", "LONG-TERM KNOWLEDGE" in r9, r9[:200])

        # 10) 零页面错误
        chk("零页面错误", len(errs)==0, errs[:5])

        ok = sum(1 for _,c,_ in results if c)
        print("\n=== %d/%d PASS ===" % (ok, len(results)))
        await b.close()
        return 0 if ok==len(results) else 1

    return 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

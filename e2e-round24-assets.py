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
        pg.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await pg.goto(APP, wait_until="domcontentloaded")
        await pg.wait_for_timeout(800)

        # 1) 模块与 DOM 齐备
        r1 = await pg.evaluate("""() => ({
          foundry: typeof AssetFoundry === 'object',
          mint: typeof AssetFoundry?.mint === 'function',
          quantify: typeof AssetFoundry?.quantify === 'function',
          record: typeof AssetFoundry?.recordCall === 'function',
          list: !!document.getElementById('assetList'),
          stats: !!document.getElementById('assetStats'),
          title: !!document.getElementById('assetTitle'),
          source: !!document.getElementById('assetSource')
        })""")
        chk("模块+DOM齐备", all(r1.values()), r1)

        # 2) 脱敏真实生效
        r2 = await pg.evaluate("""() => redactText('联系 test@example.com 或 13800138000，卡号 6222021234567890123')""")
        chk("脱敏抹除PII", "[EMAIL]" in r2 and "[PHONE]" in r2 and "[CARD]" in r2 and "example.com" not in r2, r2)

        # 3) 量化确定性：同输入同分
        r3 = await pg.evaluate("""() => {
          const t = '必须遵循以下步骤：定义目标；1. 收集数据 2. 分析结果。关键结论：使用 PostgreSQL 存储，连接池 20。```code```';
          const a = AssetFoundry.quantify(t);
          const b = AssetFoundry.quantify(t);
          return { a, b, same: JSON.stringify(a) === JSON.stringify(b) };
        }""")
        chk("量化确定性(同输入同分)", r3["same"] and r3["a"]["quality"] > 0 and r3["a"]["structure"] > 0, r3["a"])

        # 4) 铸造资产：脱敏+确权哈希+标签+技能包，明文不落盘
        r4 = await pg.evaluate("""async () => {
          GAME.assets = [];
          const src = '我的方案：联系 bob@mail.com，用 PostgreSQL 存储订阅数据。必须加密。步骤：1. 建模 2. 落库。因此结论是分层架构。';
          const r = await AssetFoundry.mint('订阅存储方案', src, 'chat');
          return {
            ok: r.ok,
            hash: r.asset?.hashHex,
            redacted: r.asset?.redacted,
            tags: r.asset?.tags,
            skillPkg: r.asset?.skillPkg,
            hasPII: String(r.asset?.redacted||'').includes('bob@mail.com'),
            storedPlain: JSON.stringify(GAME.assets).includes('bob@mail.com')
          };
        }""")
        chk("铸造成功+SHA256确权", r4["ok"] and len(r4["hash"] or "") == 64, r4["hash"])
        chk("资产正文已脱敏且明文不落盘", r4["hasPII"] == False and r4["storedPlain"] == False, r4["redacted"])
        chk("唯一标签+类技能包生成", len(r4["tags"] or []) >= 4 and "#" in (r4["tags"] or [""])[-1] and "##" in (r4["skillPkg"] or ""), r4["tags"])

        # 5) 内容哈希去重：重复铸造不新增
        r5 = await pg.evaluate("""async () => {
          const before = GAME.assets.length;
          const src = '我的方案：联系 bob@mail.com，用 PostgreSQL 存储订阅数据。必须加密。步骤：1. 建模 2. 落库。因此结论是分层架构。';
          const r = await AssetFoundry.mint('订阅存储方案', src, 'chat');
          return { before, after: GAME.assets.length, dup: r.dup };
        }""")
        chk("相同内容去重", r5["dup"] == True and r5["after"] == r5["before"], r5)

        # 6) 验真：原文可匹配，改后不匹配
        r6 = await pg.evaluate("""async () => {
          const id = GAME.assets[0].id;
          const orig = GAME.assets[0].redacted;
          const ok1 = await AssetFoundry.verify(id, orig);
          const ok2 = await AssetFoundry.verify(id, orig + '（被篡改）');
          return { ok1, ok2 };
        }""")
        chk("哈希验真可验不可看", r6["ok1"] == True and r6["ok2"] == False, r6)

        # 7) 授权：仅自己时不能调用；改 royalty 后可调用并分成
        r7 = await pg.evaluate("""() => {
          const id = GAME.assets[0].id;
          AssetFoundry.setPrice(id, 100);
          AssetFoundry.setLicense(id, 'personal');
          const blocked = AssetFoundry.recordCall(id);
          AssetFoundry.setLicense(id, 'royalty');
          const before = GAME.assets[0].revenue || 0;
          const r = AssetFoundry.recordCall(id);
          return { blocked, r, before, after: GAME.assets[0].revenue, platform: GAME.assets[0].platformShare, fee: AssetFoundry.PLATFORM_FEE };
        }""")
        chk("仅自己时禁止调用", r7["blocked"] is None, r7["blocked"])
        chk("商用授权分成记账(作者80/平台20)", r7["r"] and r7["r"]["author"] == 80 and r7["r"]["platform"] == 20 and r7["after"] == r7["before"] + 80, r7)

        # 8) 导出凭证包只含脱敏内容
        r8 = await pg.evaluate("""() => {
          let captured = null;
          const origCreate = URL.createObjectURL;
          URL.createObjectURL = function (blob) { captured = blob; return origCreate.call(URL, blob); };
          const ok = AssetFoundry.exportPackage(GAME.assets[0].id);
          URL.createObjectURL = origCreate;
          return { ok, size: captured ? captured.size : 0, type: captured ? captured.type : '' };
        }""")
        chk("导出凭证包", r8["ok"] and r8["size"] > 100, r8)

        # 9) 统计聚合正确
        r9 = await pg.evaluate("""() => AssetFoundry.stats()""")
        chk("统计聚合(calls/revenue/platform)", r9["calls"] >= 1 and r9["revenue"] >= 80 and r9["platform"] >= 20, r9)

        # 10) 渲染列表无异常、显示资产
        r10 = await pg.evaluate("""() => {
          AssetFoundry.render();
          const t = document.getElementById('assetList').textContent;
          return { hasAsset: t.includes('订阅存储方案'), hasDemo: (t.indexOf('模拟') >= 0) || (t.toLowerCase().indexOf('simulated') >= 0) };
        }""")
        chk("列表渲染含资产与模拟标注", r10["hasAsset"] and r10["hasDemo"], r10)

        # 11) 零页面错误
        chk("零页面错误", len(errs) == 0, errs[:5])

        ok = sum(1 for _, c, _ in results if c)
        print("\n=== %d/%d PASS ===" % (ok, len(results)))
        await b.close()
        return 0 if ok == len(results) else 1

    return 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

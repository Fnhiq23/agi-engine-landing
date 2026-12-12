import asyncio, os, json, hashlib
from playwright.async_api import async_playwright

VERIFY = "file://" + os.path.abspath("verify.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

def pkg_for(text, title="凭证", rv=2, tamper=False):
    import re
    s = text
    s = re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '[EMAIL]', s)
    s = re.sub(r'\b\d{17}[\dXx]\b', '[ID]', s)
    s = re.sub(r'\b\d{16,19}\b', '[CARD]', s)
    s = re.sub(r'1[3-9]\d{9}', '[PHONE]', s)
    h = hashlib.sha256(s.encode('utf-8')).hexdigest()
    stored = s + "（被篡改）" if tamper else s
    return {
        "format": "agi-asset-v1",
        "asset": {
            "title": title, "type": "deliverable", "rv": rv,
            "redacted": stored, "hashHex": h,
            "quant": {"quality": 70, "scarcity": 50, "structure": 40, "reuse": 1, "composite": 62},
            "license": "cc", "suggestedPrice": 30
        }
    }

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs, reqs = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(VERIFY, wait_until="load")
        await pg.wait_for_timeout(250)

        # 1) 批量区 DOM/函数/多选属性齐备
        r1 = await pg.evaluate("""() => ({
          card: !!document.getElementById('batchCard'),
          dz: !!document.getElementById('batchDropzone'),
          multi: document.getElementById('batchFileInput').multiple,
          fns: typeof loadBatchFiles==='function' && typeof analyzePackage==='function' && typeof doBatchVerify==='function' && typeof clearBatch==='function'
        })""")
        chk("批量区DOM+多选+函数齐备", all(r1.values()), r1)

        # 2) 批量导入 3 个：2 自洽 + 1 篡改
        p1 = pkg_for("订阅存储方案：用 PostgreSQL 存订阅数据。联系 a@b.com。", title="订阅方案")
        p2 = pkg_for("知识图谱构建：实体抽取与关系对齐。步骤一二三。", title="知识图谱")
        p3 = pkg_for("被改动的凭证原文内容，哈希对不上。", title="坏凭证", tamper=True)
        r2 = await pg.evaluate("""async (items) => {
          BATCH = []; BATCH_SEL = -1;
          for (const it of items) {
            const r = await analyzePackage(JSON.stringify(it.pkg));
            BATCH.push({ name:it.name, ok:r.ok, stage:r.stage, computed:r.computed||'', selfOK:r.selfOK||false, asset:r.asset||null, pkg:r.pkg||null });
          }
          renderBatch();
          return {
            n: BATCH.length,
            count: document.getElementById('batchCount').textContent,
            rows: document.querySelectorAll('#batchList .batch-row').length,
            okBadges: document.querySelectorAll('#batchList .st-ok').length,
            badBadges: document.querySelectorAll('#batchList .st-bad').length,
            headShown: !document.getElementById('batchHead').hidden
          };
        }""", [{"name":"a.json","pkg":p1},{"name":"b.json","pkg":p2},{"name":"c.json","pkg":p3}])
        chk("批量3条全部入列", r2["n"]==3 and r2["rows"]==3 and r2["headShown"], r2)
        chk("2自洽+1篡改标记正确", r2["okBadges"]==2 and r2["badBadges"]==1, {"ok":r2["okBadges"],"bad":r2["badBadges"]})
        chk("汇总计数含2自洽1篡改", "2" in r2["count"] and "1" in r2["count"], r2["count"][:80])

        # 3) 无效包（错误格式 + 非JSON）标记
        r3 = await pg.evaluate("""async () => {
          BATCH = [];
          let r1 = await analyzePackage('{bad json');
          let r2 = await analyzePackage(JSON.stringify({format:'wrong',asset:{}}));
          BATCH.push({name:'bad1.json',ok:r1.ok,stage:r1.stage,computed:'',selfOK:false,asset:null,pkg:null});
          BATCH.push({name:'bad2.json',ok:r2.ok,stage:r2.stage,computed:'',selfOK:false,asset:null,pkg:null});
          renderBatch();
          return { warns: document.querySelectorAll('#batchList .st-warn').length,
                   textures: document.getElementById('batchList').textContent };
        }""")
        chk("无效包标为warn", r3["warns"]==2, r3["warns"])
        chk("无效原因可见", "JSON" in r3["textures"] or "格式" in r3["textures"], r3["textures"][:80])

        # 4) 选中第1条做原文验真通过
        await pg.evaluate("""async (items) => {
          BATCH = [];
          for (const it of items) {
            const r = await analyzePackage(JSON.stringify(it));
            BATCH.push({name:'x.json',ok:r.ok,stage:r.stage,computed:r.computed||'',selfOK:r.selfOK||false,asset:r.asset||null,pkg:r.pkg||null});
          }
          renderBatch(); selectBatch(0);
        }""", [p1, p2])
        r4 = await pg.evaluate("""async () => ({
          wrapShown: !document.getElementById('batchVerifyWrap').hidden,
          sel: document.getElementById('batchSelInfo').textContent
        })""")
        chk("选中后验真区展开", r4["wrapShown"] and "订阅方案" in r4["sel"], r4["sel"][:60])
        orig = "订阅存储方案：用 PostgreSQL 存订阅数据。联系 a@b.com。"
        r5 = await pg.evaluate("""async (orig) => {
          document.getElementById('batchOrigInput').value = orig;
          await doBatchVerify();
          var r=document.getElementById('bvres'); return {cls:r.className,msg:r.textContent};
        }""", orig)
        chk("批量原文验真通过", "ok" in r5["cls"] and "通过" in r5["msg"], r5["cls"])

        # 5) 错误原文验真失败
        r6 = await pg.evaluate("""async () => {
          document.getElementById('batchOrigInput').value = '一段完全无关的其它内容，故意制造不匹配的结果。';
          await doBatchVerify();
          var r=document.getElementById('bvres'); return {cls:r.className,msg:r.textContent};
        }""")
        chk("批量错误原文验真失败", "bad" in r6["cls"], r6["cls"])

        # 6) 取消验真
        await pg.evaluate("cancelBatchVerify()")
        r7 = await pg.evaluate("""() => ({ hidden: document.getElementById('batchVerifyWrap').hidden, sel: (typeof BATCH_SEL!=='undefined'?BATCH_SEL:'n/a') })""")
        chk("取消验真收起", r7["hidden"] is True and r7["sel"] == -1, r7)

        # 7) 清空列表
        await pg.evaluate("clearBatch()")
        r8 = await pg.evaluate("""() => ({
          n: BATCH.length,
          rows: document.querySelectorAll('#batchList .batch-row').length,
          headHidden: document.getElementById('batchHead').hidden
        })""")
        chk("清空列表生效", r8["n"]==0 and r8["rows"]==0 and r8["headHidden"], r8)

        # 8) 单包路径未被批量破坏
        r9 = await pg.evaluate("""async (txt) => {
          await importPackageText(txt);
          var r=document.getElementById('pres');
          return {cls:r.className,msg:r.textContent,imp:!!IMP};
        }""", json.dumps(p1, ensure_ascii=False))
        chk("单包路径仍正常", "ok" in r9["cls"] and r9["imp"], r9["cls"])

        # 9) 双语
        await pg.evaluate("toggleLang()")
        r10 = await pg.evaluate("""() => ({h:document.getElementById('hBatch').textContent, dz:document.getElementById('batchDzMain').textContent})""")
        chk("批量区双语切换", "Batch verification" in r10["h"] and "Drop multiple" in r10["dz"], r10)
        await pg.evaluate("toggleLang()")

        # 10) 零网络
        net = [u for u in reqs if u.startswith("http://") or u.startswith("https://")]
        chk("零网络请求", len(net)==0, net[:3])

        # 11) 零错误
        chk("零页面错误", len(errs)==0, errs[:3])

        passed = sum(1 for _,c,_ in results if c)
        print("\n=== %d/%d 通过 ===" % (passed, len(results)))
        if passed != len(results):
            raise SystemExit(1)
        await b.close()

asyncio.run(main())

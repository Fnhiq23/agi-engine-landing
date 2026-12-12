import asyncio, os, json, hashlib
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
VERIFY = "file://" + os.path.abspath("verify.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

def make_package(text="订阅存储方案：用 PostgreSQL 存储订阅数据，连接池 20。联系 carol@mail.com。", rv=2):
    # 用与 app.html v2 相同的脱敏规则本地构造包，hashHex = SHA-256(红acted) — UTF-8
    import re
    s = text
    s = re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '[EMAIL]', s)
    s = re.sub(r'\b\d{17}[\dXx]\b', '[ID]', s)
    s = re.sub(r'\b\d{16,19}\b', '[CARD]', s)
    s = re.sub(r'1[3-9]\d{9}', '[PHONE]', s)
    h = hashlib.sha256(s.encode('utf-8')).hexdigest()
    return {
        "format": "agi-asset-v1",
        "exportedAt": "2026-12-13T00:00:00.000Z",
        "asset": {
            "id": "test-id", "title": "订阅存储方案", "type": "deliverable", "rv": rv,
            "redacted": s, "hashHex": h, "tags": ["质量问题A", "#abcdef12"],
            "quant": {"quality": 72, "scarcity": 55, "structure": 40, "reuse": 2, "composite": 63},
            "skillPkg": "...", "license": "cc", "suggestedPrice": 39, "calls": 5, "createdAt": 1765400000000
        }
    }, s, h

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        reqs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(VERIFY, wait_until="load")
        await pg.wait_for_timeout(300)

        # 1) DOM/函数齐备
        r1 = await pg.evaluate("""() => ({
          card: !!document.getElementById('importCard'),
          drop: !!document.getElementById('dropzone'),
          file: !!document.getElementById('fileInput'),
          fn: typeof importPackageText === 'function' && typeof doVerifyImported === 'function' && typeof redactForRv === 'function'
        })""")
        chk("导入区DOM+函数齐备", all(r1.values()), r1)

        # 2) 正确包 → 自洽校验通过
        pkg, red, h = make_package()
        r2 = await pg.evaluate("""async (txt) => {
          await importPackageText(txt);
          var r=document.getElementById('pres');
          return { cls:r.className, msg:r.textContent, info:document.getElementById('pkgInfo').textContent,
                   rowHidden:document.getElementById('pkgVerifyRow').hidden };
        }""", json.dumps(pkg, ensure_ascii=False))
        chk("正确包自洽校验通过", "ok" in r2["cls"] and "未被篡改" in r2["msg"], r2["cls"])
        chk("包信息已展示", "订阅存储方案" in r2["info"] and h[:12] in r2["info"] and "质量" in r2["info"], r2["info"][:80])
        chk("原文验真入口展开", r2["rowHidden"] is False)

        # 3) 篡改 redacted → 自洽失败
        bad = json.loads(json.dumps(pkg)); bad["asset"]["redacted"] = red + "（被植入一句话）"
        r3 = await pg.evaluate("""async (txt) => { await importPackageText(txt); var r=document.getElementById('pres'); return {cls:r.className,msg:r.textContent}; }""", json.dumps(bad, ensure_ascii=False))
        chk("篡改正文校验失败", "bad" in r3["cls"] and "篡改" in r3["msg"], r3["cls"])

        # 4) 篡改 hashHex → 自洽失败
        bad2 = json.loads(json.dumps(pkg)); bad2["asset"]["hashHex"] = "0" * 64
        r4 = await pg.evaluate("""async (txt) => { await importPackageText(txt); var r=document.getElementById('pres'); return {cls:r.className,msg:r.textContent}; }""", json.dumps(bad2, ensure_ascii=False))
        chk("篡改哈希校验失败", "bad" in r4["cls"], r4["cls"])

        # 5) 错误 format 拒绝
        badfmt = json.loads(json.dumps(pkg)); badfmt["format"] = "wrong-format"
        r5 = await pg.evaluate("""async (txt) => { await importPackageText(txt); var r=document.getElementById('pres'); return {cls:r.className,msg:r.textContent}; }""", json.dumps(badfmt, ensure_ascii=False))
        chk("错误格式被拒绝", "格式不符" in r5["msg"] or "Wrong format" in r5["msg"], r5["msg"][:50])

        # 6) 非 JSON 友好提示
        r6 = await pg.evaluate("""async () => { await importPackageText('not json at all'); var r=document.getElementById('pres'); return r.textContent; }""")
        chk("非JSON友好提示", "JSON" in r6, r6[:50])

        # 7) 结构不完整拒绝（hashHex 非法）
        badstruct = json.loads(json.dumps(pkg)); del badstruct["asset"]["hashHex"]
        r7 = await pg.evaluate("""async (txt) => { await importPackageText(txt); return document.getElementById('pres').textContent; }""", json.dumps(badstruct, ensure_ascii=False))
        chk("结构不完整被拒绝", "结构不完整" in r7 or "Incomplete" in r7, r7[:50])

        # 8) 原文验真通过（用原文，rv=2 规则）
        await pg.evaluate("""async (txt) => { await importPackageText(txt); }""", json.dumps(pkg, ensure_ascii=False))
        original = "订阅存储方案：用 PostgreSQL 存储订阅数据，连接池 20。联系 carol@mail.com。"
        r8 = await pg.evaluate("""async (orig) => {
          document.getElementById('pkgOrigInput').value = orig;
          await doVerifyImported();
          var r=document.getElementById('pvres');
          return {cls:r.className, msg:r.textContent};
        }""", original)
        chk("原文验真通过", "ok" in r8["cls"] and "通过" in r8["msg"], r8["cls"])

        # 9) 错误原文验真失败
        r9 = await pg.evaluate("""async () => {
          document.getElementById('pkgOrigInput').value = '完全不相关的另一段内容，用来故意制造不匹配。';
          await doVerifyImported();
          var r=document.getElementById('pvres');
          return {cls:r.className, msg:r.textContent};
        }""")
        chk("错误原文验真失败", "bad" in r9["cls"], r9["cls"])

        # 10) 清除导入
        await pg.evaluate("clearImported()")
        r10 = await pg.evaluate("""() => ({
          info: document.getElementById('pkgInfo').textContent,
          hidden: document.getElementById('pkgVerifyRow').hidden
        })""")
        chk("清除导入生效", r10["info"] == "" and r10["hidden"] is True, r10)

        # 11) 双语切换
        await pg.evaluate("toggleLang()")
        r11 = await pg.evaluate("""() => ({
          h: document.getElementById('hImport').textContent,
          lang: document.documentElement.lang
        })""")
        chk("导入区双语切换", "Verify a receipt package" in r11["h"] and r11["lang"] == "en", r11)
        await pg.evaluate("toggleLang()")  # 切回

        # 12) 零网络请求（无 XHR/fetch，仅 file:// 导航）
        net = [u for u in reqs if u.startswith("http://") or u.startswith("https://")]
        chk("零网络请求", len(net) == 0, net[:3])

        # 13) 零页面错误
        chk("零页面错误", len(errs) == 0, errs[:3])

        passed = sum(1 for _, c, _ in results if c)
        print("\n=== %d/%d 通过 ===" % (passed, len(results)))
        if passed != len(results):
            raise SystemExit(1)
        await b.close()

asyncio.run(main())

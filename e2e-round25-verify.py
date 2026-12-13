import asyncio, os, json, base64
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
VERIFY = "file://" + os.path.abspath("verify.html")
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

def b64url_decode(s):
    s = s.replace('-', '+').replace('_', '/')
    while len(s) % 4: s += '='
    return base64.b64decode(s).decode('utf-8')

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="domcontentloaded")
        await pg.wait_for_timeout(800)

        # 1) 模块/DOM/QR库齐备
        r1 = await pg.evaluate("""() => ({
          qr: typeof qrcode === 'function',
          cred: typeof AssetFoundry?.credentialCard === 'function',
          shareUrl: typeof AssetFoundry?.shareUrl === 'function',
          makeQR: typeof AssetFoundry?.makeQR === 'function',
          showShare: typeof AssetFoundry?.showShare === 'function',
          b64url: typeof AssetFoundry?.b64url === 'function'
        })""")
        chk("模块+QR库齐备", all(r1.values()), r1)

        # 2) 铸造一个资产，生成凭证卡（哈希+摘要+量化+声明，无原文）
        r2 = await pg.evaluate("""async () => {
          GAME.assets = [];
          const src = '订阅存储方案：联系 carol@mail.com，用 PostgreSQL 存储订阅数据，连接池 20。必须加密。步骤：1. 建模 2. 落库。结论：分层架构。';
          const r = await AssetFoundry.mint('订阅存储方案', src, 'chat');
          const a = GAME.assets[0];
          const card = AssetFoundry.credentialCard(a);
          return { ok:r.ok, card, hash:a.hashHex, redacted:a.redacted };
        }""")
        card = r2["card"]
        chk("凭证卡含哈希+声明", card.get("f")=="agi-cred-v1" and len(card.get("h",""))==64 and "q" in card and "l" in card, {"f":card.get("f"),"h":card.get("h","")[:12]})
        chk("凭证卡无原文邮箱", "carol@mail.com" not in json.dumps(card, ensure_ascii=False), "card has no raw PII")
        chk("凭证卡摘要已脱敏", "[EMAIL]" in card.get("r","") and "carol@mail.com" not in card.get("r",""), card.get("r","")[:80])

        # 3) shareUrl：verify.html#c=<base64url>，长度可控（二维码可扫）
        r3 = await pg.evaluate("""() => {
          const a = GAME.assets[0];
          const url = AssetFoundry.shareUrl(a.id);
          return { url, len: url.length, hashFrag: url.includes('#c=') };
        }""")
        url = r3["url"]
        chk("分享链接用hash片段", "verify.html#c=" in url and r3["hashFrag"], url[:60])
        chk("链接长度可控", r3["len"] < 1600, r3["len"])

        # 4) base64url 往返：Python 解码得到相同凭证卡
        payload = url.split('#c=',1)[1]
        decoded = b64url_decode(payload)
        obj = json.loads(decoded)
        chk("base64url往返一致", obj.get("h")==r2["hash"] and obj.get("t")=="订阅存储方案", {"h":obj.get("h","")[:12]})

        # 5) 二维码 dataURL 可生成（image/svg+xml）
        r5 = await pg.evaluate("""() => {
          const d = AssetFoundry.makeQR(GAME.assets[0] ? AssetFoundry.shareUrl(GAME.assets[0].id) : 'x');
          return { ok: d.startsWith('data:image/svg+xml'), len: d.length };
        }""")
        chk("二维码dataURL生成", r5["ok"] and r5["len"]>500, {"len":r5["len"]})

        # 6) 分享面板 DOM + 按钮
        r6 = await pg.evaluate("""() => {
          AssetFoundry.showShare(GAME.assets[0].id);
          const m = document.getElementById('assetShareMask');
          return { mask: !!m, qr: !!m?.querySelector('img'), url: !!(document.getElementById('assetShareUrl')||{}).value, btns: m?.querySelectorAll('button').length||0 };
        }""")
        chk("分享面板DOM完整", r6["mask"] and r6["qr"] and r6["url"] and r6["btns"]>=2, r6)
        await pg.evaluate("() => { const m=document.getElementById('assetShareMask'); if(m) m.remove(); }")

        # ===== 验真页链路（独立打开 verify.html#c=payload）=====
        vpg = await b.new_page()
        verrs = []
        vpg.on("pageerror", lambda e: verrs.append(str(e)))
        await vpg.goto(VERIFY + "#c=" + payload, wait_until="domcontentloaded")
        await vpg.wait_for_timeout(500)

        # 7) 验真页解析凭证并展示
        r7 = await vpg.evaluate("""() => ({
          title: document.getElementById('certTitle').textContent,
          hash: document.getElementById('kHash').textContent,
          emptyHidden: document.getElementById('emptyView').hidden,
          certShown: !document.getElementById('certView').hidden,
          quantRows: document.querySelectorAll('#quantBox .bar-row').length
        })""")
        chk("验真页解析展示", r7["title"]=="订阅存储方案" and r7["hash"]==r2["hash"] and r7["emptyHidden"] and r7["certShown"] and r7["quantRows"]>=5, r7)

        # 8) 原文验真通过（粘贴原文→同款脱敏→SHA256→比对）
        src = '订阅存储方案：联系 carol@mail.com，用 PostgreSQL 存储订阅数据，连接池 20。必须加密。步骤：1. 建模 2. 落库。结论：分层架构。'
        await vpg.fill("#origInput", src)
        await vpg.click("#verifyBtn")
        await vpg.wait_for_timeout(500)
        r8 = await vpg.evaluate("""() => ({ cls: document.getElementById('vres').className, txt: document.getElementById('vres').textContent })""")
        chk("原文验真通过", "ok" in r8["cls"] and "验真通过" in r8["txt"], r8["txt"][:60])

        # 9) 篡改原文验真失败
        await vpg.fill("#origInput", "完全不同的内容，与这张凭证没有任何关系，随便写一段长文字来测试。")
        await vpg.click("#verifyBtn")
        await vpg.wait_for_timeout(500)
        r9 = await vpg.evaluate("""() => ({ cls: document.getElementById('vres').className, txt: document.getElementById('vres').textContent })""")
        chk("篡改原文验真失败", "bad" in r9["cls"] and "不匹配" in r9["txt"], r9["txt"][:60])

        # 10) 脱敏规则与生成端一致（v2：身份证完整命中，不被手机号截断）
        r10 = await vpg.evaluate("""() => ({
          v2: redactText('邮箱 a@b.com 电话 13912345678 身份证 110101199001011234'),
          v1: redactTextV1('身份证 110101199001011234'),
          cardRv: (CARD||{}).rv
        })""")
        chk("验真页脱敏v2同款", "[EMAIL]" in r10["v2"] and "[PHONE]" in r10["v2"] and "[ID]" in r10["v2"] and "110101" not in r10["v2"], r10["v2"])
        chk("凭证带rv版本标记", r10["cardRv"]==2, r10["cardRv"])

        # 11) 诚信边界文案存在
        r11 = await vpg.evaluate("""() => {
          const t = document.getElementById('honestList').textContent;
          return { owner: t.includes('转让所有权'), chain: t.includes('链上'), zero: t.includes('零网络请求') };
        }""")
        chk("诚信边界文案齐备", all(r11.values()), r11)

        # 12) 双语切换
        await vpg.click("#langBtn")
        await vpg.wait_for_timeout(200)
        r12 = await vpg.evaluate("""() => ({ lang: document.documentElement.lang, honest: document.getElementById('honestH').textContent })""")
        chk("验真页双语切换", r12["lang"]=="en" and "boundaries" in r12["honest"], r12)

        # 13) 无凭证时显示空态
        vpg2 = await b.new_page()
        await vpg2.goto(VERIFY, wait_until="domcontentloaded")
        await vpg2.wait_for_timeout(300)
        r13 = await vpg2.evaluate("""() => ({ empty: !document.getElementById('emptyView').hidden, cert: document.getElementById('certView').hidden })""")
        chk("无凭证显示空态", r13["empty"] and r13["cert"], r13)

        # 14) 零页面错误
        chk("零页面错误", len(errs)==0 and len(verrs)==0, {"app":errs[:2], "verify":verrs[:2]})

        await b.close()

    ok = sum(1 for _,c,_ in results if c)
    print(f"\n==== {ok}/{len(results)} PASS ====")
    if not (ok == len(results)): raise SystemExit(1)

asyncio.run(main())

#!/usr/bin/env python3
# 第58轮：iPhone PWA 体验增强 E2E
# 覆盖：head 标签完整性 / 启动图 media 与像素尺寸匹配 / safe-area 适配 / 零端点 / 核心模块不回退
import asyncio, os, re
from playwright.async_api import async_playwright
from PIL import Image

APP = "file://" + os.path.abspath("app.html")
BASE = os.path.dirname(os.path.abspath("app.html"))
res = []
def chk(name, cond, detail=""):
    res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail else ""))

# 声明的启动图：media 逻辑宽高 × 像素比 → 应匹配的物理像素文件
SPLASH = [
    (430, 932, 3, 'splash-1290x2796.png', 1290, 2796),
    (393, 852, 3, 'splash-1179x2556.png', 1179, 2556),
    (390, 844, 3, 'splash-1170x2532.png', 1170, 2532),
    (375, 812, 3, 'splash-1125x2436.png', 1125, 2436),
    (414, 896, 3, 'splash-1242x2688.png', 1242, 2688),
    (414, 896, 2, 'splash-828x1792.png',   828, 1792),
    (375, 667, 2, 'splash-750x1334.png',   750, 1334),
    (834, 1194, 2, 'splash-1668x2388.png', 1668, 2388),
    (1024, 1366, 2, 'splash-2048x2732.png', 2048, 2732),
]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context()
        pg = await ctx.new_page(); errs = []; reqs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(APP, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(800)

        # ── A. head 关键标签 ──
        head = await pg.evaluate("""()=>{
          const q = s => document.querySelector(s);
          const meta = n => (document.querySelector('meta[name="'+n+'"]')||{}).content||'';
          return {
            viewport: (q('meta[name="viewport"]')||{}).content||'',
            cap: meta('apple-mobile-web-app-capable'),
            status: meta('apple-mobile-web-app-status-bar-style'),
            title: meta('apple-mobile-web-app-title'),
            theme: meta('theme-color'),
            manifest: (q('link[rel="manifest"]')||{}).href||'',
            touchIcons: [...document.querySelectorAll('link[rel="apple-touch-icon"]')].map(x=>x.getAttribute('sizes')||'default'),
            splashCount: document.querySelectorAll('link[rel="apple-touch-startup-image"]').length,
            splashLinks: [...document.querySelectorAll('link[rel="apple-touch-startup-image"]')].map(x=>({href:x.getAttribute('href'),media:x.getAttribute('media')}))
          };
        }""")
        chk("viewport 含 viewport-fit=cover", 'viewport-fit=cover' in head["viewport"], head["viewport"])
        chk("apple-mobile-web-app-capable=yes", head["cap"] == "yes", head["cap"])
        chk("状态栏 black-translucent", head["status"] == "black-translucent", head["status"])
        chk("apple web app title=AGI Engine", head["title"] == "AGI Engine", head["title"])
        chk("theme-color 存在", head["theme"].startswith("#"), head["theme"])
        chk("manifest 已引用", head["manifest"].endswith("manifest.webmanifest"), head["manifest"])
        chk("多尺寸主屏图标(≥3)", len(head["touchIcons"]) >= 3, head["touchIcons"])
        chk("启动图 link 数=9", head["splashCount"] == 9, head["splashCount"])

        # ── B. 每张启动图：media 宽高/像素比 + 物理像素文件匹配 ──
        links = head["splashLinks"]
        all_ok = True
        detail = []
        for (vw, vh, dpr, fn, pw, ph) in SPLASH:
            hit = [l for l in links if l["href"] and fn in l["href"]]
            if not hit:
                all_ok = False; detail.append(fn + ":无link"); continue
            media = hit[0]["media"] or ""
            media_ok = (f"device-width: {vw}px" in media and
                        f"device-height: {vh}px" in media and
                        f"-webkit-device-pixel-ratio: {dpr}" in media and
                        "orientation: portrait" in media)
            fpath = os.path.join(BASE, "assets", fn)
            file_ok = os.path.exists(fpath)
            px_ok = False
            if file_ok:
                im = Image.open(fpath)
                px_ok = (im.size[0] == pw and im.size[1] == ph)
            if not (media_ok and file_ok and px_ok):
                all_ok = False
                detail.append(f"{fn}:media={media_ok},file={file_ok},px={px_ok}")
        chk("启动图 media 与像素尺寸全匹配", all_ok, detail if detail else "9/9 匹配")
        chk("启动图物理像素=逻辑×DPR", all([Image.open(os.path.join(BASE,'assets',f)).size==(w,h) for (_,_,_,f,w,h) in SPLASH]))

        # ── C. 主屏图标精确尺寸 ──
        icon_ok = False
        ip = os.path.join(BASE, "assets", "apple-touch-icon-180.png")
        if os.path.exists(ip):
            icon_ok = Image.open(ip).size == (180, 180)
        chk("apple-touch-icon-180 为180x180", icon_ok)

        # ── D. safe-area 适配（沉浸状态栏不遮挡） ──
        safe = await pg.evaluate("""()=>{
          const css=[...document.styleSheets].flatMap(s=>{try{return [...s.cssRules]}catch(e){return []}}).map(r=>r.cssText||'').join(' ');
          return {
            top: /env\\(safe-area-inset-top/.test(css),
            bottom: /env\\(safe-area-inset-bottom/.test(css),
            left: /env\\(safe-area-inset-left/.test(css),
            right: /env\\(safe-area-inset-right/.test(css)
          };
        }""")
        chk("safe-area top 适配", safe["top"])
        chk("safe-area bottom 适配", safe["bottom"])
        chk("safe-area 左右适配", safe["left"] and safe["right"])

        # ── E. SW 版本与缓存清单 ──
        sw = open(os.path.join(BASE, "sw.js"), encoding="utf-8").read()
        import re as _re
        _mv = _re.search(r"agi-engine-v(\d+)", sw)
        chk("SW 版本 >= v51", bool(_mv) and int(_mv.group(1)) >= 51, _mv.group(0) if _mv else "未找到版本")
        chk("SW 缓存主屏图标", "apple-touch-icon-180.png" in sw)

        # ── F. 宪法零端点：head 新增标签不含算力端点 ──
        banned = ["api.groq.com", "openrouter.ai/api", "pollinations.ai", "workers.dev", "sk-"]
        found = [x for x in banned if x in str(head)]
        chk("head 无算力端点泄露", len(found) == 0, found)

        # ── G. 核心模块不回退 ──
        core = await pg.evaluate("""()=>({
          game: typeof GAME!=='undefined',
          skill: typeof BUILTIN_SKILLS!=='undefined'&&BUILTIN_SKILLS.length>=50,
          mesh: typeof skillMesh!=='undefined'&&skillMesh.size()>=100000,
          distill: typeof skillDistill!=='undefined'&&skillDistill.cards().length>=20,
          longctx: typeof LongContext!=='undefined'
        })""")
        chk("GAME 未回退", core["game"])
        chk("BUILTIN_SKILLS 未回退", core["skill"])
        chk("skillMesh 未回退", core["mesh"])
        chk("skillDistill 未回退", core["distill"])
        chk("LongContext 未回退", core["longctx"])

        chk("全程零 pageerror", len(errs) == 0, errs[:3])
        await b.close()
    ok = sum(1 for _, c in res if c); total = len(res)
    print("\n=== %d/%d passed ===" % (ok, total))
    if ok != total: raise SystemExit(1)
    raise SystemExit(0)

asyncio.run(main())

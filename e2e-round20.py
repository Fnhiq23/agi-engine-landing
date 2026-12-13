#!/usr/bin/env python3
# 第二十轮针对性 E2E：验证本轮 11 处修复（BYOK记忆/P0、竞态代号、regen历史、错误分类、i18n、朗读切换等）
import asyncio, json, os, re
from playwright.async_api import async_playwright

APP = "file://" + os.path.abspath("app.html")
HTML_SRC = open("app.html", encoding="utf-8").read()
results = []
def chk(name, cond, detail=""):
    results.append((name, bool(cond), detail))

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto(APP, wait_until="domcontentloaded")
        await page.wait_for_timeout(800)

        # 1) 函数与全局存在
        exist = await page.evaluate("""() => ({
            gen: typeof chatGen !== 'undefined' && typeof chatGen === 'number',
            suggest: typeof chatSuggestText === 'function',
            chatRegen: typeof chatRegen === 'function',
        })""")
        chk("请求代号chatGen存在", exist["gen"])
        chk("chatSuggestText双语函数存在", exist["suggest"])
        chk("chatSpeech.speakingBtn追踪字段存在", bool(re.search(r"speakingBtn\s*:\s*null", HTML_SRC)))
        chk("朗读切换逻辑：点不同消息继续读", "prev === btn" in HTML_SRC and "const prev = chatSpeech.speakingBtn" in HTML_SRC)

        # 2) 建议卡双语：切英文后 chatSuggestText 返回英文、点建议填入英文
        suggest = await page.evaluate("""() => {
            if (typeof setLang === 'function') setLang('en');
            const s0 = chatSuggestText(0);
            const el = document.getElementById('chatInput');
            chatUseSuggest(0);
            return { s0, input: el ? el.value : '' };
        }""")
        chk("英文建议文案为英文", suggest["s0"].isascii() and len(suggest["s0"]) > 5, suggest["s0"])
        chk("点建议填入输入框=双语一致", suggest["input"] == suggest["s0"], suggest["input"])

        # 3) placeholder / 建议卡 data-bi / 副标题 data-bi
        i18n = await page.evaluate("""() => {
            const ph = document.getElementById('chatInput');
            const sugBtns = document.querySelectorAll('#chatEmpty .chat-suggest');
            const sub = document.querySelector('#chatEmpty .chat-empty-sub');
            let allHaveBi = sugBtns.length > 0;
            sugBtns.forEach(b => { if (!b.querySelector('[data-bi]')) allHaveBi = false; });
            return {
                phEn: ph && /Ask me anything/i.test(ph.getAttribute('placeholder')||''),
                sugCount: sugBtns.length, allHaveBi,
                subBi: !!(sub && sub.hasAttribute('data-bi'))
            };
        }""")
        chk("英文下placeholder已英化", i18n["phEn"], i18n["phEn"])
        chk("6个建议按钮均带data-bi", i18n["sugCount"]==6 and i18n["allHaveBi"], json.dumps(i18n))
        chk("副标题带data-bi", i18n["subBi"])

        # 4) 重置回中文，检查中文建议
        zh = await page.evaluate("""() => { setLang('zh-CN'); return chatSuggestText(0); }""")
        chk("中文建议文案为中文", any('\u4e00' <= c <= '\u9fff' for c in zh), zh)

        # 5) friendlyErr 不再谎称换线（繁忙/429）
        ferr = await page.evaluate("""() => ({
            busy: friendlyErr('节点暂时繁忙').text,
            rate: friendlyErr('429 rate limit').text,
        })""")
        chk("繁忙文案不谎称已换线", "已经自动换线" not in ferr["busy"] and "自动换线" not in ferr["busy"], ferr["busy"])
        chk("限流文案改为尝试中", "尝试其它线路" in ferr["rate"] or "trying other routes" in ferr["rate"], ferr["rate"])

        # 6) relayErrorHtml：裸 config 不再触发设置入口，但授权错误仍触发
        Cfg = await page.evaluate("""() => ({
            configOnly: relayErrorHtml('network /v1/config failed', 0),
            auth: relayErrorHtml('401 unauthorized', 0),
        })""")
        chk("裸config不显示设置通道", 'goto-settings' not in Cfg["configOnly"], "")
        chk("401授权仍显示设置通道", 'goto-settings' in Cfg["auth"], "")

        # 7) BYOK 软删除记忆过滤 + pastLines 拼接：直接测 LLMConnector.systemPrompt 生成逻辑较难，改为源码级断言
        src = await page.evaluate("""() => {
            const s = LLMConnector.chat.toString();
            return {
                hasDeletedFilter: /!m\\.deleted/.test(s),
                hasMemInPriority: /GAME[\\s\\S]*memories/.test(s),
                pastLinesInjected: /pastLines/.test(s) && /\\$\\{pastLines\\}/.test(s),
            };
        }""")
        chk("BYOK过滤软删除记忆", src["hasDeletedFilter"], "")
        chk("BYOK优先内存GAME.memories", src["hasMemInPriority"], "")
        chk("BYOK pastLines真实拼入systemPrompt", src["pastLinesInjected"], "")

        # 8) chatRegen 截断 chatHistory：构造历史后调用（打桩 sendChat）
        regen = await page.evaluate("""() => {
            const oldSend = window.sendChat;
            let captured = null;
            window.sendChat = function(q, o){ captured = {q, o}; };
            GAME.chatHistory = [
                {role:'user', content:'问题A'},
                {role:'assistant', content:'回答A'},
                {role:'user', content:'问题B'},
                {role:'assistant', content:'回答B'},
                {role:'user', content:'问题C'},
                {role:'assistant', content:'回答C'},
            ];
            const wrap = document.createElement('div');
            wrap.className = 'chat-msg chat-msg-ai';
            wrap.dataset.q = '问题B';
            const bub = document.createElement('div'); bub.className='demo-msg';
            wrap.appendChild(bub);
            const btn = document.createElement('button'); wrap.appendChild(btn);
            document.body.appendChild(wrap);
            chatRegen(btn);
            const hist = GAME.chatHistory.map(m=>m.content);
            window.sendChat = oldSend;
            wrap.remove();
            return { hist, capturedQ: captured && captured.q, reuse: !!(captured && captured.o && captured.o.reuseUser) };
        }""")
        chk("重生成截断历史到问题B之前", regen["hist"]==["问题A","回答A"], json.dumps(regen["hist"], ensure_ascii=False))
        chk("重生成reuseUser重发问题B", regen["capturedQ"]=="问题B" and regen["reuse"], json.dumps(regen))

        # 9) 竞态代号：模拟旧 gen 回调被作废（源码级断言 finish/回调含 myGen!==chatGen）
        race = await page.evaluate("""() => {
            const s = sendChat.toString();
            return {
                genCapture: /myGen\s*=\s*\+\+chatGen/.test(s),
                guards: (s.match(/myGen\s*!==\s*chatGen/g)||[]).length,
                abortGuard: /chatAbort\s*===\s*myAbort/.test(s),
            };
        }""")
        chk("sendChat捕获本请求代号", race["genCapture"], "")
        chk("回调代号守卫>=5处", race["guards"]>=5, str(race["guards"]))
        chk("复位全局前校验controller归属", race["abortGuard"], "")

        # 10) AI界面角标已移除（第70轮）：构造一条AI消息，界面无角标、功能按钮齐全、导出合规标识保留
        badge = await page.evaluate("""() => {
            const w = appendChatMsg('ai','<p>hi</p>',new Date().toISOString(),'hi','q');
            const meta = w && w.querySelector('.chat-msg-meta');
            const hasBadge = !!(meta && meta.querySelector('.provenance-badge'));
            const btnCount = meta ? meta.querySelectorAll('button').length : 0;
            const timeText = meta && meta.querySelector('.chat-msg-time')
              ? meta.querySelector('.chat-msg-time').textContent : '';
            if (w) w.remove();
            return {hasBadge, btnCount, timeText};
        }""")
        chk("界面AI生成角标已移除", badge["hasBadge"] is False, str(badge))
        chk("消息操作按钮仍齐全(>=5)", badge["btnCount"] >= 5, str(badge["btnCount"]))
        chk("消息时间仍显示", len(badge["timeText"]) > 0, badge["timeText"])
        # 导出合规标识仍保留（法律要求，不随界面角标一起移除）
        exp = await page.evaluate("""() => ({
          copyPrefix: /〔AI 生成 · /.test(document.documentElement.outerHTML) ||
                      typeof chatCopy==='function' && /〔AI 生成 · /.test(chatCopy.toString()),
          contentId: typeof idContentId==='function'
        })""")
        chk("导出文件AI生成标识保留", exp["copyPrefix"] is True, str(exp))
        chk("内容编号函数保留", exp["contentId"] is True, str(exp))

        # 11) chatRefreshMode 随 setLang 刷新（源码级：setLang 调用 chatRefreshMode）
        sl = await page.evaluate("""() => /chatRefreshMode\s*===\s*'function'/.test(setLang.toString())""")
        chk("setLang主动刷新hint文案", sl, "")

        # 12) 0 页面错误
        chk("0 页面运行时错误", len(errors)==0, "; ".join(errors[:3]))

        await browser.close()

    passed = sum(1 for _,c,_ in results if c)
    total = len(results)
    for name, c, d in results:
        print(("PASS " if c else "FAIL ") + name + (("  :: " + d) if d and not c else ""))
    print(f"\n结果: {passed}/{total} 通过")
    return 0 if passed==total else 1

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

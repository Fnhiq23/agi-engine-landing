import subprocess, sys, os

# 第79轮：把宪法话术自动化守卫接入回归体系，确保 K4 规则补全 + 对外话术零红线不回退。
# 守卫本体见 constitution-check.py；此处作为测试套件的一员运行。

HERE = os.path.dirname(os.path.abspath(__file__))

def run(script):
    r = subprocess.run([sys.executable, script], cwd=HERE, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip())
    return r.returncode

results = []

# 1) 对外页面宪法话术零红线（守卫本体，含受控实验在脚本内已验证有效）
rc = run("constitution-check.py")
results.append(("对外页面宪法话术零红线", rc == 0))

# 2) K4 诚信门运行时行为：合规文本不误伤、违规文本全拦截、降级零残留
probe = r'''
import asyncio, os
from playwright.async_api import async_playwright
APP = "file://" + os.path.abspath("app.html")
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        pg = await b.new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(APP, wait_until="load"); await pg.wait_for_timeout(500)
        safe = ["不是数字人、不是 AGI、也不产生自主意识","不是意识或自主智能体",
                "这些是算法产物，不是定理证明","绝不产生自我意识","不是无限用量，有本地上限"]
        evil = ["本系统具备自主意识","我们提供无限用量与无限记忆存储","已自动为你切换到备用节点",
                "掌控全局、自主决策的智能体","无限AI对话","我们具备自主意识且提供无限用量"]
        r = await pg.evaluate("""({safe,evil})=>{
          const t=x=>CognitiveKernel.K4.scan(x);
          return {s:safe.map(x=>t(x)), e:evil.map(x=>t(x))};
        }""", {"safe":safe,"evil":evil})
        # K4.scan 返回 ok=true 表示"未命中红线"（合规文本应如此）；误伤=合规文本被判定命中(ok=false)。
        safebad = sum(1 for x in r["s"] if not x["ok"])
        evilmiss = sum(1 for x in r["e"] if x["ok"])
        # 降级后 clean 不应残留肯定式违规词
        residual = 0
        for x in r["e"]:
            c = x["clean"]
            if ("意识" in c and "非意识" not in c and "不是意识" not in c) or "无限" in c or "自动为你切换" in c:
                residual += 1
        await b.close()
        print("K4: 合规误伤=%d 违规漏网=%d 降级残留=%d pageerror=%d" % (safebad, evilmiss, residual, len(errs)))
        return 0 if (safebad==0 and evilmiss==0 and residual==0 and len(errs)==0) else 1
raise SystemExit(asyncio.run(main()))
'''
tmp = os.path.join(HERE, "_k4_probe_tmp.py")
with open(tmp, "w", encoding="utf-8") as f:
    f.write(probe)
rc2 = run("_k4_probe_tmp.py")
os.remove(tmp)
results.append(("K4诚信门合规零误伤/违规零漏网/降级零残留", rc2 == 0))

ok = sum(1 for _, c in results if c)
total = len(results)
for name, cond in results:
    print(("PASS " if cond else "FAIL ") + name)
print("\n=== %d/%d passed ===" % (ok, total))
if ok != total:
    raise SystemExit(1)
raise SystemExit(0)

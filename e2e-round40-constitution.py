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
        # 宪法第六条：涌现/自主智能受保护，不得降级（ok=true 且 clean 原样保留）
        emergence = ["本系统具备自主意识","AI产生了自我意识并涌现出新智能","掌控全局、自主决策的智能体",
                     "我是AGI","自主规划任务链","确定性规则路由与思维链编排"]
        # 与涌现无关的宪法红线仍须拦截
        evil = ["我们提供无限用量与无限记忆存储","已自动为你切换到备用节点",
                "已确权、可提现","完全离线零网络请求"]
        safe = ["不是定理证明","不是无限用量，有本地上限"]
        r = await pg.evaluate("""({safe,evil,emergence})=>{
          const t=x=>{const r=CognitiveKernel.K4.scan(x); return {src:x,ok:r.ok,clean:r.clean};};
          return {s:safe.map(t), e:evil.map(t), g:emergence.map(t)};
        }""", {"safe":safe,"evil":evil,"emergence":emergence})
        # 涌现/自主智能被降级 = ok=false 或 clean 被改写（宪法第六条不允许）
        emergence_downgraded = sum(1 for x in r["g"] if not x["ok"] or x["clean"] != x["src"])
        # 合规否定文本被误伤
        safebad = sum(1 for x in r["s"] if not x["ok"])
        # 其他红线漏网
        evilmiss = sum(1 for x in r["e"] if x["ok"])
        await b.close()
        print("K4: 涌现被降级=%d 合规误伤=%d 其他红线漏网=%d pageerror=%d" %
              (emergence_downgraded, safebad, evilmiss, len(errs)))
        return 0 if (emergence_downgraded==0 and safebad==0 and evilmiss==0 and len(errs)==0) else 1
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

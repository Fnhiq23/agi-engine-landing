#!/usr/bin/env python3
# 第102轮 · 全站联系邮箱统一 E2E
#  用户要求：把所有的 80306495@qq.com 统一为 fnhiq23@qq.com。
#  边界：保留 ku- 前缀（祖鲁/科萨语介词"至"，非邮箱本地部分）；
#        第三方 LICENSE 邮箱、E2E 测试夹具邮箱不动；mailto 链接同步统一。
import os, re, glob
ROOT=os.path.abspath('.')

def chk(res,n,c,d=""):
    res.append((n,bool(c))); print(("PASS " if c else "FAIL ")+n+(" | "+str(d) if d else ""))

# 对外/项目文件（排除 git 元数据、artifact、打包产物、node_modules）
SKIP={'.git','.codebuddy','node_modules','.appbuild','__pycache__','.next','dist'}
def project_texts():
    for root,dirs,files in os.walk(ROOT):
        dirs[:]=[d for d in dirs if d not in SKIP]
        for fn in files:
            p=os.path.join(root,fn)
            try:
                s=open(p,encoding='utf-8').read()
            except Exception:
                continue
            yield os.path.relpath(p,ROOT),s

def main():
    res=[]
    texts=list(project_texts())
    alltext='\n'.join(s for _,s in texts)

    # 对外可见页面（GitHub Pages 发布的 HTML + NOTICE）；审计文档(.md)须记录旧值供追溯、
    # E2E脚本/sw注释属变更记录，均排除在"对外页面旧邮箱零残留"之外。
    public=[(fn,s) for fn,s in texts
            if os.path.splitext(fn)[1].lower()=='.html' or os.path.basename(fn)=='NOTICE']
    pubtext='\n'.join(s for _,s in public)

    # S1 对外页面旧邮箱零残留
    old=[fn for fn,s in public if '80306495@qq.com' in s]
    chk(res,'S1 对外页面旧邮箱80306495零残留',not old,old)

    # S2 新邮箱存在且覆盖原数量（160 处裸邮箱，另 4 处 ku- 粘连）
    n_new=alltext.count('fnhiq23@qq.com')
    chk(res,'S2 新邮箱fnhiq23全覆盖(>=160)',n_new>=160,n_new)

    # S3 mailto 链接全部指向新邮箱，零旧邮箱
    mailtos=re.findall(r'mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})',alltext)
    bad_mt=[m for m in mailtos if m!='fnhiq23@qq.com']
    chk(res,'S3 mailto链接全指向新邮箱',bool(mailtos) and not bad_mt,
        {'total':len(mailtos),'bad':bad_mt[:5]})

    # S4 ku- 介词粘连保留（祖鲁/科萨语"至"，对外页面仍为 ku-fnhiq23，非 ku-80306495）
    ku_new=pubtext.count('ku-fnhiq23@qq.com'); ku_old=pubtext.count('ku-80306495@qq.com')
    chk(res,'S4 ku-介词粘连保留且无旧值',ku_new>=4 and ku_old==0,
        {'ku_new':ku_new,'ku_old':ku_old})

    # S5 防过度：第三方 LICENSE 邮箱与 E2E 测试夹具邮箱未被误改
    guard=['test@example.com','bob@mail.com','carol@mail.com','a@b.com']
    missing=[g for g in guard if g not in alltext]
    chk(res,'S5 测试夹具邮箱未误改',not missing,missing)

    # S6 版本号统一 v96 + SW CACHE v96
    vers=set()
    for f in glob.glob(os.path.join(ROOT,'*.html')):
        vers|=set(re.findall(r'build v9\d',open(f,encoding='utf-8').read()))
    sw=open(os.path.join(ROOT,'sw.js'),encoding='utf-8').read()
    chk(res,'S6 版本统一v96+SW',vers=={'build v96'} and 'agi-engine-v96' in sw,
        {'html_vers':sorted(vers),'sw_v96':'agi-engine-v96' in sw})

    # S7 SW 版本注释记录邮箱统一
    chk(res,'S7 SW注释记录邮箱统一','80306495@qq.com→fnhiq23@qq.com' in sw or '80306495@qq.com' in sw,
        'v96注释含邮箱变更说明')

    print('\n=== %d/%d PASS ==='%(sum(1 for _,c in res if c),len(res)))
    return 0 if all(c for _,c in res) else 1

if __name__=='__main__':
    raise SystemExit(main())

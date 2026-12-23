from playwright.sync_api import sync_playwright
import sync as s
from base import *
import time,re,subprocess,sys
from bs4 import BeautifulSoup
with sync_playwright() as pw:
    ctx=pw.chromium.launch_persistent_context(path('登录目录'),channel='chrome',headless=False)
    page=ctx.pages[0]
    more=site+'/user/blog/moreTopic?userID='+uid
    page.goto(more,wait_until='domcontentloaded',timeout=90000)
    while True:
        page.wait_for_timeout(2000)
        if not page.url.startswith(site+'/'):continue
        if 'moreTopic' not in page.url or uid not in page.url:
            page.goto(more,wait_until='domcontentloaded')
            continue
        print(page.title(),flush=True)
        if page.locator('a[href*="/a/"]').count():break
        page.wait_for_timeout(8000)
    if '--inspect' in sys.argv:
        print(page.locator('body').inner_text()[-420:])
        print(page.locator('a,button,span,li').evaluate_all("a=>a.filter(x=>/^([>»›]|下.*页|2)$/.test(x.innerText.trim())).slice(-10).map(x=>x.outerHTML.slice(0,200))"))
        ctx.close()
        sys.exit()
    seen=set()
    while '--resume' not in sys.argv and '--comments' not in sys.argv:
        page.wait_for_timeout(2200)
        ids=page.locator('a[href*="/a/"]').evaluate_all("els=>els.map(a=>a.pathname.split('/')[2].split('-')[0])")
        ids=list(dict.fromkeys(i for i in ids if re.fullmatch('[a-zA-Z0-9]+',i)))
        if not ids or not set(ids)-seen:break
        seen.update(ids)
        with s.db:s.db.executemany('insert or ignore into queue(id) values(?)',[(i,) for i in ids])
        print('历史索引',len(seen),flush=True)
        nxt=page.locator('a[data-page-no]:visible').filter(has_text='下页')
        if not nxt.count():break
        try:nxt.first.click(timeout=5000)
        except Exception:break
    if '--index' in sys.argv:
        ctx.close()
        sys.exit()
    old=s.get
    def authenticated(url,image=False):
        if image:return old(url,True)
        if not url.startswith(site+'/'):raise ValueError(url)
        for delay in (1,4,12,30):
            time.sleep(delay)
            try:
                r=ctx.request.get(url,timeout=45000)
            except Exception as exc:
                if not ctx.pages:raise SystemExit('采集窗口已关闭')
                error=type(exc).__name__
                continue
            try:
                if r.status in (401,403,429) or 'sso.tgb.cn' in r.url:raise SystemExit('登录失效或访问受限 '+str(r.status))
                if r.ok:return BeautifulSoup(r.body().decode('utf8','replace'),'html.parser')
                error='HTTP '+str(r.status)
                if r.status<500:break
            finally:r.dispose()
        raise ValueError(error)
    s.get=authenticated
    s.run()
    ctx.close()
for script in ['ocr.py','parse.py','export.py']:
    subprocess.run([sys.executable,'-X','utf8',path('数据程序')/script],check=True)

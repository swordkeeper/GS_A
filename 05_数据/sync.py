from base import *
import requests,sys,time,re,hashlib
from bs4 import BeautifulSoup
from urllib.parse import urljoin,urlparse
from PIL import Image
from io import BytesIO
db=connect()
session=requests.Session()
session.headers.update({'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36','Referer':home})
def get(url,image=False):
    if urlparse(url).hostname not in ('www.tgb.cn','image.tgb.cn','tgb.cn'):raise ValueError(url)
    for i in range(3):
        time.sleep(1+i*2)
        try:
            r=session.get(url,timeout=18)
            if r.status_code in (403,429):raise SystemExit('网站限制访问，已暂停')
            r.raise_for_status()
            if 'sso.tgb.cn' in r.url:raise ValueError('需登录')
            return r.content if image else BeautifulSoup(r.content.decode('utf8','replace'),'html.parser')
        except requests.RequestException:
            if i==2:raise
def text(el):
    return el.get_text('\n',strip=True) if el else ''
def media(el):
    found=[]
    for img in el.select('img'):
        src=img.get('src2') or img.get('data-original') or img.get('src','')
        url=urljoin(site,src)
        if urlparse(url).hostname=='image.tgb.cn' and '/img/' in url:
            found.append(dict(url=url,file=hashlib.sha256(url.encode()).hexdigest()[:20]+'.img'))
    return found
def download(items):
    for m in items:
        f=imgs/m['file']
        if f.exists():continue
        try:
            try:raw=get(m['url'],True)
            except requests.HTTPError as ex:
                if ex.response.status_code!=404 or not m['url'].endswith('_max.png'):raise
                raw=get(m['url'].replace('_max.png','_760w.png'),True)
            Image.open(BytesIO(raw)).verify()
            tmp=f.with_suffix('.part')
            tmp.write_bytes(raw)
            tmp.replace(f)
        except Exception as e:print('图片待重试',m['url'],e,flush=True)
def readpost(k):
    page=get(site+'/a/'+k)
    meta=page.select_one('#gioMsg')
    body=page.select_one('#topic-read-body')
    if not meta or meta.get('userid')!=uid:raise ValueError('未确认作者')
    preview=body is None
    if preview:
        body=page.select_one('#first .gradient')
        if body is None:raise ValueError('无法读取正文')
    ts=re.search(r'20\d\d-\d\d-\d\d \d\d:\d\d',text(meta.find_next('span').parent.parent) or '')
    if not ts:ts=re.search(r'20\d\d-\d\d-\d\d \d\d:\d\d',str(page).split('id="gioMsg"',1)[1])
    items=media(body)
    if preview:
        with db:
            db.execute("insert or ignore into posts values(?,?,?,?,?,0,0,datetime('now'))",(k,meta['subject'],ts[0],text(body),'[]'))
        raise ValueError('需登录补全历史正文、截图和评论')
    n=max([1]+[int(a['data-page-num']) for a in page.select('[data-page-num]')])
    with db:
        db.execute("""insert into posts values(?,?,?,?,?,?,0,datetime('now')) on conflict(id) do update set
        title=excluded.title,body=excluded.body,media=excluded.media,pages=excluded.pages,updated=excluded.updated""",
        (k,meta['subject'],ts[0],text(body),dumps(items),n))
        db.execute('update queue set err=null where id=?',(k,))
    print(ts[0],k,n,len(items),flush=True)
    download(items)
def comments(page):
    for box in page.select('.comment-data[ustr]'):
        el=box.select_one('.comment-data-text[id]')
        if not el:continue
        q=box.select_one('.comment-data-quote')
        a=q.select_one('[data-user-id]') if q else None
        ref=[a['data-user-id'],text(q.select_one('span')),text(q.select_one('.quote-content'))] if a else []
        yield dict(id=el['id'].removeprefix('reply'),uid=box['ustr'],name=text(box.select_one('.user-name')),ts=text(box.select_one('.pcyclspan')),body=text(el),media=media(el),quote=ref)
def threads(rows):
    byid={r['id']:r for r in rows}
    roots=set()
    for i,r in enumerate(rows):
        r['parent']=None
        if r['quote']:
            user,stamp,body=r['quote']
            prev=[p for p in rows[:i] if p['uid']==user and p['ts']==stamp]
            if len(prev)>1:prev=[p for p in prev if p['body']==body]
            if len(prev)==1:r['parent']=prev[0]['id']
        r['root']=byid[r['parent']]['root'] if r['parent'] else r['id']
        if r['uid']==uid and r['quote']:roots.add(r['root'])
    return [r for r in rows if r['root'] in roots]
def scan(k,n):
    rows={}
    missing=None
    p=1
    while p<=n:
        page=get(site+'/a/'+k+('' if p==1 else '-'+str(p)))
        batch=list(comments(page))
        if p==1 and batch:
            n=max([1]+[int(a['data-page-num']) for a in page.select('[data-page-num]')])
        if not batch or all(r['id'] in rows for r in batch):
            if not rows or p!=n:raise ValueError('分页缺失或重复 '+str(p))
            missing=f'末页 {p} 无新增内容，已核对 {len(rows)} 条'
            print(k,missing,re.findall(r'评论\s*\d+',text(page))[:3],flush=True)
            break
        rows.update({r['id']:r for r in batch})
        p+=1
    keep=threads(list(rows.values()))
    with db:
        if missing and db.execute('select 1 from replies where post=?',(k,)).fetchone():
            raise ValueError(missing)
        db.execute('delete from replies where post=?',(k,))
        for r in keep:
            db.execute('insert into replies values(?,?,?,?,?,?,?,?,?,?)',(r['id'],k,r['root'],r['parent'],r['uid'],r['name'],r['ts'],r['body'],dumps(r['media']),dumps(r['quote'])))
        db.execute('update posts set pages=?,scanned=? where id=?',(n,n-int(bool(missing)),k))
        db.execute('update queue set err=? where id=?',(missing,k))
    print('评论',k,len(rows),len(keep),flush=True)
    for r in keep:download(r['media'])
def checkpoint():
    import subprocess
    for f in ('ocr.py','parse.py','export.py'):
        subprocess.run([sys.executable,'-X','utf8',path('数据程序')/f],stdout=subprocess.DEVNULL,check=True)

def run():
    if '--comments' in sys.argv:
        return remaining([],False)
    ids=[a['href'].split('/')[-1] for a in get(home).select('a[href^="/a/"][title]')]
    if not ids:raise ValueError('主页没有可读取的主帖')
    with db:db.executemany('insert or ignore into queue(id) values(?)',[(i,) for i in ids])
    full='--all' in sys.argv
    todo=[r[0] for r in db.execute('select id from queue where id not in (select id from posts where pages>0) order by rowid')]
    refresh=[r[0] for r in db.execute('select id from posts order by ts desc'+('' if full else ' limit 3'))]
    for count,k in enumerate(refresh+todo,1):
        try:readpost(k)
        except Exception as e:
            print(k,e,flush=True)
            with db:db.execute('update queue set err=? where id=?',(str(e),k))
        if count%20==0:checkpoint()
    checkpoint()
    for row in db.execute('select media from posts union all select media from replies').fetchall():download(json.loads(row[0]))
    remaining(refresh,full)

def remaining(refresh,full):
    for k,n,s in db.execute('select id,pages,scanned from posts order by ts desc').fetchall():
        if not n or (s==n and k not in refresh and not full):continue
        try:
            scan(k,n)
            if db.execute('select count(*) from posts where scanned>0').fetchone()[0]%10==0:
                import subprocess
                subprocess.run([sys.executable,'-X','utf8',path('数据程序')/'export.py'])
        except Exception as e:
            print(k,e,flush=True)
            with db:db.execute('update queue set err=? where id=?',(str(e),k))
if __name__=='__main__':run()

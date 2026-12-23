from base import *
from html import escape as esc
import os
from urllib.parse import quote
db=connect()
out=path('档案页面')
def pic(m):
    f=imgs/m['file']
    if not f.exists():return '<small>图片未下载</small>'
    url=quote(Path(os.path.relpath(f,out.parent)).as_posix())
    return f'<a target="_blank" href="{url}"><img loading="lazy" src="{url}"></a>'
def val(x):
    if x is None:return '未知'
    return f'{x:,.2f}' if isinstance(x,float) else esc(str(x))
def report(d):
    html='<h3>'+val(d.get('kind','待核实'))+'</h3>'
    if d.get('kind')=='市场行情':
        return html+val(d.get('security'))+' · '+val(d.get('code'))+'<p>行情信息不代表高手A成交。</p>'
    if d.get('kind')=='委托与成交':
        for order in d.get('orders',[]):
            html+=f"<p>{val(order['name'])} · {val(order['side'])} · {val(order['status'])}<br>委托 {val(order['ordered'])}　成交均价 {val(order['price'])}　成交量 {val(order['qty'])}</p>"
        return html+'<small>仅列可识别的成交行，委托时间与实际成交时间可能不同。</small>'
    if d.get('markers'):
        html='<h3>分时图标记 · 估读</h3>'
        for m in d['markers']:
            html+=f"<p><b>{esc(m['name'])}</b>　{m['side']}　约 {m['time']}　估价 {val(m['price'])}</p>"
        html+='<small>按标记与分时坐标估读，可能偏差数分钟。图中未给出逐笔成交数量。</small><hr>'
    return html+(account(d) if d.get('stocks') else ('' if d.get('markers') else '请核对原图'))
def account(d):
    if not d.get('stocks'):return '待识别'
    z='<section>'+''.join(f'<div><small>{label}</small><strong>{val(d.get(key))}</strong></div>' for label,key in [('总资产','total'),('当日参考盈亏','daily'),('总市值','mv'),('浮动盈亏','floating'),('可用','cash'),('融资余额','finance')])+'</section>'
    z+=val(d.get('ratio'))+' · 截图识别，金额单位元'
    z+='<div style="overflow:auto"><table><tr><th>证券<th>数量<th>可用<th>成本<th>现价<th>行盈亏'
    for i in d['stocks']:
        z+='<tr>'+''.join('<td>'+esc(str(i[k] if i[k]!=None else '—')) for k in ('name','qty','available','cost','price','pnl'))
    z+='</table></div>'+esc(d.get('warning',''))
    if 'since' in d:
        z+='<h3>净变动推算 · 对比 '+esc(d['since'])+'</h3>'
        for i in d['changes']:
            z+=f"""<p>{esc(i['name'])}　{'净增' if i['delta']>0 else '净减'} {abs(i['delta']):,}　估价 {i['avg'] or '未知'} <small>{esc(i.get('basis',''))}</small></p>"""
        if not d['changes']:z+='未发现净变化'
    return z+'<small>假定期间无反向交易、转入转出及除权等。成交时间、逐笔盈亏及未披露的融资无法确认。标准券不推算买卖。</small>'
rows=db.execute('select p.*,(select count(distinct root) from replies where post=p.id) as threads from posts p order by ts desc').fetchall()
s="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>高手A · 实盘档案</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#203343;font:15px/1.65 system-ui}nav{position:fixed;width:285px;background:#152e38;color:white;overflow:auto;height:100vh;padding:22px}a{color:#127869;text-decoration:none}nav a{display:block;color:white;padding:10px;border-bottom:1px solid #ffffff20}nav a:hover,.on{background:#27695f;border-radius:8px}small{color:#607884}nav small{color:#b1cdd2}input{width:100%;padding:10px;border:none;border-radius:5px;margin:12px 0}main{margin-left:285px;padding:30px;max-width:1250px}article{background:white;border:1px solid #dae2e6;padding:21px;border-radius:13px;margin-bottom:16px}aside{display:grid;grid-template-columns: minmax(215px,32%) minmax(0,1fr);gap:18px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:12px;margin-bottom:20px}strong{display:block;font-size:19px;color:#12685f}img{width:100%}table{width:100%;border-collapse:collapse;margin:12px 0;font-size:14px}td,th{text-align:right;padding:8px;white-space:nowrap;border-bottom:1px solid #dde6e9}td:first-child,th:first-child{text-align:left}h2,h1{margin:0 0 12px}p{white-space:pre-wrap;overflow-wrap:anywhere}blockquote{border-left:2px solid #c2d9d5;padding-left:14px;margin:10px 0 10px 12px}blockquote img{max-width:180px}b{color:#107864}[hidden]{display:none}@media(max-width:850px){nav{position:static;height:210px;width:auto}main{margin:0;padding:12px}aside{display:block}aside img{max-height:420px;object-fit:contain}}</style><nav><h2>高手A / 实盘档案</h2>"""
s+=f'{len(rows)} 篇 · {sum(not r["pages"] for r in rows)} 篇待登录补全<input placeholder="搜索标题或日期" oninput="document.querySelectorAll(\'nav a\').forEach(a=>a.hidden=!a.textContent.includes(this.value))">'
for r in rows:
    s+=f"""<a href="#{r['id']}"><small>{r['ts'][:10]} · {str(r['threads'])+' 个讨论' if r['pages'] else '摘要'}</small><br>{esc(r['title'])}</a>"""
s+='</nav><main></main>'
def branch(parent):
    buf=''
    for r in items.get(parent,[]):
        q=json.loads(r['quote'])
        if not parent and q:buf+='<small>引用未能唯一定位 · '+esc(q[2])+'</small>'
        name='<b>高手A</b>' if r['uid']==uid else esc(r['name'])
        buf+=f"""<blockquote>{name}　<small>{r['ts']}</small><p>{esc(r['body'])}</p>"""+''.join(map(pic,json.loads(r['media'])))+branch(r['id'])+'</blockquote>'
    return buf
with out.open('w',encoding='utf8') as f:
    f.write(s)
    for p in rows:
        k=p['id']
        s=f"""<template id="p{k}"><small>{p['ts']}　</small><a target="_blank" rel="noreferrer" href="{site}/a/{k}">淘股吧原帖 ↗</a><h1>{esc(p['title'])}</h1><article><p>{esc(p['body'])}</p></article>"""
        if not p['pages']:s+='仅公开摘要，登录后可尝试补全。'
        for m in json.loads(p['media']):
            fact=db.execute('select * from facts where file=?',(m['file'],)).fetchone()
            s+='<aside><article>原图 · 点击放大'+pic(m)+'</article><article><h2>账户与操作</h2>'+(report(json.loads(fact['result'])) if fact else '待识别')+'</article></aside>'
        s+='<h2>高手A参与的讨论 · '+str(p['threads'])+'</h2>'
        items={}
        for r in db.execute('select * from replies where post=? order by ts,id',(k,)):items.setdefault(r['parent'],[]).append(r)
        f.write(s+'<article>'+(branch(None) or ('未匹配到引用回复' if p['scanned'] else '评论待补全'))+'</article></template>')
    f.write("""<script>function show(){let t=document.getElementById('p'+location.hash.slice(1))||document.querySelector('template');if(!t)return;document.querySelector('main').replaceChildren(t.content.cloneNode(true));document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('on',a.hash.slice(1)==t.id.slice(1)));scrollTo(0,0)}onhashchange=show;show()</script></html>""")
print(len(rows),'篇',db.execute('select count(*) from replies').fetchone()[0],'条讨论记录')

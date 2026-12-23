"""直接读截图，估算只在可核对的连续快照之间进行。"""
from base import *
import re
from datetime import date

def parse(words):
    def anchor(key):
        return next((y for x,y,w,s in words if w==key),None)
    def num(x0,x1,y):
        if not y:return
        for x,h,w,s in words:
            if x0<x<x1 and abs(h-y)<.022 and s>.65:
                m=re.match(r'[+\-]?\d+(?:\.\d+)?',w.replace(',','').replace('−','-'))
                if m:return float(m[0])
    a=anchor('总资产')
    if a is None or not anchor('总市值'):return {'warning':'截图版式未识别，请核实原图'}
    pos=next((w for x,y,w,s in words if '仓位' in w and '%' in w),None)
    total=num(0,.30,a+.072)
    mv=num(0,.30,anchor('总市值')+.072)
    out=dict(total=total,mv=mv,cash=num(.31,.60,anchor('总市值')+.072),ratio=pos,
             floating=num(.32,.61,a+.072),daily=num(.64,.90,a+.072),stocks=[],finance=None)
    if not pos and total and mv is not None:out['ratio']=f'仓位约{mv/total:.1%}（市值推算）'
    for x,y,w,s in words:
        if w in ('融资余额','融资负债','融资欠款'):out['finance']=num(x-.12,x+.12,y+.072)
        if not (x<.25 and y>a+.60 and re.search('[一-龥]',w)):continue
        q=num(.56,.77,y)
        cost=num(.80,.98,y)
        value=num(0,.26,y+.058)
        price=num(.80,.98,y+.058)
        if None in (q,value,cost,price) or not q.is_integer() or q<0:continue
        if w.startswith('标准') and not q:continue
        stock=dict(name=w,qty=int(q),available=num(.56,.77,y+.058),pnl=num(.29,.55,y),
                   cost=cost,price=price,value=value,ok=abs(q*price-value)<1)
        out['stocks'].append(stock)
    out['complete']=bool(out['stocks']) and mv is not None and all(i['ok'] for i in out['stocks']) and abs(sum(i['value'] for i in out['stocks'])-mv)<1
    if not out['complete']:out['warning']='可见持仓与总市值未核平或表格不完整，暂停跨日推算'
    return out

def compare(old,cur):
    if not old.get('complete') or not cur.get('complete'):return []
    def index(d):return {re.sub('^[NC](?=[一-龥])','',i['name']):i for i in d['stocks'] if not i['name'].startswith('标准')}
    before,after=index(old),index(cur)
    changes=[]
    for name in sorted(before.keys()|after.keys()):
        b=before.get(name,{})
        c=after.get(name,{})
        n,m=b.get('qty',0),c.get('qty',0)
        if n==m:continue
        info=dict(name=name,delta=m-n,avg=None,time=None,profit=None)
        if n==0 and c.get('cost',0)>0:
            info.update(avg=c['cost'],basis='新增持仓成本近似')
        elif n>0 and not m and c.get('pnl') is not None and b.get('cost',0)>0:
            info.update(avg=round(b['cost']+c['pnl']/n,3),profit=c['pnl'],basis='原成本加清仓行盈亏除以原持股量')
        elif n>0 and m>n and b['cost']>0 and c['cost']>0:
            info.update(avg=round((m*c['cost']-n*b['cost'])/(m-n),3),basis='持仓成本总额差除以净增数量')
        if info['avg'] is not None and info['avg']<=0:info['avg']=None
        changes.append(info)
    return changes
def classify(words,d):
    text=' '.join(w for x,y,w,s in words)
    if '委托时间' in text and '委托/成交' in text:
        d['kind']='委托与成交'
        orders=[]
        def cell(y,left,right):
            return next((t for x,v,t,s in words if left<x<right and abs(v-y)<.023 and s>.7),'')
        for x,y,side,s in words:
            if x<.80 or side not in ('买入','卖出') or y<.42:continue
            name=cell(y,0,.27)
            status=cell(y+.055,.79,1)
            stamp=re.search(r'([012]\d:[0-5]\d:[0-5]\d)',cell(y+.055,0,.28))
            price=cell(y+.055,.29,.54)
            qty=cell(y+.055,.55,.77)
            if name and status in ('已成','部成','部撤') and stamp and re.fullmatch(r'\d+\.\d+',price) and qty.isdigit() and int(qty)>0:
                orders.append(dict(name=name,side=side,ordered=stamp[1],price=price,qty=int(qty),status=status))
        d['orders']=orders
    elif d['markers']:d['kind']='持仓分时标记'
    elif d.get('stocks') or d.get('total') is not None:d['kind']='账户持仓'
    elif '量比' in text or '分时' in text and '日K' in text:
        d['kind']='市场行情'
        d['security']=next((w for x,y,w,s in words if .32<x<.68 and .075<y<.18 and re.search('[一-龥]',w) and s>.8),None)
        d['code']=next((w for x,y,w,s in words if .28<x<.65 and .12<y<.24 and re.fullmatch(r'\d{6}',w)),None)
    elif '资产分析' in text:d['kind']='资产分析'
    else:d['kind']='待核实' if words else '无可读文字'

def rebuild():
    db=connect()
    previous=None
    query='select file,ocr,ts,f.post,p.media,f.result from facts f join posts p on p.id=f.post order by ts'
    for file,ocr,ts,k,media,saved in db.execute(query).fetchall():
        if file not in [m['file'] for m in json.loads(media)]:continue
        from charts import markers
        words=json.loads(ocr)
        d=parse(words)
        prior=json.loads(saved)
        d['markers']=prior['markers'] if 'markers' in prior else markers(imgs/file,words)
        classify(words,d)
        day=date.fromisoformat(ts[:10])
        if previous and (day-previous[0]).days in (1,2,3,4) and previous[1].get('complete') and d.get('complete'):
            d.update(since=str(previous[0]),changes=compare(previous[1],d))
        if 'stocks' in d:previous=(day,d)
        if dumps(d)!=saved:
            with db:db.execute('update facts set result=? where file=?',(dumps(d),file))
        print(day,d.get('total'),d.get('ratio'),len(d.get('stocks',[])),d.get('warning',''))
if __name__=='__main__':rebuild()

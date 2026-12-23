"""华福证券持仓分时图。由图形位置估读，保留像素与坐标依据。"""
import re

def markers(file,words):
    headers=[y for x,y,t,s in words if '均价' in t and x<.45]
    if not headers or not file.exists():return []
    import cv2,numpy as np
    im=cv2.imdecode(np.fromfile(file,np.uint8),1)
    if im is None:return []
    W=im.shape[1]
    b,g,r=cv2.split(im.astype('int16'))
    out=[]
    for h in headers:
        names=[(y,t) for x,y,t,s in words if x<.24 and h-.28<y<h-.085 and re.search('[一-龥]',t) and t not in ('明细','买入','卖出','行情','市值','持仓')]
        if not names:continue
        name=max(names)[1]
        if name.startswith('标准'):continue
        def value(y):
            for x,v,t,s in words:
                if x<.17 and abs(v-y)<.018 and re.fullmatch(r'-?\d+\.\d{2,3}-?',t):return float(t.rstrip('-'))
        top=h+.062
        zero=next((v for x,v,t,s in words if x>.8 and h+.18<v<h+.27 and '0.00%' in t),None)
        if not zero:continue
        high,mid,low=value(top),value(zero),value(2*zero-top)
        if mid is None and None not in (high,low):mid=(high+low)/2
        radius=zero-top+.022
        span=high-mid if None not in (high,mid) else None
        if span and low is not None and abs(mid-low-span)>.035:span=None
        y0=int((zero-radius-.008)*W)
        y1=int((zero+radius+.008)*W)
        for side,mask in [('卖出',(b-r>65)&(b>165)&(g>r+25)),('买入',(r-b>65)&(r>160)&(abs(b-g)<34)&(g>42))]:
            region=mask[y0:y1].astype('uint8')
            region=cv2.morphologyEx(region,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
            for x,y,w,hgt,area in cv2.connectedComponentsWithStats(region)[2][1:]:
                if not (.024<w/W<.051 and .026<hgt/W<.061 and area>w*hgt*.44):continue
                px=int(x+w/2)
                py=int(y0+y+hgt)
                if not .032<px/W<.965:continue
                mins=round(240*(px/W-.05)/.90)
                mins=max(0,min(240,mins))
                clock=570+mins+(90 if mins>120 else 0)
                when=f'{clock//60:02d}:{clock%60:02d}'
                if mins<=3:when='开盘附近'
                if abs(mins-120)<=2:when='午间分界附近'
                price=None
                if span and span>0:
                    price=round(mid+span*max(-1,min(1,(zero-py/W)/radius)),2)
                    if price<=0:price=None
                out.append(dict(name=name,side=side,time=when,price=price,pixel=[px,py],scale=[high,mid,low]))
    return out

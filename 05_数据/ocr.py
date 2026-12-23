from base import *
from rapidocr_onnxruntime import RapidOCR
import numpy as np
from PIL import Image
db=connect()
ocr=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
for k,media in db.execute("select id,media from posts order by ts desc").fetchall():
    for item in json.loads(media):
        f=imgs/item['file']
        if not f.exists() or db.execute('select 1 from facts where file=?',(f.name,)).fetchone():continue
        try:
            pic=Image.open(f).convert('RGB')
            result,_=ocr(np.array(pic)[:,:,::-1].copy())
            words=[[round(sum(i[0] for i in box)/4/pic.width,4),round(sum(i[1] for i in box)/4/pic.width,4),txt,round(score,3)] for box,txt,score in result or []]
            with db:db.execute('insert or ignore into facts values(?,?,?,?,?)',(f.name,k,dumps(words),'{}',None))
            print(k,len(words),flush=True)
        except Exception as e:print(k,e,flush=True)

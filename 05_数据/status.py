from base import *
db=connect()
for label,sql in [
 ('主帖索引','select count(*) from queue'),
 ('已取正文','select count(*) from posts where pages>0'),
 ('待补摘要','select count(*) from posts where pages=0'),
 ('评论完成','select count(*) from posts where scanned>0 and scanned=pages'),
 ('讨论组','select count(distinct root) from replies'),
 ('讨论记录','select count(*) from replies'),
 ('高手A回复','select count(*) from replies where uid="5727139"'),
 ('引用待核','select count(*) from replies where parent is null and quote!="[]"'),
 ('已OCR','select count(*) from facts'),
 ('有待处理错误','select count(*) from queue where err is not null')]:
    print(label,db.execute(sql).fetchone()[0])
for parts in db.parts.values():
    for p in parts:
        print(p.name,round(p.stat().st_size/1048576,3),'MiB')
        assert p.stat().st_size<=db.limit
        with sqlite3.connect(p) as src:
            assert src.execute('pragma quick_check').fetchone()[0]=='ok'

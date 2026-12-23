from pathlib import Path
import json,sqlite3
ROOT=Path(__file__).resolve().parents[1]
cfg=json.loads((ROOT/'config.json').read_text('utf8'))
def path(key):return ROOT/cfg[key]
imgs=path('截图')
imgs.mkdir(parents=True,exist_ok=True)
def connect():
    from shards import Store
    db=sqlite3.connect(':memory:',factory=Store)
    db.row_factory=sqlite3.Row
    db.executescript("""
    create table if not exists posts(id text primary key,title text,ts text,body text,media text,pages integer,scanned integer default 0,updated text);
    create table if not exists replies(id text primary key,post text,root text,parent text,uid text,name text,ts text,body text,media text,quote text);
    create index if not exists bypost on replies(post);
    create table if not exists queue(id text primary key,err text);
    create table if not exists facts(file text primary key,post text,ocr text,result text,review text);
    """)
    return db.setup({path('原帖库'):('posts','replies','queue'),path('分辨库'):('facts',)},int(cfg['分库上限MiB']*1048576))
uid='5727139'
site='https://www.tgb.cn'
home=site+'/blog/'+uid
def dumps(x):return json.dumps(x,ensure_ascii=False)

"""跨分片查询用内存镜像，事务仅回写变动行。采集程序单写。"""
import sqlite3
from contextlib import closing

class Store(sqlite3.Connection):
    def setup(self, files, limit):
        self.limit=limit
        self.files=files
        self.parts={}
        self.owners={}
        self.execute('create temp table dirty(t,k,primary key(t,k))')
        for base,tables in files.items():
            parts=[base]+sorted(base.parent.glob(base.stem+'.[0-9]*.sqlite'))
            self.parts[base]=parts
            for p in parts:
                with closing(sqlite3.connect(p)) as src:
                    self.prepare(src,'main',tables)
                    for t in tables:
                        for row in src.execute('select * from '+t):
                            self.execute('insert into '+t+' values('+','.join('?'*len(row))+')',row)
                            self.owners[t,row[0]]=p
            for t in tables:
                key='file' if t=='facts' else 'id'
                for action,ref in [('insert','new'),('update','new'),('delete','old')]:
                    self.execute(f"""create temp trigger mark_{t}_{action} after {action} on {t}
                    begin insert or replace into dirty values('{t}',{ref}.{key}); end""")
        super().commit()
        return self

    def prepare(self,db,schema,tables):
        size=db.execute(f'pragma {schema}.page_size').fetchone()[0]
        n=self.limit//size
        if n<10 or db.execute(f'pragma {schema}.max_page_count={n}').fetchone()[0]>n:
            raise ValueError('分库上限过低或现有分片已超过上限')
        for t in tables:
            sql=self.execute("select sql from sqlite_master where type='table' and name=?",(t,)).fetchone()[0]
            db.execute(sql.replace('CREATE TABLE ',f'CREATE TABLE IF NOT EXISTS {schema}.',1))
        if 'replies' in tables:db.execute(f'create index if not exists {schema}.bypost on replies(post)')

    def save(self,base,rows,fresh=False):
        parts=self.parts[base]
        dst=parts[-1]
        if fresh:dst=base.with_name(f'{base.stem}.{len(parts):05d}.sqlite')
        origins={self.owners.get(pair) for pair in rows}-{None,dst}
        try:
            with closing(sqlite3.connect(dst,timeout=30)) as disk:
                self.prepare(disk,'main',self.files[base])
                names={dst:'main'}
                for i,p in enumerate(origins):
                    disk.execute(f'attach database ? as old{i}',(str(p),))
                    names[p]=f'old{i}'
                with disk:
                    for (t,k),row in rows.items():
                        old=self.owners.get((t,k))
                        if old and (old!=dst or row is None):
                            key='file' if t=='facts' else 'id'
                            disk.execute(f'delete from {names[old]}.{t} where {key}=?',(k,))
                        if row is not None:
                            disk.execute(f'insert or replace into main.{t} values('+','.join('?'*len(row))+')',row)
        except sqlite3.OperationalError as err:
            if err.sqlite_errorcode!=sqlite3.SQLITE_FULL:raise
            if not fresh:return self.save(base,rows,True)
            if len(rows)==1:raise ValueError('单条数据超出分库上限') from err
            pairs=list(rows.items())
            mid=len(pairs)//2
            self.save(base,dict(pairs[:mid]),True)
            return self.save(base,dict(pairs[mid:]))
        if fresh:parts.append(dst)
        for pair,row in rows.items():
            if row is None:self.owners.pop(pair,None)
            else:self.owners[pair]=dst

    def flush(self):
        for base,tables in self.files.items():
            rows={}
            for t,k in self.execute('select t,k from dirty'):
                if t in tables:
                    key='file' if t=='facts' else 'id'
                    rows[t,k]=self.execute(f'select * from {t} where {key}=?',(k,)).fetchone()
            if rows:self.save(base,rows)
        self.execute('delete from dirty')

    def commit(self):
        self.flush()
        super().commit()

    def __exit__(self,typ,val,tb):
        if typ is None:
            try:self.flush()
            except Exception:
                self.rollback()
                raise
        return super().__exit__(typ,val,tb)

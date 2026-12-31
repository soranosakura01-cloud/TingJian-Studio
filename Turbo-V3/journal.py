import os,json,uuid,msvcrt,re
from pathlib import Path
class Journal:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(exist_ok=True)
        self.path=self.root/'last.json'
        self.guard=open(self.root/'writer.lock','a+b')
        self.guard.seek(0)
        msvcrt.locking(self.guard.fileno(),msvcrt.LK_NBLCK,1)
        self.current=None
        self.previous=None
    def load(self):
        if not self.path.exists():return None
        d=json.loads(self.path.read_text('utf8'))
        if not re.fullmatch('[0-9a-f]{32}',d['id']):raise ValueError('记录格式无效')
        if (self.root/(d['id']+'.recast.json')).is_file():
            from pending_recast import adopt
            d=adopt(self.root,d)
        self.current=self.root/(d['id']+'.pcm')
        if not self.current.exists():raise ValueError('找不到上次音频')
        return d
    def new(self,meta):
        self.previous=self.current
        meta['id']=uuid.uuid4().hex
        self.current=self.root/(meta['id']+'.pcm')
        return self.current
    def save(self,meta,tape):
        with tape.lock:
            tape.file.flush()
            os.fsync(tape.file.fileno())
            meta['bounds']=tape.bounds
            meta['times']=tape.times
        tmp=self.path.with_suffix('.tmp')
        with tmp.open('w',encoding='utf8') as f:
            f.write(json.dumps(meta,ensure_ascii=False,separators=(',',':')))
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,self.path)
        if self.previous and self.previous!=self.current:
            try:
                self.previous.unlink(missing_ok=True)
                self.previous.with_suffix('.dry').unlink(missing_ok=True)
            except OSError:pass
            self.previous=None
    def close(self):
        self.guard.close()


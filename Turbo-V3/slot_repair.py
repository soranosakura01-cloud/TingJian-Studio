"""Resolve stale references once per mix, never scan the entire library."""
import hashlib
from pathlib import Path
import cue_sheet as cue

class Repair:
    def __init__(self,root):
        self.root=Path(root)
        self.names={};self.pools={};self.selector=None
        self.changed={};self.empty=set()
    def pick(self,b,k,name):
        if not name or (b,k) not in cue.SLOTS:return name
        key=b,k,name
        if key in self.names:return self.names[key]
        p=cue.folder(b,k,self.root)/name
        if Path(name).name!=name or ':' in name or p.suffix.lower() not in cue.EXT:return name
        if p.is_file():self.names[key]=name;return name
        if k=='智能拟音':self.empty.add((b,k));return ''
        if (b,k) not in self.pools:
            from take_index import Selection
            import soundfile as sf
            if self.selector is None:self.selector=Selection(self.root)
            candidates=[]
            for path in cue.files(b,k,self.root):
                if not self.selector.allowed(path):continue
                try:
                    a=sf.info(str(path))
                    if a.duration>=.04 and 6000<=a.samplerate<=192000 and 1<=a.channels<=8:candidates.append(path)
                except (OSError,RuntimeError,ValueError):continue
            if b=='BGM':
                import music_guard
                candidates=[p for p in candidates if not music_guard.reason(k,p.name)]
            self.pools[b,k]=self.selector.rank(candidates)
        pool=self.pools[b,k]
        if pool:
            n=int.from_bytes(hashlib.blake2s(name.encode(),digest_size=4).digest(),'little')
            value=pool[n%len(pool)].name
            self.changed[key]=value
        else:
            value='';self.empty.add((b,k))
        self.names[key]=value
        return value
    def options(self,b,k,old,replaced):
        if not isinstance(old,dict):return old
        opt=old
        if replaced:
            opt=old.copy()
            for tag in ('段','起点','终点','取样','_sync'):opt.pop(tag,None)
        for tag,slot in (('_steps',k),('_puddle','赤足·浅水'),('_alt',old.get('交替'))):
            if not old.get(tag):continue
            val=old[tag]
            new=self.pick(b,slot,val) if tag=='_alt' else [f for f in (self.pick(b,slot,v) for v in val) if f]
            if new!=val:
                if opt is old:opt=old.copy()
                opt[tag]=new
        return opt
    def events(self,events):
        result=events.copy()
        for i,line in events.items():
            for j,(b,k,f,o) in enumerate(line):
                if b not in ('SFX','AMB','BGM') or not f:continue
                new=self.pick(b,k,f)
                opt=self.options(b,k,o,new!=f)
                if new!=f or opt is not o:
                    if result[i] is line:result[i]=list(line)
                    result[i][j]=[b,k,new,opt]
        return result
    def layers(self,layers):
        return [[k,v] if (v:=self.pick('SFX',k,f)) else None for k,f in (x or ('','') for x in layers)]
    def track(self,t):
        old=t['file'];k=t['slot'];b=t['bus']
        new=self.pick(b,k,old)
        if not new:return False
        if new!=old:
            t.update(file=new,pos=0)
            for key in ('a','b','norm'):t.pop(key,None)
            if 'opt' in t:t['opt']=self.options(b,k,t['opt'],True)
        if t.get('layers'):t['layers']=self.layers(t['layers'])
        return True
    def note(self):
        return (f'同槽替补 {len(self.changed)} 个文件' if self.changed else '')+(' · 已跳过无可用素材的槽位 '+ '、'.join(k for b,k in sorted(self.empty)[:5]) if self.empty else '')


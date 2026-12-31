"""Streaming, stereo-linked waveform-similarity overlap-add at 24 kHz.
Progress and seeks always use original cache coordinates."""
import os,json,uuid
from pathlib import Path
import numpy as np
import cast_memory as memory,voice_bank as bank

HOP=720
OVER=384
SEARCH=300
FADE=(.5-.5*np.cos(np.linspace(0,np.pi,OVER,dtype='f')))[:,None]
class Stretch:
    def __init__(self):
        self.tail=None
        self.error=0.
    def pull(self,tape,pos,end,ratio):
        if ratio==1 and self.tail is None:
            x=tape.read(pos,min(HOP,end-pos))
            return x,len(x)
        exact=HOP*ratio+self.error
        step=min(end-pos,round(exact))
        self.error=exact-step
        n=HOP if pos+step<end else max(1,round(step/ratio))
        final=pos+step>=end
        search=SEARCH if self.tail is not None and ratio!=1 and not final else 0
        start=max(0,pos-search)
        # Never peek at future dialogue on a seek or across the speaker boundary.
        x=tape.read(start,min(end-start,pos-start+search+n+OVER))
        if not len(x):raise IOError('播放缓存读取失败')
        a=x.reshape(len(x),-1)
        at=pos-start
        if search and len(a)>=OVER:
            # One shared offset for L/R. Normalize so loud transients don't win by gain.
            ref=self.tail.mean(axis=1)
            mono=a[:2*search+OVER].mean(axis=1)
            corr=np.correlate(mono,ref,'valid')
            power=np.concatenate(([0.],np.cumsum(mono*mono,dtype='d')))
            score=corr/np.sqrt((power[OVER:]-power[:-OVER]+1e-9)*(ref@ref+1e-9))
            offsets=np.arange(len(score))-at
            score-=.065*(offsets/SEARCH)**2
            score[(offsets>search)|(offsets < -search)]=-10
            at=int(score.argmax())
        y=a[at:at+n+OVER].copy()
        if len(y)<n+OVER:
            y=np.pad(y,((0,n+OVER-len(y)),(0,0)))
        if self.tail is not None:
            y[:OVER]=self.tail*(1-FADE)+y[:OVER]*FADE
        self.tail=None if final or ratio==1 else y[n:].copy()
        if final:self.error=0.
        return (y[:n,0] if x.ndim==1 else y[:n]),step

def valid(r):
    return isinstance(r,(float,int)) and .75<=r<=1.35
def read(root):
    file=root/'speeds.json'
    if not file.exists():return {}
    data=json.loads(file.read_text('utf8'))
    if not isinstance(data,dict):raise ValueError('语速记录格式错误')
    return data
def labels(d):
    names=list(d.get('names16') or ['旁白'])
    names+=['']*(16-len(names))
    selection=d.get('selection')
    if selection:
        for i,label in enumerate(selection[0]):
            if label and not list(memory.keys(names[i])) and i:names[i]=label
    for i,label in d.get('speed_names',{}).items():
        if not list(memory.keys(names[int(i)])):names[int(i)]=label
    return names
def aliases(root,d):
    book=d.get('book') or '默认'
    known=memory.load(root).get(book,{})
    ids=[['@旁白']]
    for label in labels(d)[1:16]:
        group=list(memory.keys(label))
        for name in group.copy():
            if name in known:
                group.extend(memory.keys(known[name][3]))
        ids.append(list(dict.fromkeys('角色/'+n for n in group)))
    return ids+[[] for _ in range(16-len(ids))]
def load(root,d):
    data=read(root).get(d.get('book') or '默认',{})
    values=list((d.get('mix') or {}).get('rates',[1.10]+[1.]*16))
    if valid(data.get('总语速')):values[0]=data['总语速']
    for i,names in enumerate(aliases(root,d)):
        for name in names:
            if valid(data.get(name)):
                values[i+1]=data[name];break
        if not names and valid(d.get('local_speeds',{}).get(str(i))):
            values[i+1]=d['local_speeds'][str(i)]
    return values
def store(root,d,idx,value):
    if not valid(value):raise ValueError('语速超出范围')
    names=aliases(root,d)[idx-1] if idx else ['总语速']
    if not names:
        d.setdefault('local_speeds',{})[str(idx-1)]=value
        return
    all_data=read(root)
    book=all_data.setdefault(d.get('book') or '默认',{})
    for name in names:book[name]=value
    tmp=root/(uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(all_data,ensure_ascii=False,indent=1),'utf8')
        os.replace(tmp,root/'speeds.json')
    finally:tmp.unlink(missing_ok=True)
def configure(tape,d,root):
    if not d or d.get('engine')!=5 or not d.get('cast'):return
    tape.speakers=tuple(bank.who(t) for t in d['spoken'])
    tape.baked=tuple((d.get('mix') or {}).get('rates',[1.]*17))
    plan=d.get('mix') or {}
    if plan.get('stereo') and d.get('dry_bounds') and not plan.get('voice_only') and hasattr(tape,'file'):
        from live_stems import Live
        tape.dry_path=Path(tape.file.name).with_suffix('.dry')
        if len(d['dry_bounds'])==1 or tape.dry_path.is_file():
            tape.stems=Live(tape,d)
    tape.set_rates(load(root,d))



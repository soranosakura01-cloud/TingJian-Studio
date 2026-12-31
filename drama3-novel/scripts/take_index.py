"""Local, replaceable measurements. No audio analysis on playback."""
import json,os,threading,math,random
from pathlib import Path
from functools import lru_cache
lock=threading.RLock()
def write(path,data):
 tmp=path.with_suffix('.'+str(os.getpid())+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8');tmp.replace(path)
def load(path):
 try:return json.loads(path.read_text('utf8'))
 except (OSError,ValueError):return {}
def key(root,p):return p.relative_to(root).as_posix()
def stamp(p):
 s=p.stat();return [s.st_size,s.st_mtime_ns]
def inspect(p,bus):
 import numpy as np,soundfile as sf
 with sf.SoundFile(p) as f:
    r=f.samplerate;dur=len(f)/r
    if not len(f):raise ValueError('空文件')
    size=4 if bus=='BGM' else 12 if bus=='SFX' else 5
    positions=np.linspace(0,max(0,dur-size),min(42 if bus=='BGM' else 3,math.ceil(dur/size)) if bus!='SFX' else 1)
    stats=[];peak=clips=total=0
    for pos in positions:
        f.seek(int(pos*r));x=f.read(size*r,dtype='float32',always_2d=True)
        if not len(x) or not np.isfinite(x).all():raise ValueError('解码异常')
        peak=max(peak,float(np.max(abs(x))));clips+=int((abs(x)>.9998).sum());total+=x.size
        x=x.mean(1);k=max(1,r//100)
        a=np.pad(x,(0,-len(x)%k)).reshape(-1,k)
        env=np.sqrt(np.mean(a*a,axis=1));db=lambda y:round(20*math.log10(max(1e-7,y)),2)
        stats.append([round(float(pos),3),db(np.sqrt(np.mean(x*x))),db(np.maximum(np.diff(env),0).mean() if len(env)>1 else 0)])
    rec=dict(seconds=round(dur,3),peak=db(peak),clip=round(clips/total,5),level=stats[len(stats)//2][1])
    if bus=='BGM':rec['curve']=stats
    if bus=='SFX':
        ix=np.flatnonzero(env>max(.00005,max(env)*.055))
        if len(ix):
            rec.update(first=int(ix[0])/100,last=(int(ix[-1])+1)/100,hits=int((np.diff(ix)>13).sum()+1))
        rec.update(bright=round(float(np.std(np.diff(x))/max(1e-6,np.std(x))),3) if len(x)>1 else 0)
    return rec
def scan(root,progress=lambda *_:None,paths=None):
 root=Path(root);index=root/'.film-index.json';data=load(index)
 if paths is None:paths=[p for bus in ('BGM','SFX','AMB') for p in (root/bus).rglob('*') if p.suffix.lower() in ('.flac','.wav','.ogg','.mp3') and p.is_file() and not p.is_symlink()]
 fresh={};new=0
 for j,p in enumerate(paths):
    try:
        k=key(root,p);sig=stamp(p)
        if data.get(k,{}).get('stamp')==sig:continue
        try:row=inspect(p,k.split('/')[0])
        except Exception as e:row={'error':str(e)[:80]}
        fresh[k]=dict(row,stamp=sig);new+=1
    except OSError:pass
    finally:
        if j%20==0:progress(j,len(paths))
 with lock:
    data=load(index);data.update(fresh);write(index,data)
 return len(paths),new,sum('error' in x for x in data.values())
def vote(root,p,value):
 with lock:
    path=root/'.film-prefs.json';d=load(path);k=key(root,p)
    if value:d[k]=value
    else:d.pop(k,None)
    write(path,d)
@lru_cache(6)
def cached(path,modified):return load(path)
def records(path):
 try:return cached(path,path.stat().st_mtime_ns)
 except OSError:return {}
class Selection:
 def __init__(self,root):
    self.root=Path(root);self.data=records(self.root/'.film-index.json');self.pref=records(self.root/'.film-prefs.json')
    self.ready={}
 def info(self,p):
    if p not in self.ready:
        d=self.data.get(key(self.root,p),{})
        try:self.ready[p]=d if d and stamp(p)==d['stamp'] else {}
        except OSError:self.ready[p]={'error':'不存在'}
    return self.ready[p]
 def allowed(self,p):
    d=self.info(p)
    return self.pref.get(key(self.root,p))!='禁用' and 'error' not in d and d.get('peak',0)>-72
 def rank(self,pool):
    good=[p for p in pool if self.allowed(p)]
    if not good:return []
    def cost(p):
        d=self.info(p);v=self.pref.get(key(self.root,p))
        return (5 if v=='少用' else -2 if v=='喜欢' else 0)+3*(d.get('clip',0)>.004)+2*(d.get('peak',0)<-48)+int(d.get('first',0)>.45)
    best=min(map(cost,good))
    return [p for p in good if cost(p)==best]
 def score(self,p,opt):
    if not opt.get('_score') or any(k in opt for k in ('起点','终点','段')):return
    import score_cache
    if score_cache.apply(p,self.root,opt):return
    d=self.info(p);curve=d.get('curve',[])
    if len(curve)<3:return
    length=min(d['seconds'],max(9,opt.get('_span',18)))
    rows=[x for x in curve if x[0]<=d['seconds']-length and x[1]>-56]
    if not rows:return
    mood=opt['_score'];target={'铺垫':.24,'叙事':.47,'推进':.72,'高潮':.92}[mood]
    rows.sort(key=lambda x:x[1]+.22*x[2])
    opt['起点']=rows[round(target*(len(rows)-1))][0]
if __name__=='__main__':
 import sys
 print(scan(Path(sys.argv[1]),lambda i,n:print(i,n,flush=True) if i%300==0 else None))


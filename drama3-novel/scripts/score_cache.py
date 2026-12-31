"""Cache only derived descriptors. Never decode the music library on the playback path."""
from pathlib import Path
import numpy as np,soundfile as sf,json,os,time,functools,threading
from concurrent.futures import ThreadPoolExecutor
def stamp(p):
 s=p.stat();return [s.st_size,s.st_mtime_ns,3]
def describe(p):
 with sf.SoundFile(p) as f:
    sr=f.samplerate;hop=round(sr/50);vals=[];spectra=[]
    for z in f.blocks(blocksize=hop*800,dtype='float32',always_2d=True):
        x=z[:len(z)//hop*hop:1,0].reshape(-1,hop)
        for window in range(0,len(z)-4096,sr//2):
            a0=z[window:window+4096].mean(axis=1)
            spectra.append(abs(np.fft.rfft(a0*np.hanning(4096)))**2)
        if len(x):vals.append(np.stack([(x*x).mean(1),(np.diff(x,axis=1)**2).mean(1)]))
    a=np.sqrt(np.hstack(vals));dur=len(f)/sr
 if a.shape[1]<50 or not np.isfinite(a).all():raise ValueError('无有效信号')
 dt=hop/sr
 flux=np.maximum(np.diff(np.log1p(100*a),axis=1,prepend=0),0).mean(0)
 flux=np.minimum(flux,np.quantile(flux,.995));m=flux-flux.mean()
 length=1<<(2*len(m)-1).bit_length()
 ac=np.fft.irfft(abs(np.fft.rfft(m,length))**2,length)[:55];ac/=max(ac[0],1e-8)
 lag=18+int(np.argmax(ac[18:48]));conf=float(ac[lag])
 phase=int(np.argmax([flux[i::lag].mean() for i in range(lag)]))
 db=10*np.log10(1e-10+np.mean(a[0,:len(m)//25*25].reshape(-1,25)**2,axis=1))
 db=np.convolve(np.pad(db,(1,1),'edge'),np.ones(3)/3,'valid')
 good=np.where(db>max(-65,db.max()-34))[0]
 if not len(good):raise ValueError('静音')
 lo,hi=np.percentile(db[good],[8,96])
 energy=np.clip((db-lo)/max(hi-lo,5),0,1)
 peaks=[]
 for i in range(0,len(m),75):
    j=i+int(np.argmax(flux[i:i+75]))
    if flux[j]>.001:peaks.append([round(j*dt,3),round(float(flux[j]/flux.max()),3)])
 spec=np.sum(spectra,axis=0);freq=np.fft.rfftfreq(4096,1/sr)
 spec=spec/max(float(spec.sum()),1e-14)
 bass=round(float(spec[(freq>=35)&(freq<=180)].sum()),4)
 centroid=round(float((freq*spec).sum()),2)
 rms=round(float(10*np.log10(1e-12+np.mean(a[0]**2))),2)
 attacks=round(float(np.count_nonzero((flux[1:-1]>flux[:-2])&(flux[1:-1]>=flux[2:])&(flux[1:-1]>.16))/dur),3)
 return dict(bass=bass,centroid=centroid,rms_db=rms,attacks=attacks,stamp=stamp(p),seconds=round(dur,3),bpm=round(60/(lag*dt),2) if conf>.08 else None,confidence=round(conf,3),phase=round(phase*dt,4),step=25*dt,energy=energy.round(2).tolist(),accents=peaks,first=round(good[0]*25*dt,3),last=round(min(dur,(good[-1]+1)*25*dt),3),crest=round(int(db.argmax())*25*dt,3))
@functools.lru_cache(3)
def load(path,t):
 try:return json.loads(path.read_text('utf8'))
 except Exception:return {}
def data(root):
 p=root/'.score-v2.json'
 return load(p,p.stat().st_mtime_ns) if p.exists() else {}
def info(p,root):
 try:
    rec=data(root).get(p.relative_to(root).as_posix(),{})
    if rec.get('stamp')==stamp(p) and 'energy' in rec:return rec
 except (OSError,ValueError):pass
 return {}
guard=threading.Lock()
def scan(root,workers=2,notify=lambda i,n:None):
 with guard:
    db={k:d for k,d in data(root).items() if (root/k).is_file()};todo=[]
    for p in (root/'BGM').rglob('*'):
        if p.suffix.lower() in ('.wav','.mp3','.ogg','.flac') and not p.is_symlink() and p.is_file() and not info(p,root):todo.append(p)
    def job(p):
        try:return describe(p)
        except Exception as e:return {'error':str(e)}
    out=root/'.score-v2.json'
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i,(p,d) in enumerate(zip(todo,pool.map(job,todo)),1):
            db[p.relative_to(root).as_posix()]=d
            if i%40==0 or i==len(todo):
                tmp=out.with_suffix('.%d.tmp'%os.getpid());tmp.write_text(json.dumps(db,ensure_ascii=False,separators=(',',':')),'utf8');os.replace(tmp,out)
                notify(i,len(todo))
    return len(todo),len(db),[(k,v['error']) for k,v in db.items() if 'error' in v]
if __name__=='__main__':
 import sys
 t=time.perf_counter();print(scan(Path(sys.argv[1]),5,lambda *a:print(*a,flush=True)),time.perf_counter()-t)



def pick(p,root,o):
 if not (o.get('选段') or o.get('_score')) or any(k in o for k in ('段','终点','起点','_manual_edit','_region')):return
 rec=info(p,root)
 if not rec:return
 mood=o.get('选段') or o['_score']
 target={'推进':.68,'高潮':.9,'铺垫':.27,'叙事':.47}.get(mood,.48)
 span=max(2,o.get('_span',15));t=o.get('_sync',[span*.6])[0]
 lo=rec['first'];hi=rec['last']-span-1.1
 sync=bool(o.get('_sync'))
 duration=rec['seconds'];period=duration-.7
 if hi<=lo:
    # Keep at least 54% of a long cue. Spatial.loop crossfades the last 700 ms.
    hi=rec['last']-max(4,(rec['last']-lo)*.54)-1.1
    if hi<=lo:return
 step=rec['step'];curve=np.asarray(rec['energy'])
 grid=np.arange(lo,hi+.001,1.5);strong=np.zeros(len(grid))
 if sync:
    pairs=[]
    for n in range(min(40,1+int(t/max(.1,period-hi)))):
        for a,s in rec['accents']:
            start=(a-t+n*period)/(1+n)
            if lo<=start<=hi and start+(.71 if n else 0)<=a<period:pairs.append((start,s))
    if pairs:grid,strong=map(np.asarray,zip(*pairs))
 def local(dt):
    return grid+np.mod(dt,np.maximum(.1,period-grid))
 def energy(dt):return curve[np.clip(np.rint(local(dt)/step).astype(int),0,len(curve)-1)]
 z=energy(t);pre=energy(max(0,t-2.4));post=energy(min(span,t+1.9))
 mean=sum(energy(span*w) for w in (.1,.3,.5,.7,.9))/5
 entry=sum(energy(dt) for dt in (.5,1.5,2.5,3.5,5))/5
 cost=.55*abs(mean-target)+.4*abs(z-min(1,target+(.13 if sync else 0)))+.22*np.maximum(0,pre-z)+.14*np.maximum(0,post-z)
 cost+=(.95 if target>.8 else .37)*abs(entry-target)
 if sync:
    cost-=strong*(.24 if target>.6 else .12)
    if rec['bpm']:
        beat=(local(t)-rec['phase'])*rec['bpm']/60
        cost+=.09*abs(beat-np.rint(beat))
 j=int(cost.argmin())
 return float(cost[j]),round(float(grid[j]),4),round(float(strong[j]),3),rec['bpm']
def apply(p,root,o):
 r=pick(p,root,o)
 if not r:return False
 cost,start,accent,tempo=r
 o.update(起点=start,_auto_music=True,_accent=accent,_tempo=tempo)
 return True
def align(d,root):
 from cine_plan import prepare
 import cue_sheet as c
 q=d['mix']['events']
 if not any(e[0]=='BGM' and e[-1].get('_auto_music') for seq in q.values() for e in seq):return
 prepare(q,d['parts'],d['bounds'],d['times'])
 for seq in q.values():
    for b,k,f,o in seq:
        if b=='BGM' and o.get('_auto_music') and o.get('_sync') and not o.get('_manual_edit') and not o.get('_region'):
            old=o.pop('起点',0)
            if not apply(c.folder(b,k,root)/f,root,o):o['起点']=old


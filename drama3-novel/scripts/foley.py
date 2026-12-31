"""Build an audition folder from local, authorized Foley recordings. No network operations."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
import soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly,find_peaks
from scipy.ndimage import uniform_filter1d
from functools import lru_cache
R=48000
def frame(s):return round(s*R)
def filt(x,hz,mode='lowpass'):return sosfilt(butter(2,hz,mode,fs=R,output='sos'),x)
def edge(x,attack,release):
 x=x.copy()
 for v,t in ((x,attack),(x[::-1],release)):
  k=min(frame(t),len(x)//2)
  if k:v[:k]*=np.sin(np.linspace(0,np.pi/2,k))**2
 return x
@lru_cache(None)
def load(i):
 f=Path(meta[str(i)]['path'])
 x,s=sf.read(f,always_2d=True,dtype='float32')
 assert s>=44100 and np.isfinite(x).all()
 y=filt(resample_poly(x.mean(1),R,s),57,'highpass')
 env=np.sqrt(np.maximum(0,uniform_filter1d(y*y,240)))[::96]
 peaks=find_peaks(np.pad(env,(1,1)),distance=225,height=env.max()*.34)[0]-1
 assert len(peaks)
 return y,peaks*96
def take(i,span,wet=False):
 y,peaks=load(i)
 peak=int(rng.choice(peaks));beg=max(0,peak-frame(.15 if wet else .084))
 th=abs(y[beg:peak+240]).max()*.075
 idx=np.flatnonzero(abs(y[beg:peak+240])>=th)
 start=max(0,beg+idx[0]-frame(.006)) if idx.size else beg
 if wet and len(y)>R:start=max(0,peak-frame(min(span*.36,.12)))
 z=y[start:start+frame(span)]
 assert len(z)>800
 events.append([int(i),round(start/R,4),len(z)/R])
 return edge(z,.009 if wet else .001,.055 if wet else .032)
def norm(x):
 peak=np.sqrt(max(1e-12,uniform_filter1d(x*x,960).max()))
 return x/max(peak,np.max(abs(x))*.19)
def hit(kind,variant,index,period):
 n=frame(min(.83,period*1.27));out=np.zeros(n)
 def add(i,dt,gain,hz,dur,ratio=1.,wet=False):
  off=frame(dt)
  z=take(i,dur,wet)
  z=filt(resample_poly(z,round(100*ratio*rng.uniform(.97,1.03)),100),hz)
  z=edge(norm(z[:n-off]),.005 if wet else .0008,min(.09,period*.24))
  out[off:off+len(z)]+=z*gain
 j=variant if index%3!=2 else (variant+2)%6
 body=[268,159,194,191,139,169]
 punch=[113,152,242,268,139,67]
 soft=[258,185,259,95,151,135]
 gel=[89,17282,65,17451,179,17079]
 if kind==0:
  add(punch[j],.006,.78,[9600,8000,9000,7200,8100,7400][variant],.27)
  add(body[(variant*3+index%2+1)%6],rng.uniform(.009,.017),.56,960,.30,1.13)
  if variant in (2,3,5):add(114605,.013,.26,6400,.18)
 elif kind==1:
  add(soft[j],.009,.69,5800,.29,1.12)
  add(body[(j+4)%6],.015,.42,580,.32,1.25)
  add(gel[(variant*2+index%2)%6],.026,.59,4900,min(.39,period*.92),1.05,True)
  if variant%2:add([17584,17387,17078][variant//2],.041,.22,3800,.30,1.16)
 else:
  span=min(.61,period*.95)
  add(gel[j],.005,.86,4200,span,1.13,True)
  add(gel[(j+3)%6],span*.29,.52,2900,span*.72,1.23,True)
  add([89,65,179][(index%2+variant)%3],span*.55,.28,5900,span*.55,.96,True)
 return edge(norm(out),.003,min(.055,period*.21))
def make(out):
 global rng,events
 records=[];seen=set()
 for k,kind in enumerate(['肉体拍击','湿软刺入','黏液摩擦']):
  for j,(speed,base,count) in enumerate([('单次',1,1),('慢速',.91,5),('快速',.43,10),('极速',.237,17)]):
   for v in range(6):
    events=[];rng=np.random.default_rng(93100+k*100+j*10+v)
    period=base*[.91,.95,1,1.04,1.09,1.13][v]
    t=.012;mix=np.zeros(7*R);starts=[]
    for i in range(count):
     a=hit(k,v,i,period)
     pos=frame(t);starts.append(round(t,4))
     mix[pos:pos+len(a)]+=a*rng.uniform(.84,1.04)*(1 if i%3 else 1.08)
     t+=period*rng.uniform(.945,1.055)
    mix=mix[:pos+len(a)]
    end=np.flatnonzero(abs(mix)>abs(mix).max()*.004)[-1]+frame(.037)
    mix=edge(mix[:end],.004,.032)
    mix=norm(mix)*.138
    peak=abs(resample_poly(mix,4,1)).max()
    mix*=min(1,.77/peak)
    slot=kind+'·'+speed;file=out/slot/f'TJ_Eagle_{slot}_{v+1:02d}.flac'
    file.parent.mkdir(exist_ok=True,parents=True)
    sf.write(file,mix,R,subtype='PCM_24')
    val,s=sf.read(file)
    sha=hashlib.sha256(file.read_bytes()).hexdigest()
    assert sha not in seen and s==R and np.isfinite(val).all() and .08<abs(val).max()<.81 and abs(val[-1])<.00001
    seen.add(sha)
    records.append(dict(slot=slot,file=file.name,sha=sha,seconds=len(val)/R,starts=starts,takes=events,peak=float(abs(val).max())))
 (out/'records.json').write_text(json.dumps(records,ensure_ascii=False),'utf8')
 print(len(records),'files',len(set(t[0] for r in records for t in r['takes'])),'sources')
if __name__=='__main__':
 base=Path(__file__).parent
 base=Path(sys.argv[1]) if len(sys.argv)>1 else base
 meta=json.loads((base/'sources.json').read_text('utf8'))
 make(base/'audition')


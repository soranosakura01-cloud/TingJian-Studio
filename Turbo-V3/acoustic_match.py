"""Cross-category Foley workbench. Query by ear-shaped attributes. Only SFX, never library music."""
import argparse,json,math
from pathlib import Path
import numpy as np,soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
import timbre
R=24000
def search(root,reference,limit=10):
 db=timbre.catalog(root)
 if not db:raise ValueError('请先建立 sfx-timbre.json')
 ref=timbre.profile(reference)
 if ref is None:raise ValueError('参考音过短或无声')
 def vec(f):
  duration,attack,lo,hi,sustain,hz=f
  return np.array([math.log1p(duration*4),math.log1p(attack*12),lo*2,hi*2,sustain*2,math.log1p(hz/500)])
 v=vec(ref);results=[]
 for path,f in db.items():
  parts=Path(path).parts
  if len(parts)<4 or parts[0]!='SFX' or parts[1]=='NSFW':continue
  if (root/path).resolve()==reference.resolve() or not (root/path).is_file():continue
  results.append((round(float(np.linalg.norm(vec(f)-v)),4),path))
 return sorted(results)[:limit]
def build(root,rows,target):
 if target.exists() or target.suffix.lower() not in ('.flac','.wav'):raise ValueError('请使用新的 wav 或 flac 文件名')
 if not 1<=len(rows)<=6:raise ValueError('每次组合 1 到 6 层')
 mix=np.zeros(R*20);end=0
 for r in rows:
  path=(root/r['素材']).resolve()
  if not path.is_relative_to((root/'SFX').resolve()):raise ValueError('只允许声音库的音效')
  with sf.SoundFile(path) as f:
   begin,span,at=float(r.get('起点',0)),float(r['时长']),float(r.get('延迟',0))
   if not(0<=begin and 0<=at and .04<=span<=12 and span+at<=19.99):raise ValueError('时间越界')
   f.seek(int(begin*f.samplerate));x=f.read(int(span*f.samplerate),always_2d=True).mean(1)
   if len(x)<.035*f.samplerate:raise ValueError('源素材太短')
   x=resample_poly(x,R,f.samplerate)
  if r.get('倒放'):x=x[::-1]
  y=sosfilt(butter(3,r.get('频带',[40,10300]),fs=R,btype='bandpass',output='sos'),x)
  peak=abs(y).max()
  if peak<1.e-6:raise ValueError('所选频带无声')
  y=y/peak*10**(float(r.get('增益',-6))/20)
  k=min(len(y)//2,int(R*r.get('淡入',.003)));m=min(len(y)//2,int(R*r.get('淡出',.075)))
  if k>0:y[:k]*=np.linspace(0,1,k)
  if m>0:y[-m:]*=np.linspace(1,0,m)
  a=int(at*R);mix[a:a+len(y)]+=y;end=max(end,a+len(y))
 if not np.isfinite(mix).all() or abs(mix).max()<1e-5:raise ValueError('检查增益与相位')
 sf.write(target,mix[:end]*.81/abs(mix).max(),R,subtype='PCM_24')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--near',type=Path);p.add_argument('--recipe',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
 if a.near:print(json.dumps(search(a.root,a.near),ensure_ascii=False,indent=2))
 elif a.recipe and a.out:build(a.root,json.loads(a.recipe.read_text('utf-8-sig')),a.out)
 else:p.error('请提供 --near 或 --recipe 加 --out')


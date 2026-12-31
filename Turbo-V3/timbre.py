"""Offline analysis. Only rank eligible files; no audio decoding in cue scheduling."""
import json, numpy as np, functools
from pathlib import Path
def profile(p):
 import soundfile as sf
 with sf.SoundFile(p) as f:
  r=f.samplerate;x=f.read(min(12*r,len(f)),always_2d=True,dtype='float32').mean(1)
 if len(x)<64 or not np.isfinite(x).all() or abs(x).max()<1e-5:return None
 n=max(1,r//100);y=x[:len(x)//n*n]
 if not len(y):return None
 env=(np.mean(y.reshape(-1,n)**2,axis=1)+1e-15)**.5
 active=np.flatnonzero(env>max(env)*.07);a,b=active[0],active[-1]
 scale=2**int(np.log2(r*.046))
 z=np.pad(x,(0,scale-len(x)%scale)).reshape(-1,scale)
 power=(abs(np.fft.rfft(z*np.hanning(scale),axis=1))**2).sum(0)
 power/=max(power.sum(),1e-10);hz=np.fft.rfftfreq(scale,1/r)
 return [round(float(t),4) for t in ((b-a+1)/100,(env.argmax()-a)/100,power[hz<165].sum(),power[hz>2800].sum(),np.mean(env[a:b+1])/env.max(),hz@power)]
@functools.lru_cache(4)
def catalog(root):
 try:return json.loads((root.parent/'sfx-timbre.json').read_text('utf8'))
 except (OSError,ValueError):return {}
def rank(pool,root,opt):
 if len(pool)<2 or opt.get('取样') or opt.get('印记') or opt.get('_desk') or opt.get('_manual_edit'):return pool
 db=catalog(Path(root));style=opt.get('质感','')
 if not db:return pool
 pairs=[(p,db.get(p.relative_to(root).as_posix())) for p in pool]
 if not all(f for _,f in pairs):return pool
 def metric(f):
  duration,attack,low,high,sustain,center=f
  score=0
  if opt.get('连击',1)>1:score+=min(1,max(0,duration-opt.get('间隔',.4)))*.55
  if '时长' in opt:score+=min(1.8,max(0,opt['时长']*.63-duration))*.6
  if opt.get('景别')=='后景':score+=high*.7
  elif opt.get('景别')=='前景':score+=min(.5,attack)*.5
  score+=dict(短促=min(1,duration)*.56+min(.6,attack),清脆=min(.6,attack)-high*.75+low*.3,沉重=-low+.25*high,轻柔=high*.55+abs(sustain-.5)*.5,绵长=-min(duration,4)*.19-sustain*.28,掠过=abs(.24-min(attack,.85))+max(0,duration-1.2)*.2).get(style,0)
  return score
 ranked=sorted([(metric(f),p) for p,f in pairs]);return [p for score,p in ranked if score<=ranked[0][0]+.16]
if __name__=='__main__':
 import cue_sheet as c,concurrent.futures,sys
 root=Path(sys.argv[1]) if len(sys.argv)>1 else c.LIB
 if not (root/'SFX').is_dir():raise SystemExit('指定声音素材库目录')
 paths=[p for b,k in c.SLOTS if b=='SFX' for p in c.files(b,k,root)]
 def analyze(p):
  try:return profile(p)
  except Exception:return None
 with concurrent.futures.ThreadPoolExecutor(4) as pool:
  db={p.relative_to(root).as_posix():x for p,x in zip(paths,pool.map(analyze,paths)) if x}
 (root.parent/'sfx-timbre.json').write_text(json.dumps(db,ensure_ascii=False),'utf8')
 print('indexed',len(db),len(paths),[p.name for p in paths if p.relative_to(root).as_posix() not in db][:5])


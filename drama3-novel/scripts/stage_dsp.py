"""Shared motion, listener perspective and measured returns for the reader and stem printer."""
from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.signal import butter,sosfilt
R=24000
@lru_cache(16)
def measured(name):
 import soundfile as sf
 try:
    data,sr=sf.read(Path(__file__).parent/'实测空间'/(name+'.wav'),dtype='float32',always_2d=True)
    if sr==R and data.shape[1]==2 and 100<len(data)<=4*R and np.isfinite(data).all():return data
 except (OSError,RuntimeError):pass
 return None
@lru_cache(16)
def coeff(hz):return butter(1,hz,fs=R,output='sos').astype('f')
def low(y,hz):
 if len(y)<2:return y
 k=coeff(hz);z=sosfilt(k,y,axis=0,zi=np.stack(((1-k[0,0])*y[0],np.zeros(2,'f')))[None,...])[0]
 return z
def motion(y,mode,z,pan=True,level=True):
 t=np.clip(z,0,1);t=t*t*(3-2*t)
 if mode=='走近':d=1-t;side=-.36*d
 elif mode=='远离':d=t;side=.43*d
 elif mode=='经过':d=(2*t-1)**2;side=.74*np.tanh(4*t-2)
 elif mode=='环绕':d=.47-.36*np.cos(2*np.pi*t);side=.76*np.sin(2*np.pi*t)
 elif mode=='升起':d=.1+.87*t;side=-.24+.55*t
 elif mode=='坠落':d=.96*(1-t);side=.32-.57*t
 else:return y
 z=low(y,2750 if mode not in ('升起','坠落') else 2050)
 out=y+(z-y)*(.69*d[:,None])
 if pan:out*=np.sqrt(np.column_stack((1-side,1+side)))
 if level:out*=np.exp(-.64*d)[:,None]
 return out
def voice(y,o):
 if o.get('走位') not in (None,'固定') and o.get('距离')!='心声':
    a=round(R*o.get('留白',0));b=max(a,len(y)-round(R*o.get('尾音',0)))
    q=np.clip((np.arange(len(y),dtype='f')-a)/max(1,b-a),0,1)
    return motion(y,o['走位'],q,'声像' not in o),.82+.43*np.abs(q-.5)
 return y,1.
def shot(y,t,q):
 o=t['opt'];mode=o.get('轨道') or o.get('移动')
 if not mode:return y
 hits=o.get('连击',1)
 return motion(y,mode,(q+t.get('_step',0))/max(1,hits),'声像' not in o,'移动' not in o)
def bed(y,o,x,n,b):
 mode=o.get('听点')
 if mode not in ('震后','水下','回忆','凝神','传音','抽离') or not len(y):return y
 hz,g,width,dur={'震后':(860,.36,.2,2.55),'水下':(570,.59,.31,8),'回忆':(3100,.73,.55,5.5),'凝神':(3350,.47,.45,2.8),'传音':(1580,.47,.28,14),'抽离':(1300,.21,.21,3.7)}[mode]
 if b=='BGM' and mode=='回忆':g=.94;hz=5300;width=.88
 lead=R*o.get('留白',0)
 at=lead+o.get('_listen_pos',0)*max(0,n-lead-R*o.get('尾音',0))
 sec=(x-at)/R
 env=np.clip(np.minimum(np.minimum((sec+.38)/.51,(dur-sec)/.8),np.minimum(x/4200,(n-x-1)/8300)),0,1)[:,None]
 if not np.any(env):return y
 z=low(y,hz)
 mid=z.mean(1,keepdims=True)
 return y+(g*(mid+(z-mid)*width)-y)*(env*env*(3-2*env))


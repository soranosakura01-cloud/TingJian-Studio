"""Deterministic 24 kHz voice inserts. No synthesis or music processing."""
import numpy as np
from scipy.signal import butter,sosfilt,resample_poly,oaconvolve
from scipy.ndimage import uniform_filter1d
from functools import lru_cache
R=24000
NAMES=('深渊魔王','远古魔神','神明圣音','鬼魂幽灵','妖魅魔女','心魔','灵魂传音','系统提示音','机械生命','巨兽人声','梦境回忆','万人齐声')
def filt(x,f,kind='lowpass'):
    return sosfilt(butter(2,f,kind,fs=R,output='sos'),x).astype('f')
def delay(x,ms):
    k=round(ms*24);y=np.zeros_like(x)
    if not k:return x
    if 0<k<len(x):y[k:]=x[:-k]
    if -len(x)<k<0:y[:k]=x[-k:]
    return y
def pitch(x,semi):
    # Polyphase pitch shift followed by waveform-similarity overlap-add.
    ratio=2**(semi/12)
    scale=round(240/ratio)
    y=resample_poly(x,scale,240).astype('f')
    return fit(y,len(x))
def fit(y,length):
    step=576;ov=336;search=224
    scale=len(y)*240/max(1,length)
    y=np.pad(y,(search,step*3+ov+search))
    out=np.zeros(length+step+ov,'f');out[:step+ov]=y[search:search+step+ov]
    ramp=.5-.5*np.cos(np.linspace(0,np.pi,ov,dtype='f'))
    for p in range(step,length,step):
        a=round(p*scale/240)
        ref=out[p:p+ov];cand=y[a:a+2*search+ov]
        if np.dot(ref,ref)>1e-7:
            sums=np.r_[0.,np.cumsum(cand*cand,dtype='d')]
            score=np.correlate(cand,ref)/np.sqrt(np.maximum(1e-8,sums[ov:]-sums[:-ov]))
            j=a+int(score.argmax())
        else:j=a+search
        out[p:p+ov]+=ramp*(y[j:j+ov]-ref)
        out[p+ov:p+step+ov]=y[j+ov:j+step+ov]
    return out[:length]
@lru_cache(maxsize=32)
def ir(sec,ch):
    t=np.arange(int(R*sec))/R
    h=np.random.default_rng(410+ch).normal(size=len(t))*np.exp(-5.2*t/sec)
    h=filt(h,4600)
    return h/max(np.linalg.norm(h),1e-6)
def process(x,name,amount,ensemble=None):
    x=np.asarray(x,dtype='f')
    stereo=lambda a:np.column_stack((a,a))
    if not amount or name in ('原声','关闭','无') or not len(x):return stereo(x)
    if name not in NAMES:raise ValueError('未知人声特效 '+name)
    n=len(x);t=np.arange(n,dtype='f')/R
    def pair(a,b):return np.column_stack((a,b))
    def spread(a,l=22,r=39):return pair(delay(a,l),delay(a,r))
    def verb(a,sec=1.,pre=28,rev=False):
        if rev:a=a[::-1]
        y=pair(*(delay(oaconvolve(a,ir(sec,k))[:n],pre) for k in range(2)))
        return y[::-1] if rev else y
    def wob(a,rate,depth):
        return np.interp(np.arange(n)+depth*24*np.sin(2*np.pi*rate*t),np.arange(n),a).astype('f')
    def grit(a):return np.tanh(a*10)*.15
    def band(a,l,h):return filt(a,[l,h],'bandpass')
    dry=stereo(x)
    if name=='深渊魔王':
        low=pitch(x,-5);sub=filt(pitch(x,-12),620)
        y=stereo(.42*x+.82*grit(low)+.45*sub)+.36*spread(low,18,34)+.25*verb(low,1.2)
    elif name=='远古魔神':
        deep=pitch(x,-8);high=pitch(x,4)
        y=.46*dry+.76*stereo(deep)+.34*spread(high,43,67)+.55*verb(deep,2.1,54)+.27*spread(deep,183,247)
    elif name=='神明圣音':
        a=pitch(x,7)
        y=.82*dry+.32*spread(a,26,43)+.16*spread(pitch(x,12),73,57)+.48*verb(x+.52*a,1.75,38)
    elif name=='鬼魂幽灵':
        air=band(wob(x,4.1,2.3),420,4900)
        y=stereo(.26*x+.86*air)+.85*verb(air,1.24,30,True)+.48*spread(pitch(air,4),77,118)+.36*verb(air,1.6)
    elif name=='妖魅魔女':
        a=wob(pitch(x,2.4),4.3,.85)
        y=.4*dry+.72*stereo(a)+.36*spread(pitch(x,-3),34,58)+.28*verb(a,.79)+.2*spread(a,148,202)
    elif name=='心魔':
        a=grit(pitch(x,-5.5));v=.5+.46*np.sin(t*4.3)
        y=.64*dry+pair(delay(a,62)*v,delay(a,119)*(1-v))+.32*spread(band(x,900,6100),177,220)
    elif name=='灵魂传音':
        a=band(x,340,5100)
        y=.66*stereo(a)+.24*dry+.47*spread(a,161,226)+.24*spread(a,340,419)+.41*verb(a,1.05,18)
    elif name=='系统提示音':
        a=band(x,360,4150);a=np.round(a*155)/155
        y=stereo(a*(.86+.42*np.sin(2*np.pi*69*t))+.19*x)+.21*spread(a,48,72)
    elif name=='机械生命':
        # Speech envelopes drive a harmonic carrier through parallel band-pass filters.
        carrier=2*((119*t)%1)-1+.35*np.sin(2*np.pi*331*t)
        robot=np.zeros_like(x)
        f=np.geomspace(95,8400,20)
        for l,h in zip(f,f[1:]):
            env=uniform_filter1d(abs(band(x,l,h)),360)
            robot+=band(carrier,l,h)*env
        robot*=min(36.,x.std()/max(1e-6,robot.std()))
        y=stereo(.27*x+.85*robot+.34*x*np.sin(2*np.pi*97*t))+.21*spread(robot,14,28)
    elif name=='巨兽人声':
        a=wob(pitch(x,-9),2.9,1.7)
        y=stereo(.23*x+.84*grit(a*(1+.42*np.sin(2*np.pi*31*t)))+.65*filt(a,390))+.21*verb(a,.64)
    elif name=='梦境回忆':
        a=wob(filt(x,2350),.86,1.9)
        y=.74*stereo(a)+.49*verb(a,1.48,52)+.24*verb(a,.76,32,True)+.14*dry
    elif ensemble is not None:
        y=ensemble.copy()
        y*=level0/max(.0001,float(y.std())) if (level0:=float(x.std())) else 0.
        y+=.05*dry
    else:
        y=.24*dry
        for j,h in enumerate((-6,-4.8,-3,-1.1,.9,2.7,4,5.4)):
            a=delay(pitch(x,h),(j*37)%116+12)
            a=filt(a,9100-j*810)*(1-.062*j)
            y+=.31*pair(a,delay(a,7))[:,::1 if j%2 else -1]

    def rms(z):return float(np.sqrt(np.mean(z*z)+1e-14))
    level=rms(x);wet=float(np.clip(amount,0,100))/100
    y*=min(3.,level/rms(y))
    z=dry*(1-wet)+y*wet
    z*=min(1.42,level/rms(z))
    k=min(n//2,480)
    if k:
        # Fade only the residual, keeping word onsets and the input duration intact.
        w=np.linspace(0,1,k,dtype='f')[:,None]
        z[-k:]=dry[-k:]*w+z[-k:]*(1-w)
    z*=min(1.,.84/max(1e-6,float(abs(z).max())))
    return z.astype('f')
def insert(seq,x,extra=None):
    tag=next(((name,opt.get('强度',65)) for b,name,f,opt in seq if b=='VOICE'),None)
    if not tag or not tag[1]:return None
    if tag[0]=='万人齐声' and extra:
        import chorus
        return process(x,*tag,chorus.decode(extra,len(x)))
    return process(x,*tag)


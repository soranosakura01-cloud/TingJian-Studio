import numpy as np
from scipy.signal import butter,sosfilt
from scipy.ndimage import uniform_filter1d
def age(x,sr,strength=1.0):
    rng=np.random.default_rng(118)
    t=np.arange(len(x))/sr
    def noise(hz):
        knots=np.arange(0,t[-1]+2/hz,1/hz)
        return np.interp(t,knots,rng.normal(size=len(knots)))
    depth=np.clip(.75+.4*noise(3),.3,1.35)*strength
    phase=2*np.pi*(5.2*t+.18*noise(2))
    trem=np.sin(phase)
    rate=1+depth*(.031*trem+.013*noise(15)+.031*noise(135))
    pos=np.cumsum(rate)
    pos-=pos[0]
    y=np.interp(pos,np.arange(len(x)),x)
    y*=np.clip(1+depth*(.12*np.sin(phase+.4)+.085*noise(64)),.55,1.5)
    air=0
    for lo,hi in ((230,600),(600,1150),(1150,2100),(2100,3800),(3800,6500)):
        sos=butter(2,(lo,hi),fs=sr,btype='bandpass',output='sos')
        w=sosfilt(sos,y)
        z=sosfilt(sos,rng.normal(size=len(y)))
        air+=np.sqrt(np.maximum(uniform_filter1d(w*w,sr//65),0))*z/(z.std()+1.e-8)
    y+=air*depth*.22
    return np.asarray(y*min(1,.97/max(abs(y).max(),.01)),dtype='float32')
TEXT='哎，孩子啊，爷爷年纪大了，眼睛也花了。你慢点儿，扶我一把。'
GRANDMA='孩子啊，奶奶年纪大了，眼睛也花了。来，坐到奶奶身边。'
STRENGTH={36:1.0,37:.82,38:.82,39:1.0}
def finish(num,x,sr):
    if num in STRENGTH:return age(x,sr,STRENGTH[num]),sr
    return x,sr


STRENGTH.update({76:.53,77:.74,78:.52,79:.68})

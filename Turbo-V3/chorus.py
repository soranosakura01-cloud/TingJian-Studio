"""Build a synchronized mixed ensemble from separate Drama 3 performances."""
import base64,io,re,hashlib
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from voice_fx import delay,pitch,fit,filt
VOICES=(23,30,13,46,15,3,22,6,16,40)
def key(line):
    return hashlib.sha256(line.split('|>',1)[-1].strip().encode('utf8')).hexdigest()
def active(seq):
    return any(b=='VOICE' and n=='万人齐声' and o.get('强度',65)>0 for b,n,f,o in seq)
def extent(x):
    peaks=np.flatnonzero(np.abs(x)>.045*max(.001,float(np.max(abs(x)))))
    if len(peaks)<2:return 0,len(x)
    return max(0,int(peaks[0])-240),min(len(x),int(peaks[-1])+480)
def match(x,ref):
    # Lock the longest common phrase break as well as the opening and release.
    def split(a):
        e=np.mean(np.abs(a[:len(a)//240*240].reshape(-1,240)),axis=1)
        quiet=e<np.percentile(e,80)*.09
        edges=np.flatnonzero(np.diff(np.r_[False,quiet,False])).reshape(-1,2)
        choices=[(y-x,120*(x+y)) for x,y in edges if x>.12*len(e) and y<.90*len(e) and y-x>=6]
        return max(choices)[1] if choices else 0
    a,b=extent(x);l,r=extent(ref)
    x=x[a:b];target=ref[l:r]
    u=split(x);v=split(target)
    if u and v and abs(u/len(x)-v/len(target))<.17:
        y=np.concatenate([fit(x[:u],v),fit(x[u:],len(target)-v)])
    else:y=fit(x,len(target))
    f=min(192,len(y)//2)
    if f:y[:f]*=np.linspace(0,1,f);y[-f:]*=np.linspace(1,0,f)
    return np.pad(y,(l,len(ref)-r))
def build(ref,render):
    z=np.zeros((len(ref),2),'f')
    for j,num in enumerate(VOICES):
        x,s=render(num)
        if s!=24000:x=resample_poly(x,24000,s)
        if not np.isfinite(x).all() or len(x)<1000 or np.max(abs(x))<.001:raise ValueError('齐声分轨无效')
        x=match(np.asarray(x,'f'),ref)
        x*=min(5.,.075/max(.001,x.std()))
        # Near anchors, middle ranks and distant answers, without baked-in room tails.
        ms,p,hz,g=[(6,-.26,9800,1),(19,.34,9300,.95),(37,.68,7400,.84),
                   (47,-.72,7100,.81),(65,-.43,5680,.75),(74,.51,5250,.71),
                   (91,.85,4330,.62),(112,-.85,3910,.57),(118,-.12,3200,.49),
                   (67,.19,2400,.31)][j]
        for row in range(3):
            offset=ms+row*(23+(j*13)%25)
            a=x if not row else pitch(x,(-.87 if row==1 else 1.04)*(1+.07*j))
            a=filt(a,hz/(1+.46*row))
            # Preserve the final syllable even when the dry take ends abruptly.
            end=extent(a)[1];gap=max(0,len(a)-end);k=round(offset*24)
            if k>gap and k<len(a)*.19:a=np.pad(fit(a[:end],len(a)-k),(0,k))
            elif k>gap:k=min(gap,int(len(a)*.12))
            pos=(p,-.79*p,.87*(-1)**j)[row]
            z+=delay(a,k/24)[:,None]*np.sqrt([1-pos,1+pos])*g*(1,.49,.33)[row]
    z*=min(.105/max(.001,z.std()),.89/max(.001,abs(z).max()))
    buf=io.BytesIO();sf.write(buf,z,24000,format='FLAC',subtype='PCM_16')
    return base64.b64encode(buf.getvalue()).decode('ascii')
def decode(encoded,n):
    if not encoded:return None
    with sf.SoundFile(io.BytesIO(base64.b64decode(encoded))) as f:
        if f.channels!=2 or f.samplerate!=24000:return None
        z=f.read(dtype='float32')
    if len(z)==n:return z
    return np.column_stack([fit(a,n) for a in z.T])
def prepare(mix,i,line,clean,model,pool,style):
    if not active(mix.events.get(str(i),[])):return None
    k=key(line)
    if k not in mix.choir:
        body=re.sub(r'^\s*(?:\[[a-z]+\]\s*)*','',line.split('|>',1)[-1])
        body=re.sub('。$','！',body)
        def render(num):
            return pool.submit(model.batch,['<|speaker:0|>'+body],(num,)*16,style,123).result()[0]
        mix.choir[k]=build(clean,render)
    return k,mix.choir[k]


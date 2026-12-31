import math,random,os,time
from collections import OrderedDict
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from scipy.ndimage import maximum_filter1d,uniform_filter1d
from cue_sheet import LIB,folder,EXT
from pathlib import Path
R=24000;STEP=240;BLOCK=12*R
def gain(db):return 10.0**(db/20)
def env(x):
    z=np.pad(x,(0,(-len(x))%STEP)).reshape(-1,STEP)
    return np.sqrt(np.mean(z*z,axis=1)+1e-12)
def interp(arr,n):
    return np.interp(np.arange(n,dtype='f')/STEP,np.arange(len(arr)),arr).astype('f')
def voice(x,hit=False,narr=False):
    # Attenuation only. The short-window guard also covers stray TTS bursts.
    e=env(x);level=float(np.percentile(e[e>.004],75)) if np.any(e>.004) else 0
    cap=.048 if hit else .105 if narr else .14
    x=x*min(1.,cap/max(level,1e-6))
    threshold=.068 if hit else .14 if narr else .19
    reduction=np.minimum(1,threshold/maximum_filter1d(env(x),size=13))
    if reduction.min()<1:x*=interp(uniform_filter1d(reduction,size=6),len(x))
    return x*min(1.,.82/max(float(abs(x).max()),.001))
class Audio:
    def __init__(self,path):
        self.path=path
        info=sf.info(str(path));s=self.sr=info.samplerate
        if not 6000<=s<=192000 or not 1<=info.channels<=8 or info.frames<.04*s:raise ValueError('格式或长度无效')
        # Some compressed streams report a padded length. Crossfade only real frames.
        frames=info.frames
        if info.format=='MP3' or info.subtype not in ('PCM_16','PCM_24','PCM_32','PCM_U8','FLOAT','DOUBLE'):
            with sf.SoundFile(self.path) as tail:
                offset=max(0,frames-2*s)
                if offset:tail.seek(offset)
                frames=min(frames,offset+len(tail.read(2*s,dtype='float32')))
        self.n=int(frames*R/s);self.cross=min(self.n//5,int(.65*R))
        if self.n<R*.04:raise ValueError('实际音频过短')
        self.cache=OrderedDict()
        x=self.block(0)
        rms=env(x.mean(1) if x.ndim==2 else x)
        active=rms[rms>.0005]
        # Estimate scene level once per file, avoid pumping on quiet passages.
        self.norm=min(8.,.10/max(.001,float(np.percentile(active,80)) if len(active) else .10))
    def block(self,i):
        if i in self.cache:return self.cache[i]
        sr=self.sr
        with sf.SoundFile(self.path) as f:
            start=max(0,(12*i-1)*sr)
            if start:f.seek(start)
            a=f.read(14*sr,dtype='float32',always_2d=True).mean(1)
        if not len(a) or not np.isfinite(a).all():raise ValueError('空音频或无效采样')
        if sr!=R:
            g=math.gcd(sr,R);a=resample_poly(a,R//g,sr//g)
        off=R if i else 0
        a=a[off:off+BLOCK].copy()
        if not len(a):raise ValueError('音频已截断')
        if len(self.cache)>=4:self.cache.popitem(last=False)
        self.cache[i]=a
        return a
    def read(self,pos,n):
        out=[]
        while n>0:
            block,j=divmod(pos,BLOCK)
            a=self.block(block)[j:j+n]
            if not len(a):raise ValueError('音频长度不匹配')
            out.append(a);pos+=len(a);n-=len(a)
        return np.concatenate(out)
    def take(self,pos,n,loop):
        z=np.zeros(n,'f');i=0
        while i<n:
            if pos>=self.n:
                if not loop:break
                pos=self.cross
            k=min(n-i,self.n-pos)
            y=self.read(pos,k)
            if loop and pos+k>self.n-self.cross:
                j=max(0,self.n-self.cross-pos);q=pos+j-self.n+self.cross
                t=np.arange(q,q+k-j)*math.pi/(2*self.cross)
                y[j:]=np.cos(t)*y[j:]+np.sin(t)*self.read(q,k-j)
            z[i:i+k]=y;pos+=k;i+=k
        return z*self.norm,pos

# Bed-only offset after normalisation. Stable over loops, fades and resume.
WATER_TRIM={'瀑布':-7,'溪水':-6,'河流':-5,'海浪':-5,'湖畔':-3,
            '暴雨':-6,'雷雨':-4,'小雨':-4,'屋檐滴雨':-4,'风雪':-3,'大风':-3}
def ambience_db(t,src):
    if t['bus']!='AMB':return 0.
    if not hasattr(src,'bright_db'):
        # Reuse the decoded first block. Only sustained bright noise gets extra attenuation.
        x=src.block(0)
        if x.ndim==2:x=x.mean(1)
        frames=len(x)//1200
        extra=0.
        if frames:
            z=x[:1200*frames].reshape(frames,1200)
            power=np.abs(np.fft.rfft(z*np.hanning(1200),axis=1))**2
            total=power[:,1:].sum(1)
            active=total>max(1e-6,float(np.percentile(total,90))*.03)
            if active.any():
                ratio=np.median(power[active,135:].sum(1)/total[active])
                extra=float(np.clip((ratio-.14)*12,0,3))
        src.bright_db=extra
    return max(-9.,WATER_TRIM.get(t['slot'],0)-src.bright_db)

class Mixer:
    def __init__(self,plan,state=None,root=LIB):
        from slot_repair import Repair
        self.repair=Repair(root)
        from cue_sheet import without_overdub,muted_breath
        self.root=root;self.cfg=plan['config'];self.events=self.repair.events(without_overdub(plan['events']))
        self.cache=OrderedDict();self.bad=set();self.log=[]
        state=state or {}
        self.tracks=[dict(t) for t in state.get('tracks',[]) if not (t.get('bus')=='SFX' and muted_breath(t.get('slot','')))]
        self.tracks=[t for t in self.tracks if self.repair.track(t)]
        self.duck=state.get('duck',0.);self.hold=state.get('hold',0)
        self.cost=0.
    def snapshot(self):
        return dict(tracks=[dict(t) for t in self.tracks],duck=self.duck,hold=self.hold)
    def source(self,t):
        name=t['file']
        if Path(name).name!=name or Path(name).suffix.lower() not in EXT or ':' in name:raise ValueError('无效的素材名')
        p=folder(t['bus'],t['slot'],self.root)/name
        if p not in self.cache:
            if p.is_symlink() or not p.resolve().is_relative_to(self.root.resolve()):raise ValueError('素材路径越界')
            if len(self.cache)>=24:self.cache.popitem(last=False)
            try:self.cache[p]=getattr(self,'_load_source',getattr(self,'source_type',Audio))(p)
            except (RuntimeError,OSError,ValueError):
                if p.exists():raise
                key=t['bus'],t['slot'],name
                if self.repair.names.get(key)==name:
                    self.repair.names.pop(key)
                    self.repair.pools.pop(key[:2],None)
                if not self.repair.track(t) or t['file']==name:return None
                return self.source(t)
        self.cache.move_to_end(p)
        return self.cache[p]
    def control(self,x):
        # 140 ms lookahead; leave phrase gaps alone and recover slowly.
        power=maximum_filter1d(env(x),size=21,origin=-4,mode='constant')
        vals=[self.duck]
        for v in power:
            if v>.009:self.hold=62
            else:self.hold=max(0,self.hold-1)
            self.duck+=((1 if self.hold else 0)-self.duck)*(.061 if self.hold else .0083)
            vals.append(self.duck)
        return interp(vals,len(x))
    def mix(self,i,dry,last=False):
        start=time.perf_counter();n=len(dry)
        seq=self.events.get(str(i),[])
        if any(b=='VOICE' for b,_,_,_ in seq):
            from voice_fx import insert
            z=insert(seq,dry)
            if z is not None:dry=z.mean(1)
        for bus,name,file,offset in seq:
            if bus=='VOICE':continue
            if bus in ('BGM','AMB') and not file and name!='停':continue
            if bus!='SFX':
                for t in self.tracks:
                    if t['bus']==bus:t['out']=True
            if file and len(self.tracks)<14:
                self.tracks.append(dict(bus=bus,slot=name,file=file,pos=0,phase=0.,out=False,delay=int(offset*R)))
        if not self.tracks:return dry
        remain=[];bed=np.zeros(n,'f');fx=np.zeros(n,'f')
        duck=self.control(dry)
        for t in self.tracks:
            bus=t['bus'];shot=bus=='SFX';key=(bus,t['slot'],t['file'])
            if key in self.bad:continue
            try:
                startat=min(t['delay'],n);t['delay']-=startat
                if startat==n:remain.append(t);continue
                src=self.source(t)
                if src is None:continue
                p=t['pos'];count=n-startat
                if shot:count=min(count,src.n-p,12*R-p)
                fade=max(.15,float(self.cfg['fade'])) if bus=='BGM' else 1.1
                if t['out']:count=min(count,math.ceil(t['phase']*R*fade))
                if count<=0:continue
                x,t['pos']=src.take(p,count,not shot)
                u=np.arange(count,dtype='f')
                if shot:
                    total=min(src.n,12*R)
                    amp=np.minimum(1,(p+u)/(.006*R))*np.minimum(1,(total-p-u)/(.045*R))
                else:
                    sign=-1 if t['out'] else 1
                    amp=np.sin(np.clip(t['phase']+u*(sign/(R*fade)),0,1)*(np.pi/2))
                    t['phase']=min(1.,max(0.,t['phase']+sign*count/(R*fade)))
                if last:amp*=np.minimum(1.,(n-startat-u)/min(n,.95*R))
                x=np.clip(x,-.49,.49)
                sl=slice(startat,startat+count)
                db=self.cfg[bus]
                if db>-60:
                    if shot:fx[sl]+=x*amp*gain(db)
                    else:bed[sl]+=x*amp*gain(db+ambience_db(t,src))
                if shot and t['pos']<total or not shot and (not t['out'] or t['phase']>1e-6):remain.append(t)
            except Exception as exc:
                self.bad.add(key);self.log.append(f"{t['slot']} / {t['file']}：{exc}")
        self.tracks=remain
        bg=bed*10**(-duck*self.cfg['duck']/20)
        effects=fx*(1-.38*duck)
        # Sum caps bound stacked transients, final limiter leaves headroom for MP3.
        layer=.115*np.tanh((bg+effects)/.115)
        out=dry+layer
        peak=np.maximum(np.abs(out),.001)
        if peak.max()>.84:
            peaks=np.max(np.pad(peak,(0,(-n)%STEP)).reshape(-1,STEP),axis=1)
            out*=interp(uniform_filter1d(np.minimum(1,.84/maximum_filter1d(peaks,11)),size=5),n)
        self.cost+=time.perf_counter()-start
        return np.clip(out,-.87,.87).astype('f')



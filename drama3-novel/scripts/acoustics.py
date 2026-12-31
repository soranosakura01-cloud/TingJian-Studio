"""Stream stereo early reflections and filtered diffuse tails. Preserve overlap across checkpoints."""
import base64,zlib
from functools import lru_cache
import numpy as np
from scipy.signal import butter,sosfilt,oaconvolve
from spaces import ROOMS,AMBIENCE
from studio_mix import R

@lru_cache(maxsize=12)
def response(room):
    rt,pre,level,hz,refs=ROOMS[room]
    size=int(R*(rt+pre/1000))
    rng=np.random.default_rng(453+sum(map(ord,room)))
    first=np.zeros((size,2),'f')
    for j,ms in enumerate(refs):
        for ch in (0,1):
            k=int((ms+ch*rng.uniform(-1.3,1.3))*.001*R)
            first[k,ch]=(.99 if (j+ch)%2 else .65)*(.76**j)*(-1 if j%3==2 else 1)
    t=np.maximum(0,np.arange(size)/R-pre*.001)
    envelope=(1-np.exp(-t/.022))*np.exp(-6.908*t/rt)
    late=rng.normal(size=(size,2))*envelope[:,None]
    # Longer paths lose high frequencies earlier.
    late=sosfilt(butter(2,hz,fs=R,output='sos'),late,axis=0)
    dark=sosfilt(butter(2,hz*.43,fs=R,output='sos'),late,axis=0)
    blend=np.minimum(t/(rt*.22),1)[:,None]
    late=late*(1-blend)+dark*blend
    def unit(x):return x/np.maximum(1e-8,np.linalg.norm(x,axis=0))
    discrete=.93 if room in ('广场','山谷','江面','旷野') else .68 if room in ('山洞','隧道','走廊') else .58
    ir=unit(first)*discrete+unit(late)*np.sqrt(1-discrete**2)
    return sosfilt(butter(2,[155,min(9800,hz*1.6)],fs=R,btype='bandpass',output='sos'),ir,axis=0).astype('f')

class Room:
    def __init__(self,state):
        self.fixed=state.get('fixed','自动')
        self.inferred=state.get('inferred','干声')
        self.tail=np.empty((0,2),'f')
        if state.get('echo'):
            raw=zlib.decompressobj().decompress(base64.b64decode(state['echo']),R*4*8)
            self.tail=np.frombuffer(raw,dtype='<f4').reshape(-1,2).copy()
    def snapshot(self):
        return dict(fixed=self.fixed,inferred=self.inferred,echo=base64.b64encode(zlib.compress(self.tail.astype('<f4',copy=False).tobytes(),1)).decode('ascii') if self.tail.size else '')
    def select(self,seq,opt):
        for b,k,*_ in seq:
            if b=='AMB':self.inferred='干声' if k=='停' else AMBIENCE.get(k,'干声')
        self.fixed=opt.get('空间',self.fixed)
        return self.inferred if self.fixed=='自动' else self.fixed
    def process(self,room,voice,fx,opt,narr,duck,mask):
        dist=opt.get('距离','正常')
        direct,send,hz={'近':(1.04,.44,0),'正常':(1,1,0),'远':(.69,1.44,5600),'隔门':(.59,.95,1800),'心声':(1,0,0)}[dist]
        if hz:voice=sosfilt(butter(2,hz,fs=R,output='sos'),voice,axis=0).astype('f')
        import stage_dsp
        voice,send_curve=stage_dsp.voice(voice,opt)
        n=len(voice)
        rt,pre,level,_,_=ROOMS[room]
        strength=opt.get('混响',100)*.01
        if level and strength:
            # A centre narration track stays close. Dialogue and local action share a physical space.
            feed=voice.mean(1)*send*send_curve*(.12 if narr else 1.)+fx.mean(1)*.52
            ir=stage_dsp.measured(room) if opt.get('响应')=='实测' else None
            if ir is None:ir=response(room)
            wet=oaconvolve(feed[:,None],ir,axes=0).astype('f')*(level*strength)
        else:wet=np.zeros((n,2),'f')
        if mask:
            # Old room dies before the intentional silence, no reflected hit leaks backwards.
            self.tail=self.tail[:min(len(self.tail),int(.08*R))]
            if len(self.tail):self.tail*=np.linspace(1,0,len(self.tail))[:,None]
        if len(self.tail)>len(wet):wet=np.pad(wet,((0,len(self.tail)-len(wet)),(0,0)))
        wet[:len(self.tail)]+=self.tail
        self.tail=wet[n:].copy()
        if len(self.tail):
            nz=np.flatnonzero(np.abs(self.tail).max(1)>1e-7)
            self.tail=self.tail[:nz[-1]+1] if len(nz) else np.empty((0,2),'f')
        return voice*direct,wet[:n]*(1-.20*duck[:,None])


"""Material-specific fracture design. Store sample names in the plan, audio only in RAM."""
import re
import numpy as np
from scipy.signal import resample_poly, butter, sosfilt, oaconvolve
from cue_sheet import files
from studio_mix import R,env
from acoustics import response,ROOMS

from fracture_rules import scale
def select(root,slot,primary):
    # Prefer a sustained material source to a short bottle hit.
    def choose(k,pattern,exclude=''):
        choices=[p.name for p in files('SFX',k,root) if p.name!=exclude]
        name=next((f for f in choices if re.search(pattern,f,re.I)),None)
        return [k,name or choices[-1]] if choices else None
    second=choose(slot,'glass crash|粉碎|倒塌|冰破碎|爆炸性玻璃|重型',primary)
    low=choose('轰鸣','低频轰鸣.*冲激')
    debris=({'结界破碎':('冰裂','冰破碎'),'建筑坍塌':('碎石飞溅','滚落'),'岩石崩裂':('碎石飞溅','滚落'),'冰裂':('玻璃破碎','爆炸性玻璃')}).get(slot)
    return [second,low,choose(*debris) if debris else None]
def design(d,t,src):
    slot=t['slot'];opt=t['opt']
    room,amount=t['space']
    n=int(R*min(4.3,opt.get('时长',4.3)))
    y=np.zeros((n,2),'f')
    def read(item):
        try:
            source=d.source(dict(bus='SFX',slot=item[0],file=item[1])) if item else src
            x=source.read(0,min(5*R,source.n)).mean(1)
        except (ValueError,OSError,RuntimeError,KeyError):x=src.read(0,min(5*R,src.n)).mean(1)
        idx=np.flatnonzero(abs(x)>.05*max(.001,abs(x).max()))
        return x[max(0,idx[0]-120):] if idx.size else x
    a,b,c=t['layers']
    attack=read(None);main=read(a);bed=read(b) if b else main;chips=read(c) if c else attack
    def layer(x,at,ratio,hz,level,p,length):
        start=round(at*R)
        if start>=n:return
        z=resample_poly(x,round(ratio*100),100)[:min(n-start,int(length*R))]
        z=sosfilt(butter(2,hz,fs=R,output='sos'),z).astype('f')
        z*=min(.35/max(.001,abs(z).max()),.08/max(.0001,np.percentile(env(z),96)))
        k=min(72,len(z));z[:k]*=np.linspace(0,1,k)
        k=min(int(.36*R),len(z)//3)
        if k:z[-k:]*=np.linspace(1,0,k)**1.6
        y[start:start+len(z)]+=z[:,None]*np.sqrt([1-p,1+p])*level
    hard=slot in ('结界破碎','冰裂','玻璃破碎')
    layer(attack,.012,1.12,6900,.44,-.13,.66)
    layer(bed,.084,1.21 if b else 2.3,255,.92,0,3.6)
    layer(main,.134,1.35 if hard else 1.18,6300,1.0,.16,3.45)
    layer(chips,.238,1.09,4600,.38,-.73,2.9)
    layer(main,.389,1.74,3100,.4,.78,3.35)
    layer(chips,.66,1.53,3900,.18,-.39,2.8)
    y*=np.interp(np.arange(n)/R,[0,.78,1.54,3.25],[1,1,.66,.38])[:,None]
    rt,_,level,_,_=ROOMS[room]
    if level and amount:
        ir=response(room)
        wet=oaconvolve(y.mean(1)[:,None],ir,axes=0)
        pre=int(.072*R)
        if n>pre:y[pre:]+=wet[:n-pre]*min(.55,level*1.85*amount*.01)
    k=min(n//3,int(.52*R));y[-k:]*=np.linspace(1,0,k)[:,None]**2
    y*=min(.45/max(.001,abs(y).max()),.082/max(.001,np.percentile(env(y.mean(1)),96)))
    return y


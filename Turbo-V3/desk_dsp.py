"""Shared by the timeline monitor, live reader and offline MP3 pass."""
import numpy as np
from mix_levels import bus_for
R=24000
def adjust(y,control):
    if not control or y is None:return y
    if control.get('mute'):return np.zeros_like(y)
    db=control.get('db',0);pan=control.get('pan',0)
    if not db and not pan:return y
    scale=10**(db/20.)
    if not pan:return y*scale
    # Fold the opposite channel towards the target instead of silencing hard-panned sources.
    p=min(1.,abs(pan)*.01)
    near,far=(1,0) if pan>0 else (0,1)
    z=np.empty_like(y)
    z[:,far]=y[:,far]*(1-p)*scale
    z[:,near]=(y[:,near]+y[:,far]*p)*(scale/np.sqrt(1+p*p))
    return z
def track(y,desk,bus,opt=None):
    return adjust(adjust(y,(opt or {}).get('_desk')),desk.get(bus))
def start(opt,lead,length,mask,default):
    if '_desk_at' not in opt:return default
    loc=opt['_desk_at']
    return max(mask,round(lead+loc*length) if loc>=0 else round(lead*(1+loc)))
def fraction(offset,lead,length):
    return (offset-lead)/max(1,lead if offset<lead else length)


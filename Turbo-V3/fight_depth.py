"""Small direct/early reflection differences; the shared Room supplies the diffuse tail."""
import numpy as np
from scipy.signal import lfilter
from spaces import ROOMS
R=24000
def render(src,p,count,a,depth,room,reflection):
    rt,pre,level,hz,refs=ROOMS.get(room,ROOMS['干声'])
    far=depth=='后景'
    delays=[round(R*.001*d) for d in refs[:2]] if level and reflection else []
    before=min(p-a,max(delays,default=0)+96)
    x=src.read(p-before,count+before).mean(1)
    if far:
        r=np.exp(-2*np.pi*min(3550,max(2050,hz*.8 if hz else 3450))/R)
        x=lfilter([1-r],[1,-r],x).astype('f')
        y=x[before:]*.57
    else:
        low=lfilter([.28],[1,-.28],x).astype('f')
        y=(x[before:]*1.13-low[before:]*.16)
    for j,delay in enumerate(delays):
        first=max(0,delay-before)
        if first>=count:continue
        gain=(.83 if far else .23)*level*min(1.5,reflection/100)*(.62**j)
        y[first:]+=x[first+before-delay:count+before-delay]*gain
    return y

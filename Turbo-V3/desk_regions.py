"""Sample-accurate, non-destructive bed regions. Coordinates are 24 kHz project frames.
Envelope points are source-relative so trimming and extending a clip retains its automation."""
import math
import numpy as np
R=24000
BEDS=('AMB','BGM')
def region(start,end,fadein=0,fadeout=0):
    return dict(start=int(start),end=int(end),offset=0,attack=int(fadein),release=int(fadeout),points=[])
def move(r,kind,value,total):
    a,b,o=r['start'],r['end'],r['offset'];u=int(value);x=dict(r)
    minimum=min(b-a,R//10)
    if kind=='move':
        at=max(0,min(u,total-(b-a)))
        x.update(start=at,end=at+b-a)
    elif kind=='left':
        at=max(0,a-o,min(u,b-minimum));x.update(start=at,offset=o+at-a)
    elif kind=='right':x.update(end=min(total,max(a+minimum,u)))
    elif kind=='in':x.update(attack=max(0,min(u-a,b-a)))
    elif kind=='out':x.update(release=max(0,min(b-u,b-a)))
    else:raise ValueError(kind)
    for k in ('attack','release'):x[k]=min(x[k],x['end']-x['start'])
    return x
def amplitude(r,local):
    length=r['end']-r['start']
    t=np.asarray(local);a=max(1,r['attack']);b=max(1,r['release'])
    env=np.sin(np.clip(t/a,0,1)*1.57079633)*np.sin(np.clip((length-1-t)/b,0,1)*1.57079633)
    if r['points']:
        xp,yp=zip(*r['points'])
        env*=10**(np.interp(t+r['offset'],xp,yp)/20)
    return env.astype('f')
def position(a,b,p):
    cross=min((b-a)//5,int(.7*R))
    return a+p if p<b-a else a+cross+(p-(b-a))%(b-a-cross)
def regions(events):
    return [(int(i),j,b,k,f,o,o['_region']) for i,q in events.items() for j,(b,k,f,o) in enumerate(q)
            if b in BEDS and f and '_region' in o]
def launch(mix,n):
    for i,j,b,k,f,o,r in mix.regions:
        start=max(mix.clock,r['start']);end=min(mix.clock+n,r['end'])
        if end<=start:continue
        mix.tracks.append(dict(bus=b,slot=k,file=f,opt=o,pos=0,phase=1.,out=False,
             delay=start-mix.clock,pan='0',db=o.get('增益',0),fade=1.,_slice=(start-r['start'],end-start)))
def render(mix,t,src):
    p,n=t['_slice'];r=t['opt']['_region']
    mix.draw(t,src,1)
    t['pos']=position(t['a'],t['b'],r['offset']+p)
    y,_=mix.draw(t,src,n)
    y*=amplitude(r,p+np.arange(n))[:,None]
    return y,False
def live(live,bed,frame,n,fades,target,v,a,end,safe=None):
    import film_direction as film
    for i,j,b,k,f,o,r in live.builder.regions:
        lo=max(0,r['start']-frame);hi=min(n,r['end']-frame)
        if hi<=lo:continue
        p=frame+lo-r['start'];key=(i,b,j)
        y=live.bed(key,{'pos':p+r['offset']},hi-lo,True)
        env=amplitude(r,p+np.arange(hi-lo))
        y=y*env[:,None]*film.curve(v.opt,b,v.focus,a[lo:hi],end)
        if safe is not None and b=='BGM':
            safe[lo:hi]+=y*.75*(fades[b][lo:hi] if b in fades else target.get(b,1.))
            y*=.25
        if v.opt.get('听点'):
            import stage_dsp
            y=stage_dsp.bed(y,v.opt,a[lo:hi],end,b)
        bed[lo:hi]+=y*(fades[b][lo:hi] if b in fades else target.get(b,1.))


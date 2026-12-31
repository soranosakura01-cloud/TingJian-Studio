"""On-demand separated preview: cached speech time drives cues, device time drives beds."""
import desk_regions
import re,math
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
import numpy as np
from live_tempo import Stretch
from spatial import duck_depth,Director,frames,pan,R,gain
from acoustics import Room
import cinema,extras,chorus,cue_sheet,mix_levels
from voice_fx import insert
CHUNK=6*R

class Voice:
    def read(self,p,n):return self.data[p:p+n]

class Builder(Director):
    """One worker owns the source decoders and effects caches."""
    def __init__(self,tape,d):
        plan=dict(d['mix'])
        plan['fractures']=dict(plan.get('fractures',{}))
        for key in ('extras','choir'):
            plan[key]=d['mix'].setdefault(key,{})
        super().__init__(plan)
        self.d=d;self.tape=tape
        self.locations=[];self.beds=[];self.by_id={}
        for i,j,b,k,f,o,r in self.regions:self.by_id[i,b,j]=(k,f,o)
        active={};room=Room({})
        for i in range(len(d['parts'])):
            q=self.events.get(str(i),[])
            opt=next((o for b,k,f,o in q if b=='MIX'),{})
            self.locations.append((room.select(q,opt),opt))
            for b,k,f,o in q:
                if b not in ('BGM','AMB') or '_region' in o:continue
                if f:
                    active[b]=(i,b)
                    self.by_id[i,b]=(k,f,o)
                elif k=='停':active.pop(b,None)
            self.beds.append(active.copy())
    def block(self,key,index):
        i,bus=key[:2];k,f,o=self.by_id[key]
        tr=dict(bus=bus,slot=k,file=f,opt=o,pos=0,phase=1.,out=False,fade=1.,db=o.get('增益',0))
        src=self.source(tr)
        if src is None:return np.zeros((CHUNK,2),dtype="f")
        self.draw(tr,src,1)
        a,b=tr['a'],tr['b'];p=a+index*CHUNK
        cross=min((b-a)//5,frames(.7))
        if p>=b:p=a+cross+(p-b)%(b-a-cross)
        tr['pos']=p
        return self.draw(tr,src,CHUNK)[0].astype('f')
    def anchor(self,body,x):
        # Use original alignment, including any silence inserted on scene entry.
        times=self.tape.times[self.idx]
        if len(times)==len(body)+1 and len(times)>2 and len(set(np.diff(times)))>2:
            return np.clip(np.asarray(times)-self.lead,0,len(x))
        # A new segment can still be waiting for its first word alignment.
        return super().anchor(body,x)
    def space(self,z,voice=False):
        room=Room({})
        empty=np.zeros_like(z)
        direct,wet=room.process(self.current_room,z if voice else empty,empty if voice else z,self.opt,self.narr,np.zeros(len(z),'f'),0)
        a=direct if voice else z
        a=a+wet*.84
        return a,room.tail
    def line(self,i):
        d=self.d;seq=self.events.get(str(i),[])
        self.idx=i;self.current_room,opt=self.locations[i];self.opt=opt
        self.fractures.update(d['mix'].get('fractures',{}))
        v=Voice();v.opt=opt;v.n=self.tape.bounds[i+1]-self.tape.bounds[i]
        lead=self.lead=v.lead=frames(opt.get('留白',0))
        v.mask=frames(opt.get('静默',0)+.08) if opt.get('静默') else 0
        cuts=d['dry_bounds'];n=cuts[i+1]-cuts[i]
        with open(self.tape.dry_path,'rb') as src:
            src.seek(4*cuts[i]);x=np.fromfile(src,'f',n)
        if len(x)!=n or n<=0:raise IOError('独立人声缓存不完整')
        text=cue_sheet.calm(d['spoken'][i],False)[0]
        from chapter_fill import paced_voice
        x=paced_voice(x,text,self.rates,seq)
        v.end=lead+len(x)
        if v.end>v.n:raise IOError('独立人声与时间轴不匹配')
        k=self.tape.speakers[i]
        self.base_speed=self.rates[0]*self.rates[1+k] if self.rates else 1.
        self.narr=k==0 and not chorus.active(seq)
        fx=insert(seq,x,self.choir.get(chorus.key(text)) if chorus.active(seq) else None)
        pos=opt.get('声像',{1:-9,2:10,3:6,4:-8}.get(k,0))
        raw=pan(x,pos) if fx is None else fx*pan(np.ones_like(x),pos)
        raw=np.pad(raw,((lead,v.n-v.end),(0,0)))
        self.duck=0.;self.hold=0
        v.duck=self.control(np.pad(x,(lead,v.n-v.end)))
        import desk_dsp
        v.data,v.tail=self.space(desk_dsp.track(raw,self.desk,'VOICE'),True)
        v.data=v.data.astype('f')
        v.shots=[]
        self.tracks=[];self.report=[];self._pov=[]
        body=re.sub(r'<\|speaker:\d+\|>|\[[a-z]+\]','',text).strip()
        self.launch(i,[e for e in seq if e[0] in ('SFX','MIX')],body,x,lead,v.mask)
        import film_direction as film
        v.focus=film.point(opt,body,v.end,lead)
        v.pov=list(self._pov)
        for t in self.tracks:
            src=self.source(t)
            if src is None:continue
            z,_=self.draw(t,src,R*24)
            if z is None:continue
            if t['opt'].get('遮挡') or t['opt'].get('听感')=='聚焦':
                import perspective
                z=perspective.shade(t,z)
            s,tail=self.space(z)
            if hasattr(self,'desk_shot'):self.desk_shot(t,s,tail)
            else:v.shots.append((t['delay'],np.vstack((s,tail)).astype('f'),t['slot']))
        if any(e[0]=='EXTRA' for e in seq):
            z=np.zeros_like(raw)
            extras.layer(self,seq,z,v.duck,v.mask,pan)
            if opt.get('现场') or opt.get('焦点'):z*=film.curve(opt,'EXTRA',v.focus,np.arange(v.n,dtype='f'),v.n)
            s,tail=self.space(z)
            v.shots.append((0,np.vstack((s,tail)).astype('f'),''))  # Empty slot is EXTRA. None is the voice tail.
        return v

class Live:
    def __init__(self,tape,d):
        self.tape=tape;self.builder=Builder(tape,d)
        self.buses=mix_levels.available(d['mix'])
        self.pool=ThreadPoolExecutor(1,thread_name_prefix='TingJian-stems')
        self.jobs=OrderedDict()
        self.reset()
    def reset(self):
        self.levels=mix_levels.current(self.tape)
        self.manual_pos=None;self.pov=[];self.pov_state=None;self.started=False;self.prefetched=-1;self.idx=None;self.beds={};self.playing=[];self.pending=[]
        self.stretch=Stretch();self.running=False;self.duck=0.;self.limiter=1.
        for job in self.jobs.values():
            job.cancel()
        self.jobs.clear()
    def close(self):self.pool.shutdown(wait=False,cancel_futures=True)
    def request(self,key):
        jobs=self.jobs
        if key not in jobs:
            while len(jobs)>=18:
                _,old=jobs.popitem(last=False)
                old.cancel()
            fn=self.builder.line if key[0]=='v' else self.builder.block
            jobs[key]=self.pool.submit(fn,*key[1:])
        jobs.move_to_end(key)
        return jobs[key]
    def enter(self,i,at):
        b=self.builder
        new=b.beds[i];prev=self.idx
        self.idx=i;self.line=None;self.stretch=Stretch()
        self.request(('v',i))
        for key,t in list(self.beds.items()):
            if key not in new.values() and not t['out']:
                opt=next((o for bus,k,f,o in b.events.get(str(i),[]) if bus==key[1]),{})
                t.update(out=True,fade=max(.1,opt.get('淡化',b.cfg['fade'] if key[1]=='BGM' else 1.1))*R)
        for bus,key in new.items():
            if key in self.beds:continue
            j=key[0];o=b.by_id[key][2];lead=b.locations[j][1].get('留白',0)
            fade=max(.1,o.get('淡化',b.cfg['fade'] if bus=='BGM' else 1.1))
            if lead>=.35:fade=min(fade,max(.32,lead*(.52 if bus=='AMB' else .78)))
            p=self.tape.bounds[i]-self.tape.bounds[j]+at
            self.beds[key]=dict(pos=p,fade=fade*R,out=False,phase=min(1.,p/(fade*R)))
            self.request(('b',key,p//CHUNK))
        self.prefetch(i)
        if prev is None:self.playing=[]
        self.pending=[]
    def prefetch(self,i):
        b=self.builder
        if i+1<len(self.tape.times) and self.prefetched!=i:
            self.prefetched=i
            self.request(('v',i+1))
            for key in b.beds[i+1].values():
                if key not in b.beds[i].values():self.request(('b',key,0))
    def bed(self,key,t,n,need):
        p=t['pos'];chunks=[]
        while n:
            j,r=divmod(p,CHUNK);count=min(n,CHUNK-r)
            f=self.request(('b',key,j))
            if need:chunks.append(f.result()[r:r+count])
            if r+count>CHUNK//2:self.request(('b',key,j+1))
            n-=count;p+=count
        t['pos']=p
        if need:return chunks[0] if len(chunks)==1 else np.vstack(chunks)
    def pull(self,i,pos,ratio):
        t=self.tape;at=pos-t.bounds[i];end=t.bounds[i+1]-t.bounds[i]
        if self.manual_pos is None:self.manual_pos=pos
        if i!=self.idx:self.enter(i,at)
        if self.prefetched!=i:self.prefetch(i)
        ready=self.request(('v',i))
        target=mix_levels.current(t)
        start=not self.running and (ratio!=1. or 'BREATH' in self.buses or any(target.get(k,1.)!=1. for k in self.buses))
        if start and at and self.started:
            # While decoders warm up, keep the original take moving without blocking the device.
            start=ready.done() and all(self.request(('b',key,tr['pos']//CHUNK)).done() for key,tr in self.beds.items())
        self.started=True;self.running|=start
        if self.line is None and (self.running or ready.done() and ready.exception() is None):
            self.line=ready.result()
            self.pov.extend((t.bounds[i]+start_at,mode) for start_at,mode in self.line.pov)
            for when,z,slot in self.line.shots:
                if when>=at:self.pending.append((when,z,slot))
                elif at-when<len(z):self.playing.append([z,at-when,slot])
        v=self.line
        if self.running:
            if at<v.lead or at>=v.end:
                used=min(720,(v.lead if at<v.lead else end)-at)
                x=v.data[at:at+used]
            else:x,used=self.stretch.pull(v,at,v.end,ratio)
        else:
            used=min(720,end-at)
            x=t.read(pos,used)
        n=len(x)
        if not n:raise IOError('实时分轨读取失败')
        if self.running:
            fades=mix_levels.ramps(self.levels,target,n) if target!=self.levels else {}
            self.levels=target
            u=np.arange(n,dtype='f')
            a=at+u*(used/n)
            duck=v.duck[np.minimum(a.astype(int),end-1)]
            self.duck=max(self.duck-n/(R*1.2),float(duck[-1]))
            duck=np.maximum(duck,self.duck)
            bed=np.zeros((n,2),'f');wet=np.zeros_like(bed)
            safe=np.zeros_like(bed) if self.pov or v.opt.get('听点') or v.opt.get('情势') else None
            hush=np.clip((a-v.mask)/frames(.12),0,1) if v.mask else 1.
            last=i+1==len(self.builder.beds)
            quiet=not last and self.builder.locations[i+1][1].get('静默',0)
        if self.running and self.builder.regions:desk_regions.live(self,bed,self.manual_pos,n,fades,target,v,a,end,safe)
        self.manual_pos+=n
        for key,tr in list(self.beds.items()):
            y=self.bed(key,tr,n,self.running)
            sign=-1 if tr['out'] else 1
            if self.running:
                env=np.sin(np.clip(tr['phase']+sign*u/tr['fade'],0,1)*(math.pi/2))
                if key[1]=='BGM' and (last or quiet):
                    env*=np.sin(np.clip((end-a)/min(end,3.2*R),0,1)*(math.pi/2))**2
                if not tr['out'] and key[0]==i and v.lead>=.35*R:
                    env*=1+(.26 if key[1]=='AMB' else .12)*np.clip(2-2*a/v.lead,0,1)
                buf=y*env[:,None]
                if v.opt.get('现场') or v.opt.get('焦点'):
                    import film_direction as film
                    buf*=film.curve(v.opt,key[1],v.focus,a,end)
                if safe is not None and key[1]=='BGM':
                    safe+=buf*.75*fades.get('BGM',target.get('BGM',1.))
                    buf*=.25
                if v.opt.get('听点'):
                    import stage_dsp
                    buf=stage_dsp.bed(buf,v.opt,a,end,key[1])
                if key[1]=='AMB' and '转场' in v.opt:cinema.perspective(buf,dict(bus='AMB',out=tr['out']),v.opt,v.lead,at)
                bed+=buf*fades.get(key[1],target.get(key[1],1.))
            tr['phase']=min(1.,max(0.,tr['phase']+sign*n/tr['fade']))
            if tr['out'] and tr['phase']==0:del self.beds[key]
        for when,z,slot in self.pending:
            if when<at+used:self.playing.append([z,-min(n-1,round((when-at)*n/used)),slot])
        self.pending=[e for e in self.pending if e[0]>=at+used]
        active=[]
        for z,p,slot in self.playing:
            if self.running:
                lo=max(0,-p);hi=min(n,len(z)-p)
                if hi>lo:
                    volume=(1-duck_depth(slot)*duck[lo:hi,None]) if slot else 1.
                    if slot is not None:
                        bus=mix_levels.bus_for('SFX',slot) if slot else 'EXTRA'
                        volume=volume*(fades[bus][lo:hi] if bus in fades else target.get(bus,1.))
                    wet[lo:hi]+=z[p+lo:p+hi]*volume
            if p+n<len(z):active.append([z,p+n,slot])
        self.playing=active
        if v is not None and at+used==end and len(v.tail):self.playing.append([v.tail,0,None])
        if not self.running:return x,used
        depth=1-duck*(1-gain(-self.builder.cfg['duck']))
        mood={'警觉':-.68,'舒缓':.16,'温情':-.17}.get(v.opt.get('情势'),0.)
        if safe is not None:wet+=safe*depth[:,None]
        if mood:depth*=1+mood*np.sin(np.pi*a/end)**2
        if self.pov:
            import perspective
            self.pov=[(when,mode) for when,mode in self.pov if when+3.1*R>=pos]
            for when,mode in self.pov:
                if when-pos>used+.58*R:continue
                sec=(a+t.bounds[i]-when)/R
                env=np.minimum(np.clip((sec+.58)/.68,0,1),np.clip(((2.2 if mode=='聚焦' else 3.1)-sec)/.92,0,1))
                env=(env*env*(3-2*env))[:,None]
                if mode in perspective.FILTER:
                    hz,amp=perspective.FILTER[mode]
                    z,self.pov_state=perspective.sosfilt(perspective.filt(hz),bed,axis=0,zi=self.pov_state if self.pov_state is not None else np.zeros((1,2,2),'f'))
                    bed+=env*(amp*z-bed)
                else:bed*=1-(.53 if mode=='聚焦' else .84 if mode=='肃静' else .975)*env
        wet+=bed*depth[:,None]
        if v.mask:wet*=hush[:,None]
        if last:wet*=np.sin(np.clip((end-a)/min(end,1.8*R),0,1)*(math.pi/2))[:,None]**2
        out=1.36*(x+.32*np.tanh(wet/.32))
        self.limiter=min(1.,self.limiter+.035,.81/max(.01,float(np.max(abs(out)))))
        out*=self.limiter
        if start and at:
            k=min(n,used,480)
            fade=np.linspace(0,1,k,dtype='f')[:,None]
            out[:k]=t.read(pos,k)*(1-fade)+out[:k]*fade
        return out.astype('f',copy=False),used



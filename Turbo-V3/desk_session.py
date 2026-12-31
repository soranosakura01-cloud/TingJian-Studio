"""Non-destructive timeline. Reuse the reader's voice/foley DSP; only cache the visible neighborhood."""
from pathlib import Path
import desk_regions as regions
import copy,threading,queue,bisect,math,uuid,time,re
from types import SimpleNamespace
from collections import OrderedDict
import numpy as np
import cue_sheet as cue,extras,spatial,film_direction as film,remix,voice_bank
from live_stems import Builder,CHUNK
from desk_dsp import track,bus_for,R,fraction
LANES={'VOICE':'旁白与对白','EXTRA':'龙套','BREATH':'角色气声','SFX':'动作音效','AMB':'环境音','BGM':'背景音乐'}
SHOTS=('SFX','BREATH')
def peaks(z):
    if z is None or not len(z):return []
    k=max(1,len(z)//180)
    u=abs(z[:len(z)//k*k]).reshape(-1,k*2).max(1)
    return (u/max(.0001,u.max())).tolist()
def new_opts(old):
    return {k:v for k,v in old.items() if k not in ('_steps','_puddle','_alt','交替','取样','起点','终点','段','_score','_span','_theme_slot','_theme_auto','主题','_motif','_book','_auto_music','_sync','湿度','印记','规模','_desk')}
class Decode(Builder):
    def anchor(self,body,x):return spatial.Director.anchor(self,body,x)
    def desk_shot(self,t,s,tail):
        key=t['opt'].get('_item',self.prev)
        self.prev=key
        if key is not None:self.group.setdefault(key,[]).append((t['delay'],np.vstack((s,tail)).astype('f'),t['slot']))
    def render(self,i,seq):
        self.events[str(i)]=seq
        self.group={};self.prev=None
        v=self.line(i)
        self.ends[i]=v.end-v.lead
        voice=np.vstack((v.data,v.tail)) if len(v.tail) else v.data
        out={('VOICE',i):[(0,voice,None)]}
        if v.shots:out['EXTRA',i]=v.shots
        out.update(self.group)
        return out,v.duck,v.focus
class Session:
    def __init__(self,path,d,levels=None,timing=None,offline=False):
        self.timing=timing;self.path=Path(path);self.d=d;d=timing or d;self.bounds=list(d['bounds']);self.n=len(self.bounds)-1
        if not self.n or self.n+1!=len(d['dry_bounds']) or not d['mix'].get('stereo'):raise ValueError('需要立体声和完整的分段干声缓存')
        self.total=self.bounds[-1];self.levels=levels or {}
        self.trims=copy.deepcopy(d['mix'].get('desk',{}));self.changes={};self.solo=set()
        self.added=set();self.items={};self.seqs={};self.byline=[[] for _ in range(self.n)]
        self.lead=[];self.ends=[];self.masks=[];self.opts=[]
        self.history=[];self.redo=[];self.lock=threading.RLock()
        self.lines=OrderedDict();self.beds=OrderedDict();self.wave={};self.bed_wave={};self.view=(0,30*R);self.errors=queue.Queue()
        self.stop=False;self.player=False;self.pos=0;self.revision=0;self.fail=set()
        self.wake=threading.Event();self.focus=0;self.loaded=set()
        from slot_repair import Repair
        import cue_sheet
        plan=dict(d['mix'],events=Repair(cue_sheet.LIB).events(d['mix']['events']));active={}
        for i in range(self.n):
            seq=copy.deepcopy(plan['events'].get(str(i),[]));self.seqs[i]=seq
            opt=next((e[-1] for e in seq if e[0]=='MIX'),{})
            self.opts.append(opt);self.lead.append(round(opt.get('留白',0)*R))
            self.masks.append(round((opt['静默']+.08)*R) if opt.get('静默') else 0)
            self.ends.append(d['_editor_length'][i] if timing else max(1,self.bounds[i+1]-self.bounds[i]-self.lead[i]-round(opt.get('尾音',0)*R)))
            self.item(('VOICE',i),i,'VOICE',d['parts'][i],None)
            for j,e in enumerate(seq):
                b,k,f,o=e
                if b=='EXTRA':
                    if extras.key(k,o) not in plan.get('extras',{}):raise ValueError(f'第 {i+1} 段缺少龙套缓存')
                    if ('EXTRA',i) not in self.items:self.item(('EXTRA',i),i,'EXTRA',' / '.join(x[-1]['台词'] for x in seq if x[0]=='EXTRA'),None)
                if b not in ('SFX','BGM','AMB'):continue
                if b!='SFX' and not f and k!='停':continue
                if b!='SFX' and b in active:
                    prev=active.pop(b);prev.end=self.bounds[i];prev.fade=round(R*o.get('淡化',2.5 if b=='BGM' else 1.1))
                if not f:continue
                key=(i,j);bus=bus_for(b,k)
                it=self.item(key,i,bus,k,e)
                if b=='SFX':
                    o['_item']=key
                    a=o.get('锚','');txt=d['parts'][i];part=max(0,txt.find(a))/max(1,len(txt))
                    it.at=self.bounds[i]+self.lead[i]+int(part*self.ends[i]+R*o.get('偏移',0))
                    it.end=it.at+int(R*min(8,o.get('时长',.78)+(o.get('连击',1)-1)*o.get('间隔',.42)))
                else:it.end=self.total;active[b]=it
        self.background=[it for it in self.items.values() if it.bus in ("AMB","BGM")]
        for it in self.background:
            o=it.event[-1];fade=round(R*o.get('淡化',2.5 if it.bus=='BGM' else 1.1))
            if self.lead[it.i]>=.35*R:fade=min(fade,max(round(.32*R),round(self.lead[it.i]*(.52 if it.bus=='AMB' else .78))))
            end=min(self.total,it.end+it.fade)
            release=it.fade or min(end-it.at,round(R*(3.2 if it.bus=='BGM' else 1.8)))
            it.original=o.get('_region') or regions.region(it.at,end,fade,release)
        self.sync_beds()
        dummy=SimpleNamespace(bounds=self.bounds,times=d['times'],dry_path=self.path.with_suffix('.dry'),speakers=[voice_bank.who(x) for x in d['spoken']])
        self.worker=Decode(dummy,dict(d,mix=dict(plan,desk={},events=copy.deepcopy(plan['events']),fractures=copy.deepcopy(plan.get('fractures',{})))))
        self.worker.desk={};self.worker.ends={}
        if offline:return
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def item(self,key,i,bus,name,e):
        it=SimpleNamespace(key=key,i=i,bus=bus,name=name,event=e,at=self.bounds[i],end=self.bounds[i+1],fade=0)
        self.items[key]=it;self.byline[i].append(it);return it
    def visible(self,it):
        return (it.key not in self.added or self.changes.get(it.key,{}).get('added')) and not self.changes.get(it.key,{}).get('deleted')
    def region(self,it):
        return self.changes.get(it.key,{}).get('region',it.original)
    def sync_beds(self):
        for it in self.background:
            r=self.region(it);it.at=r['start'];it.end=r['end'];it.fade=0
        self.wake.set()
    def set_region(self,key,r):
        with self.lock:
            self.changes.setdefault(key,{})['region']=r;self.sync_beds()
    def drop(self,bus,k,file,p,private=False):
        import take_index
        if (bus,k) not in cue.SLOTS or bus not in ('SFX','BGM','AMB'):raise ValueError('未知声音槽')
        if not private and cue.SLOTS[bus,k]=='NSFW':raise ValueError('已关闭 NSFW 音效')
        if bus_for(bus,k)=='BREATH':raise ValueError('角色气声请通过人物绑定添加')
        if not any(x.name==file and take_index.Selection(cue.LIB).allowed(x) for x in cue.files(bus,k)):raise ValueError('素材不存在或已禁用')
        p=max(0,min(self.total-R//10,int(p)));i=self.index(p)
        with self.lock:
            self.checkpoint()
            key=(i,len(self.seqs[i]))
            opts={'_manual_edit':True,'_inserted':True}
            e=[bus,k,file,opts];it=self.item(key,i,bus,k,e)
            self.seqs[i].append(e);self.added.add(key);ch=self.changes[key]={'added':True}
            it.at=p
            if bus=='SFX':
                p=max(p,self.bounds[i]+self.masks[i]);it.at=p
                opts.update(切片='单次',增益=-4,_item=key,_desk_at=fraction(p-self.bounds[i],self.lead[i],self.ends[i]))
                ch['at']=p;it.end=p+R
            else:
                it.end=min(self.total,p+15*R)
                it.original=regions.region(p,it.end,min(R,(it.end-p)//4),min(2*R,(it.end-p)//4))
                ch['region']=it.original
                self.background.append(it)
            self.invalidate(key)
            return key
    def delete(self,key):
        with self.lock:
            it=self.items[key]
            if not it.event:return
            self.checkpoint();self.changes.setdefault(key,{})['deleted']=True;self.invalidate(key)


    def at(self,it):return self.changes.get(it.key,{}).get('at',it.at)
    def label(self,it):return self.changes.get(it.key,{}).get('replace',(it.name,''))[0]
    def ctrl(self,it):return self.changes.get(it.key,{}).get('ctrl',it.event[-1].get('_desk',{}) if it.event else {})
    def index(self,p):return max(0,min(self.n-1,bisect.bisect_right(self.bounds,p)-1))
    def state(self):return copy.deepcopy((self.trims,self.changes))
    def checkpoint(self):
        self.history=(self.history+[self.state()])[-60:];self.redo=[]
    def undo(self,redo=False):
        a,b=(self.redo,self.history) if redo else (self.history,self.redo)
        if not a:return
        with self.lock:
            b.append(self.state());before=self.changes;self.trims,self.changes=a.pop()
            self.sync_beds()
            for k in set(before)|set(self.changes):
                if any(before.get(k,{}).get(a)!=self.changes.get(k,{}).get(a) for a in ('added','deleted')):self.invalidate(k)
                if before.get(k,{}).get('replace')!=self.changes.get(k,{}).get('replace'):self.invalidate(k)
    def invalidate(self,k):
        it=self.items[k];self.revision+=1;self.fail.clear();self.wave.pop(k,None)
        if it.bus in SHOTS:
            self.loaded.discard(it.i)
        else:
            for key in list(self.bed_wave):
                if key[0]==k:self.bed_wave.pop(key)
            for key in list(self.beds):
                if key[0]==k:self.beds.pop(key)
        self.focus=it.i;self.wake.set()
    def change(self,key,**values):
        with self.lock:
            if isinstance(key,str):self.trims[key]=dict(self.trims.get(key,{}),**values)
            else:
                it=self.items[key];c=self.changes.setdefault(key,{})
                if 'at' in values:
                    if it.bus not in SHOTS:raise ValueError('只有短音效和角色气声支持拖动')
                    p=max(0,min(self.total-1,int(values['at'])));i=self.index(p)
                    c['at']=max(self.bounds[i]+self.masks[i],p)
                elif 'replace' in values:
                    c['replace']=values['replace'];self.invalidate(key)
                else:c['ctrl']=dict(self.ctrl(it),**values)
    def event(self,it,preview=False):
        e=copy.deepcopy(it.event);ch=self.changes.get(it.key,{})
        if ch.get('replace'):
            e[1],e[2]=ch['replace'];e[3]=new_opts(e[3])
            if e[0]=='SFX':e[3].setdefault('切片','单次')
        o=e[3]
        if preview:o.pop('_desk',None)
        else:
            o.pop('_item',None)
            if self.ctrl(it):o['_desk']=self.ctrl(it).copy()
            if 'at' in ch:
                pos=ch['at'];j=self.index(pos)
                o['_desk_at']=fraction(pos-self.bounds[j],self.lead[j],self.ends[j])
                o.pop('锚',None);o.pop('落点',None);o.pop('偏移',None)
                o['_desk_take']=o.get('_desk_take',it.i)
            if ch:
                for name in ('_model','_detail','_f6'):o.pop(name,None)
                o['_manual_edit']=True
        return e
    def compile(self):
        d=copy.deepcopy(self.d);plan=d['mix'];plan['desk']=copy.deepcopy(self.trims);plan['desk_version']=1
        moves=[]
        affected={self.items[k].bus for k,ch in self.changes.items() if 'region' in ch or ch.get('deleted')}
        for it in self.background:
            if it.key not in self.added and it.bus in affected:
                plan['events'][str(it.i)][it.key[1]][-1]['_region']=self.region(it)
        for key in sorted(self.added):
            it=self.items[key]
            if not self.visible(it):continue
            e=self.event(it)
            if it.bus in regions.BEDS:e[-1]['_region']=self.region(it)
            moves.append((self.index(self.at(it)),e))
        for i in range(self.n):
            q=plan['events'].get(str(i),[])
            for j in reversed(range(len(q))):
                key=(i,j)
                if key not in self.changes:continue
                it=self.items[key]
                if not self.visible(it):q.pop(j);continue
                e=self.event(it)
                if it.bus in regions.BEDS and (it.bus in affected or '_region' in it.event[-1]):e[-1]['_region']=self.region(it)
                dest=self.index(self.at(it)) if 'at' in self.changes[key] else i
                if dest==i:q[j]=e
                else:q.pop(j);moves.append((dest,e))
        for i,e in reversed(moves):plan['events'].setdefault(str(i),[]).append(e)
        for i,q in plan['events'].items():
            if sum(e[-1].get('连击',1) for e in q if e[0]=='SFX')>16:raise ValueError(f'第 {int(i)+1} 段音效超过16次，请移开部分音效')
        return d
    def build(self,progress):
        d=self.compile();dest=self.path.with_name(uuid.uuid4().hex+'.pcm');d['id']=dest.stem
        try:
            remix.build(self.path,d,{},dest,progress,keep_takes=True)
            if d['mix'].get('extras')!=self.d['mix'].get('extras'):raise IOError('龙套缓存发生变化')
            return dest,d
        except Exception:
            dest.unlink(missing_ok=True);dest.with_suffix('.dry').unlink(missing_ok=True);raise
    def read_line(self,i):
        with self.lock:
            rev=self.revision
            seq=[self.event(self.items[i,j],True) if (i,j) in self.items else e for j,e in enumerate(self.seqs[i]) if (i,j) not in self.items or self.visible(self.items[i,j])]
        out,duck,focus=self.worker.render(i,seq)
        metrics={}
        for k,clips in out.items():
            start=min(x[0] for x in clips);end=max(x[0]+len(x[1]) for x in clips)
            metrics[k]=(start,self.bounds[i+1]-self.bounds[i] if k==('VOICE',i) else end,peaks(clips[0][1]))
        with self.lock:
            if rev!=self.revision:return
            for k,(start,end,env) in metrics.items():
                it=self.items[k];it.at=self.bounds[i]+start;it.end=min(self.total,self.bounds[i]+end);self.wave[k]=env
            self.ends[i]=self.worker.ends[i];self.lines[i]=(out,duck,focus);self.loaded.add(i)
            if len(self.worker.levels)>300:self.worker.levels.clear()
            while len(self.lines)>15:self.lines.popitem(False)
    def read_bed(self,it,j):
        with self.lock:rev=self.revision;b,k,f,o=self.event(it,True)
        key=(it.i,b);self.worker.by_id[key]=(k,f,o)
        z=self.worker.block(key,j)
        with self.lock:
            if rev!=self.revision:return
            self.beds[it.key,j]=z
            self.bed_wave[it.key,j]=peaks(z)
            while len(self.beds)>27:self.beds.popitem(False)
    def near(self,p):
        i=self.index(p);ids=[i,i+1,i-1,i+2]+[j for j in range(i-2,max(-1,i-6),-1) if self.bounds[j+1]+3*R>p]
        for key,ch in list(self.changes.items()):
            if 'at' in ch and abs(ch['at']-p)<24*R:ids.append(key[0])
        return list(dict.fromkeys(j for j in ids if 0<=j<self.n))
    def loop(self):
        while not self.stop:
            with self.lock:
                p=self.pos;todo=[]
                for it in self.background:
                    if self.visible(it) and it.at<p+CHUNK and it.end>p:
                        offset=self.region(it)["offset"];j=max(0,(max(0,p-it.at)+offset)//CHUNK)
                        for h in (j,j+1):
                            if (it.key,h) not in self.beds and h*CHUNK<it.end-it.at+offset:todo.append(('bed',it.key,h))
                            elif (it.key,h) in self.beds:self.beds.move_to_end((it.key,h))
                for i in self.near(p)+[self.focus]:
                    if i not in self.lines or i not in self.loaded:todo.append(('line',i))
                    else:self.lines.move_to_end(i)
                start,end=self.view
                if not todo and not self.player:
                    for it in self.background:
                        if not self.visible(it) or it.at>=end or it.end<=start:continue
                        offset=self.region(it)['offset'];first=(max(0,start-it.at)+offset)//CHUNK
                        for h in range(first,min(first+24,math.ceil((min(end,it.end)-it.at+offset)/CHUNK))):
                            if (it.key,h) not in self.bed_wave:todo.append(('bed',it.key,h))
                if not self.player and len(self.loaded)<self.n:
                    i=next((j for j in range(self.index(start),self.index(end)+1) if j not in self.loaded and ('line',j) not in self.fail),None)
                    if i is not None:todo.append(('line',i))
                job=next((x for x in todo if x not in self.fail),None)
            if job is None:self.wake.wait(.06);self.wake.clear();continue
            try:
                if job[0]=='line':self.read_line(job[1])
                else:self.read_bed(self.items[job[1]],job[2])
            except Exception as e:
                self.fail.add(job);self.errors.put(str(e))
    def mix(self,p,n,tap=None):
        """Monitor reads only decoded buffers. Never does disk I/O in the device callback."""
        n=min(n,self.total-p,self.bounds[self.index(p)+1]-p)
        if n<=0:return np.zeros((0,2),'f')
        with self.lock:
            i=self.index(p);a=p-self.bounds[i]
            if i not in self.lines:return None
            _,duck,focus=self.lines[i];u=np.arange(n,dtype='f');x=a+u;opt=self.opts[i];nline=len(duck)
            out=np.zeros((n,2),'f')
            if self.player:
                for j in self.near(p):
                    if j not in self.lines and any(self.at(it)<p+n and self.at(it)+it.end-it.at>p and it.bus in SHOTS for it in self.byline[j]):return None
            def on(bus):return (not self.solo or bus in self.solo) and not self.trims.get(bus,{}).get('mute')
            def emit(it,y,sl):
                if tap is not None:
                    tap(it,y,sl,duck[sl]);return
                out[sl]+=track(y,self.trims,it.bus,{'_desk':self.ctrl(it)})*self.levels.get(it.bus,1.)
            for it in self.background:
                if not self.visible(it) or not on(it.bus) or it.at>=p+n or it.end<=p:continue
                reg=self.region(it);lo=max(0,it.at-p);hi=min(n,it.end-p);size=hi-lo
                rel=p+lo-it.at;j,r=divmod(rel+reg['offset'],CHUNK)
                z=self.beds.get((it.key,j))
                if z is None:return None
                y=z[r:r+size]
                if len(y)<size:
                    more=self.beds.get((it.key,j+1))
                    if more is None:return None
                    y=np.vstack((y,more[:size-len(y)]))
                env=regions.amplitude(reg,rel+np.arange(size))
                env*=1-duck[a+lo:a+hi]*(1-10**(-self.d['mix']['config']['duck']/20))
                if opt.get('听点'):
                    import stage_dsp
                    y=stage_dsp.bed(y,opt,x[lo:hi],nline,it.bus)
                emit(it,y*env[:,None]*film.curve(opt,it.bus,focus,x[lo:hi],nline),slice(lo,hi))
            for j in self.near(p):
                if j not in self.lines:continue
                for key,clips in self.lines[j][0].items():
                    it=self.items[key]
                    if not self.visible(it) or not on(it.bus):continue
                    offset=self.at(it)-it.at+self.bounds[j]
                    for dt,z,slot in clips:
                        lo=max(0,offset+dt-p);hi=min(n,offset+dt+len(z)-p)
                        if lo>=hi:continue
                        start=p+lo-offset-dt;y=z[start:start+hi-lo]
                        if slot:y=y*(1-spatial.duck_depth(slot)*duck[a+lo:a+hi,None])
                        emit(it,y,slice(lo,hi))
            return np.clip(1.36*out,-.86,.86)
    def seek(self,pos):
        self.pos=min(self.total-1,max(0,int(pos)));self.wake.set()
    def play(self):
        if not hasattr(self,'stream'):
            import sounddevice as sd
            from scipy.signal import resample_poly
            rate=R;channels=2
            try:sd.check_output_settings(samplerate=rate,channels=2,dtype='float32')
            except sd.PortAudioError:
                dev=sd.query_devices(kind='output');rate=int(dev['default_samplerate']);channels=min(2,dev['max_output_channels'])
            frames_in=720 if rate==R else 960
            def callback(buf,frames,info,status):
                target=buf;target.fill(0)
                if not self.player:return
                if rate!=R or channels!=2:buf=np.zeros((frames_in,2),'f')
                frames=frames_in
                buf.fill(0);done=0
                try:
                    while self.player and done<frames:
                        p=self.pos;y=self.mix(p,frames-done)
                        if y is None:break
                        if not len(y):self.player=False;break
                        buf[done:done+len(y)]=y;done+=len(y)
                        if self.pos==p:self.pos=p+len(y)
                    if rate!=R or channels!=2:
                        if rate!=R:buf=resample_poly(buf,rate,R,axis=0)
                        if channels==1:buf=buf.mean(1,keepdims=True)
                        target[:min(len(buf),len(target))]=buf[:len(target)]
                except Exception as e:self.errors.put(str(e));self.player=False
            stream=sd.OutputStream(samplerate=rate,channels=channels,dtype='float32',blocksize=round(frames_in*rate/R),latency='low',callback=callback)
            stream.start();self.stream=stream
        if self.pos>=self.total:self.seek(0)
        self.player=True;self.wake.set()
    def close(self):
        self.stop=True;self.player=False;self.wake.set()
        if hasattr(self,'stream'):self.stream.abort();self.stream.close();del self.stream



def timed(path,d,rates,notify):
    """Use the MP3 tempo path to derive sample counts, never estimate from text length."""
    from chapter_fill import paced_voice
    import line_pace
    b=[0];lengths=[];plan=d['mix'];old=plan.get('rates',[1.]*17)
    with Path(path).with_suffix('.dry').open('rb') as src:
        for i,(a,end) in enumerate(zip(d['dry_bounds'],d['dry_bounds'][1:])):
            notify(i,len(d['dry_bounds'])-1)
            seq=plan['events'].get(str(i),[])
            o=next((e[-1] for e in seq if e[0]=='MIX'),{})
            lead=round(o.get('留白',0)*R);tail=round(o.get('尾音',0)*R)
            line=cue.calm(d['spoken'][i],False)[0]
            who=voice_bank.who(line)+1
            n=d['bounds'][i+1]-d['bounds'][i]-lead-tail
            if rates[0]*rates[who]!=old[0]*old[who] or i==len(d['dry_bounds'])-2:
                src.seek(4*a);x=np.fromfile(src,'f',end-a)
                if len(x)!=end-a:raise IOError('原始干声不完整')
                if i==len(d['dry_bounds'])-2:
                    actual=len(paced_voice(x,line,old,seq))
                    tail+=n-actual
                n=len(paced_voice(x,line,rates,seq))
            b.append(b[-1]+lead+n+tail);lengths.append(n)
    return dict(d,bounds=b,_editor_length=lengths,mix=dict(plan,rates=rates))

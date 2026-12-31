"""Per-utterance spatial mixing. All positions are frames, including checkpoints."""
import sys,os,re,time,json,math,difflib
import desk_dsp,desk_regions
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d,uniform_filter1d
from scipy.signal import resample_poly,butter,sosfilt
from studio_mix import ambience_db,Mixer,Audio,R,env,interp,gain,BLOCK,STEP
from cue_sheet import LIB,folder
from acoustics import Room,ROOMS
HERE=Path(__file__).resolve().parent
APP=HERE if (HERE/'align').exists() else Path(__file__).resolve().parents[1]/'Turbo-V3'
FOOTSTEPS={'脚步','石板脚步','草地脚步','木地板脚步','雪地脚步','奔跑'}
BELLS={'小铜铃','黄铜手铃','铜风铃','铝风铃','陶瓷风铃','铃铛'}
def detail_gain(t,y,elapsed):
    # Lift the body of short footsteps and a bell's decay without accentuating its strike.
    slot=t['slot']
    if slot in BELLS:
        u=np.clip((elapsed/R-.018)/.16,0,1)
        lift=1.98+2.35*u*u*(3-2*u)
    elif slot.startswith('赤足·'):
        lift=1.32 if slot=='赤足·浅水' else 1.85
    elif slot in ('单枚钱币','钱币落桌','酒杯轻碰','茶盖轻碰'):lift=1.62
    elif slot in FOOTSTEPS:lift=1.58
    else:return y
    if np.ndim(lift):lift=lift[:,None]
    # Soft knee. Preserve the original transient level on already loud samples.
    return y*lift/np.sqrt(1+(lift*lift-1)*(y*y/(.18**2+y*y)))
def duck_depth(slot):
    if slot in BELLS:return .18
    if slot in FOOTSTEPS or slot.startswith('赤足·'):return .23
    return .45
def frames(t):return int(round(t*R))
def pan(x,value):
    p=[float(a)*.01 for a in str(value).split('>')]
    a=np.linspace(p[0],p[-1],len(x),dtype='f') if len(p)>1 else p[0]
    return np.column_stack((x*np.sqrt(1-a),x*np.sqrt(1+a))).astype('f')
def shape(x):
    peak=np.max(abs(x),axis=1) if x.ndim>1 else abs(x)
    block=np.pad(peak,(0,-len(x)%STEP)).reshape(-1,STEP).max(1)
    return interp(uniform_filter1d(np.minimum(1,.81/np.maximum(.01,maximum_filter1d(block,13))),5),len(x))
def speech(x):
    y=sosfilt(butter(2,65,fs=R,btype='highpass',output='sos'),x).astype('f')
    y*=min(2.2,.072/max(.001,y.std()))
    return y*shape(y)
class StereoSource(Audio):
    def block(self,i):
        if i in self.cache:return self.cache[i]
        sr=self.sr
        with sf.SoundFile(self.path) as f:
            start=max(0,(12*i-1)*sr)
            if start:f.seek(start)
            a=f.read(14*sr,dtype='float32',always_2d=True)
        if not len(a) or not np.isfinite(a).all():raise ValueError('空音频或无效采样')
        if a.shape[1]!=2:a=np.repeat(a.mean(1,keepdims=True),2,axis=1)
        if sr!=R:
            g=math.gcd(sr,R);a=resample_poly(a,R//g,sr//g,axis=0)
        off=R if i else 0
        a=a[off:off+BLOCK].copy()
        if not len(a):raise ValueError('音频已截断')
        if len(self.cache)>=4:self.cache.popitem(last=False)
        self.cache[i]=a
        return a
    def section(self,opt):
        a=frames(opt.get('起点',0));b=min(self.n,frames(opt['终点']) if '终点' in opt else self.n)
        if a>=b:raise ValueError('所选片段超出素材长度')
        mode=opt.get('段')
        if mode and self.n>R*8:
            if mode=='中段':a=self.n//3
            if mode=='尾段':a=self.n*2//3
            if mode in ('高潮','铺垫'):
                if not hasattr(self,'ranges'):
                    stats=[]
                    with sf.SoundFile(self.path) as f:
                        for pt in np.linspace(0,max(0,self.n-min(self.n//2,20*R)),min(17,1+self.n//(4*R))).astype(int):
                            f.seek(int(pt)*self.sr//R)
                            y=f.read(self.sr*5,dtype='float32',always_2d=True).mean(1)
                            if len(y)<self.sr:continue
                            k=self.sr//25;w=np.sqrt((y[:len(y)//k*k].reshape(-1,k)**2).mean(1))
                            stats.append((float(w.mean()+np.maximum(np.diff(w),0).mean()*2),int(pt)))
                    self.ranges=sorted(stats) or [(0,0)]
                a=self.ranges[-1][1] if mode=='高潮' else self.ranges[len(self.ranges)//4][1]
        return a,b
    def bed_sample(self,p,count,a,b,norm):
        y=self.read(p,count)
        if not norm or count==0:return y
        # Use source time, independent of phrase boundaries, seeks and live chunk size.
        # Smooth over 8 s of music. Never measure the fader, fades or dialogue duck.
        if not hasattr(self,'music_windows'):self.music_windows={}
        step=4*R
        def correction(i):
            key=(a,b,i)
            if key not in self.music_windows:
                center=min(b,a+i*step)
                lo=max(a,center-step);hi=min(b,center+step)
                sample=self.read(lo,hi-lo)
                rms=float(np.sqrt(np.mean(sample*sample)))
                peak=float(np.max(np.abs(sample)))
                self.music_windows[key]=(rms,peak)
            rms,peak=self.music_windows[key]
            # Leave fades and intentional rests quiet. Limit the amount of lift.
            factor=(.049/max(.00001,rms*norm))**.86
            return min(2.05,max(.33,factor),.53/max(.0001,peak*norm))
        j=0
        while j<count:
            i,r=divmod(p+j-a,step)
            n=min(count-j,step-r)
            left=correction(i);right=correction(i+1)
            y[j:j+n]*=(left+(right-left)*((r+np.arange(n,dtype='f'))/step))[:,None]
            j+=n
        return y
    def loop(self,p,n,a,b,norm=None):
        cross=min((b-a)//5,frames(.7));z=np.empty((n,2),'f');i=0
        while i<n:
            if p>=b:p=a+cross
            k=min(n-i,b-p);y=self.bed_sample(p,k,a,b,norm)
            if cross and p+k>b-cross:
                j=max(0,b-cross-p);q=p+j-b+cross
                u=np.arange(q,q+k-j)[:,None]*math.pi/(2*cross)
                y[j:]=np.cos(u)*y[j:]+np.sin(u)*self.bed_sample(a+q,k-j,a,b,norm)
            z[i:i+k]=y;i+=k;p+=k
        return z,p
from concurrent.futures import ThreadPoolExecutor
_decode_pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix="TJ_decode")
def _ahead(path,root):
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):return None
    return StereoSource(path)

class Director(Mixer):
    source_type=StereoSource
    def __init__(self,plan,state=None,root=LIB):
        super().__init__(plan,state,root)
        self.qc=dict((state or {}).get('qc',{}))
        self.fractures=plan.setdefault('fractures',{})
        self.break_cache={}
        self.extras=plan.setdefault("extras",{})
        self.choir=plan.setdefault('choir',{})
        self.rates=plan.get('rates')
        self.regions=desk_regions.regions(self.events)
        self.desk=plan.get('desk',{})
        self.output_levels=plan.get('_export_levels',{})
        self.voice_only=plan.get('voice_only',False)
        self.room=Room((state or {}).get('room',{}))
        self._pov_tail=(state or {}).get('pov_tail',[])
        self.clock=(state or {}).get('clock',0);self.report=[];self.rec=None;self.levels={}
    def _preload(self,i):
        # Futures and decoded audio are confined to this mixer. They never touch track state.
        if not hasattr(self,'_next'):self._next={}
        for key in list(self._next):
            if self._next[key][0]<i:
                self._next.pop(key)[2].cancel()
        for j in (i,i+1):
            for bus,name,file,opt in self.events.get(str(j),()):
                if bus not in ('SFX','AMB','BGM') or not file or Path(file).name!=file or ':' in file:continue
                try:
                    p=folder(bus,name,self.root)/file
                    if p in self.cache or p in self._next or len(self._next)>=10:continue
                    st=p.stat()
                    self._next[p]=(j,(st.st_size,st.st_mtime_ns),_decode_pool.submit(_ahead,p,self.root))
                except (OSError,KeyError,ValueError):pass
    def _load_source(self,p):
        item=getattr(self,'_next',{}).pop(p,None)
        if item:
            try:
                st=p.stat()
                if (st.st_size,st.st_mtime_ns)==item[1]:
                    obj=item[2].result()
                    if obj is not None:return obj
            except Exception:pass
        return self.source_type(p)
    def snapshot(self):
        return dict(super().snapshot(),qc=dict(self.qc,notes=list(self.qc.get('notes',[]))),clock=self.clock,room=self.room.snapshot(),pov_tail=self._pov_tail)
    def flush_marks(self):
        if not getattr(self,'_pending_marks',None):return
        import sqlite3,contextlib
        try:
            with contextlib.closing(sqlite3.connect(self._markfile,timeout=.025)) as con:
                con.execute('CREATE TABLE IF NOT EXISTS timing(key BLOB PRIMARY KEY, data BLOB)')
                con.executemany('INSERT OR REPLACE INTO timing VALUES(?,?)',self._pending_marks.items())
                con.execute('DELETE FROM timing WHERE rowid <= (SELECT max(rowid)-8192 FROM timing)')
                con.commit()
        except sqlite3.Error:pass
        self._pending_marks.clear()
    def anchor(self,body,x):
        # Avoid writing on every utterance. Store only exact alignment maps, never speech or text.
        import hashlib,sqlite3,contextlib
        if not (HERE/'resume').is_dir():return self._align(body,x)
        if not hasattr(self,'_markfile'):
            self._markfile=HERE/'resume'/'cue-times-v2.sqlite'
            self._pending_marks={}
        key=hashlib.blake2b(digest_size=24)
        key.update(body.encode('utf8'));key.update(np.ascontiguousarray(x).view('u1'))
        k=key.digest()
        blob=self._pending_marks.get(k)
        try:
            if blob is None and self._markfile.is_file():
                with contextlib.closing(sqlite3.connect(self._markfile,timeout=.015)) as con:
                    row=con.execute('SELECT data FROM timing WHERE key=?',(k,)).fetchone()
                    if row:blob=row[0]
            if blob:
                times=np.frombuffer(blob,dtype='<f8')
                if len(times)==len(body)+1 and np.isfinite(times).all() and times.min()>=0 and times.max()<=len(x):return times
        except (sqlite3.Error,TypeError,ValueError):pass
        self._estimated=False
        times=self._align(body,x)
        if not self._estimated:
            self._pending_marks[k]=np.asarray(times,'<f8').tobytes()
            if len(self._pending_marks)>=32:self.flush_marks()
        return times
    def _align(self,body,x):
        base=np.linspace(0,len(x),len(body)+1)
        try:
            if self.rec is None:
                sys.path.insert(0,str(APP/'asr'))
                import sherpa_onnx
                self.rec=sherpa_onnx.OnlineRecognizer.from_zipformer2_ctc(tokens=str(APP/'align/tokens.txt'),model=str(APP/'align/model.int8.onnx'),num_threads=2)
            rec=self.rec;st=rec.create_stream()
            st.accept_waveform(16000,np.pad(resample_poly(x,2,3),(0,16000)));st.input_finished()
            while rec.is_ready(st):rec.decode_stream(st)
            heard=rec.get_result(st).replace(' ','')
            ts=rec.timestamps(st)
            if len(ts)!=len(heard):ts=[t for t,w in zip(ts,rec.tokens(st)) if w.startswith('▁')]
            match={0:0,len(body):len(x)}
            if len(ts)>1 and heard and len(ts)!=len(heard):ts=np.interp(np.linspace(0,len(ts)-1,len(heard)),np.arange(len(ts)),ts)
            if len(ts)==len(heard):
                for i,j,k in difflib.SequenceMatcher(None,body,heard,autojunk=False).get_matching_blocks():
                    for o in range(k):match[i+o]=min(len(x),frames(ts[j+o]))
            if len(match)>2:
                ix=sorted(match);return np.interp(np.arange(len(body)+1),ix,[match[p] for p in ix])
        except Exception:pass
        self._estimated=True
        if '按字数估算落点' not in self.log:self.log.append('按字数估算落点')
        return base
    def launch(self,i,seq,body,x,lead,mask):
        from line_pace import factor
        pace=factor(seq)*getattr(self,"base_speed",1.)
        times=None
        first_new=len(self.tracks)
        for bus,name,file,opt in seq:
            if bus in ('MIX','VOICE','EXTRA') or '_region' in opt:continue
            if bus in ('BGM','AMB') and not file and name!='停':continue
            if bus!='SFX':
                for t in self.tracks:
                    if t['bus']==bus and not t['out']:
                        fade=opt.get('淡化',self.cfg['fade'] if bus=='BGM' else 1.1)
                        if name=='停' and bus=='BGM' and not mask:fade=max(1.5,fade)
                        t.update(out=True,fade=fade)
            if not file:continue
            anchor=opt.get('锚');delay=frames(opt.get('空拍',0)) if bus=='BGM' else 0
            if bus=='SFX':
                delay=lead+frames(opt.get('偏移',0)/pace)
                if anchor:
                    if times is None:times=self.anchor(body,x)
                    if anchor in body:
                        at=body.index(anchor)+(len(anchor) if opt.get('落点')=='词尾' else 0)
                        delay+=int(times[min(len(times)-1,at)])
                delay=desk_dsp.start(opt,lead,len(x),mask,max(mask,delay))
                if opt.get('听感') in ('内听','抽离','聚焦','水下','震后','失焦','肃静'):
                    if not hasattr(self,'_pov'):self._pov=[]
                    self._pov.append((delay,opt['听感']))
            for j in range(opt.get('连击',1)):
                alt=j%2 and opt.get('_alt')
                slot=opt['交替'] if alt else name
                fname=alt or file
                p=opt.get('声像','0')
                shoe=name.startswith(('皮靴·','皮鞋·','布鞋·','高跟鞋·'))
                if bus=='SFX' and (name.startswith('赤足·') or shoe or '移动' in opt or opt.get('_steps')):
                    takes=opt.get('_steps')
                    if takes:fname=takes[j%len(takes)]
                    path=list(map(float,str(p).split('>')))
                    point=path[0]+(path[-1]-path[0])*j/max(1,opt.get('连击',1)-1)
                    if opt.get('连击',1)>1:p=str(round(max(-100,min(100,point+(3 if j%2 else -3)))))
                elif j%2 and name not in ('水晶铃','琉璃铃','金铃','银铃'):p='>'.join(str(-int(v)) for v in p.split('>'))
                if len(self.tracks)>=40:self.log.append('同时发声过多');break
                dt=delay+frames(j*opt.get('间隔',.42)/pace)
                self.tracks.append(dict(bus=bus,slot=slot,file=fname,pos=0,phase=0.,out=False,delay=dt,pan=p,db=opt.get('增益',0),fade=opt.get('淡化',self.cfg['fade'] if bus=='BGM' else 1.1),opt=opt))
                if bus=='SFX':
                    track=self.tracks[-1];track['_step']=j
                    if opt.get('景别') in ('前景','后景'):
                        track['_room']=getattr(self,'current_room','干声')
                        track['_reflection']=next((o.get('混响',100) for b,_,_,o in seq if b=='MIX'),100)
                    track['take_index']=opt.get('_desk_take',i)+j
                    if shoe and j%2:
                        track['db']-=1.25
                        if opt.get('_f6'):track['delay']+=frames(.014/pace)
                    if '移动' in opt and opt.get('连击',1)>1:
                        z=j/(opt['连击']-1)
                        distance={'走近':1-z,'远离':z,'经过':abs(2*z-1)}[opt['移动']]
                        track['db']-=8*distance
                        if distance>.74 and '遮挡' not in opt:track['opt']=dict(opt,遮挡='远景')
                    import fracture
                    size=fracture.scale(slot,body,opt)
                    if size=='大':
                        key=json.dumps([i,j,slot,fname],ensure_ascii=False)
                        if key not in self.fractures:self.fractures[key]=fracture.select(self.root,slot,fname)
                        mixopt=next((o for b,k,f,o in seq if b=='MIX'),{})
                        self.tracks[-1].update(layers=self.repair.layers(self.fractures[key]),space=[self.current_room,mixopt.get('混响',100)])
                    elif size=='小':
                        self.tracks[-1].update(opt=dict(opt,时长=min(.55,opt.get('时长',.55))),db=opt.get('增益',0)-5)
                if bus=='SFX' and opt.get('_puddle') and name.startswith('赤足·'):
                    strength=opt.get('湿度',0)*(.22 if name in ('赤足·地毯','赤足·厚地毯','赤足·毛皮','赤足·软垫') else .64)**j
                    if strength>=8 and len(self.tracks)<40:
                        clips=opt['_puddle']
                        self.tracks.append(dict(bus='SFX',slot='赤足·浅水',file=clips[(i+j)%len(clips)],pos=0,phase=0.,out=False,delay=dt+frames(.018),pan=p,db=opt.get('增益',0)-4+20*math.log10(strength/100),fade=1.1,opt={'时长':.21},take_index=i+j))
                self.report.append([i,round((self.clock+dt)/R,3),slot,p,fname])
        if len(self.tracks)>first_new:
            from combat_scene import CHARGE,SPELL
            import grand_cast
            CHARGE=CHARGE|set(grand_cast.PRE.values())
            SPELL=SPELL|set(grand_cast.NAMES)
            arrivals=[tr['delay'] for tr in self.tracks[first_new:] if tr['slot'] in SPELL or tr['slot']=='蓄力中断']
            if arrivals:
                for tr in self.tracks[first_new:]:
                    if tr['slot'] not in CHARGE or '_desk_at' in tr['opt'] or '时长' in tr['opt']:continue
                    ends=[at for at in arrivals if at>tr['delay']]
                    if ends:tr['_windframes']=max(1,min(ends)-tr['delay']-frames(.025))
    def draw(self,t,src,count):
        y,keep=self._desk_source(t,src,count)
        if y is not None and (self.desk or '_desk' in t['opt']):
            y=desk_dsp.track(y,self.desk,desk_dsp.bus_for(t['bus'],t['slot']),t['opt'])
        return y,keep
    def _desk_source(self,t,src,count):
        bus=t['bus'];shot=bus=='SFX';opt=t['opt']
        if 'layers' in t:
            import fracture
            key=json.dumps([t['file'],t['layers'],t['space'],opt.get('时长')])
            if key not in self.break_cache:
                if len(self.break_cache)>=4:self.break_cache.pop(next(iter(self.break_cache)))
                self.break_cache[key]=fracture.design(self,t,src)
            z=self.break_cache[key];p=t['pos'];b=len(z)
            y=z[p:p+count];t['pos']+=len(y)
            q=[float(n)*.01 for n in str(t['pan']).split('>')]
            pos=q[0]+(q[-1]-q[0])*(p+np.arange(len(y)))/b
            db=self.cfg[bus]
            return y*np.sqrt(np.column_stack((1-pos,1+pos)))*(gain(db+13+t['db']) if db>-60 else 0),t['pos']<b
        if 'b' not in t:
            if shot:
                import one_shot
                a,b=one_shot.window(src,t['slot'],opt,t.get('take_index',0))
                if '_windframes' in t:
                    if t['_windframes']<frames(.09):return None,False
                    a=max(a,b-t['_windframes'])
            else:a,b=src.section(opt)
            key=(src.path,a,b)
            if key not in self.levels:
                sample=src.read(a,min(b-a,12*R))
                level=float(np.percentile(env(sample.mean(1)),95)) if shot else float(sample.std())
                self.levels[key]=min(28.,(.065 if shot else .031 if bus=='BGM' else .011)/max(.0003,level),.42/max(.001,float(abs(sample).max())))
            t.update(a=a,b=b,pos=a,norm=self.levels[key])
        a,b,p=t['a'],t['b'],t['pos']
        if shot:count=min(count,b-p)
        fade=max(.1,t['fade'])*R
        if t['out']:count=min(count,math.ceil(t['phase']*fade))
        if count<=0:return None,False
        u=np.arange(count,dtype='f')
        if shot:
            depth=opt.get('景别')
            if depth in ('前景','后景'):
                from fight_depth import render
                y=render(src,p,count,a,depth,t.get('_room','干声'),t.get('_reflection',100))
            else:y=src.read(p,count).mean(1)
            q=[int(n) for n in str(t['pan']).split('>')]
            if len(q)==2:
                v=.01*(q[0]+(q[1]-q[0])*(p-a+u)/max(1,b-a))
                y=np.column_stack((y*np.sqrt(1-v),y*np.sqrt(1+v)))
            else:y=pan(y,q[0])
            # Keep the baked side signal. The shared Room supplies environment-specific reflections.
            if src.path.parent.parent.name in ('大招声场','大型破坏','冰系小招','冰系中招','冰系大招','元素补充'):
                original=src.read(p,count)
                side=(original[:,0]-original[:,1])*.5
                width=.48 if depth=='后景' else .96
                side*=width*(1-abs(v) if len(q)==2 else 1-abs(q[0])*.01)
                y[:,0]+=side;y[:,1]-=side
            amp=np.minimum(1,(p-a+u)/(.005*R))*np.minimum(1,(b-p-u)/min(.09*R,(b-a)*.18))
            if opt.get('移动') and opt.get('连击',1)==1:
                z=(p-a+u)/max(1,b-a)
                distance={'走近':1-z,'远离':z,'经过':np.abs(2*z-1)}[opt['移动']]
                amp*=10**(-.4*distance)
            t['pos']+=count;keep=t['pos']<b
        else:
            y,t['pos']=src.loop(p,count,a,b,t['norm'] if bus=='BGM' else None)
            sign=-1 if t['out'] else 1
            amp=np.sin(np.clip(t['phase']+u*(sign/fade),0,1)*(np.pi/2))
            t['phase']=min(1.,max(0.,t['phase']+sign*count/fade))
            keep=not t['out'] or t['phase']>1e-6
        db=self.cfg[bus]
        out=y*amp[:,None]*(t['norm']*gain(db+{'BGM':19,'AMB':21,'SFX':13}[bus]+t['db']+ambience_db(t,src)) if db>-60 else 0.)
        if shot and (opt.get('轨道') or opt.get('移动')):
            import stage_dsp
            out=stage_dsp.shot(out,t,(p-a+u)/max(1,b-a))
        if shot:out=detail_gain(t,out,p-a+u)
        return out,keep
    def mix(self,i,dry,last=False,text=''):
        start=time.perf_counter()
        if not self.voice_only:self._preload(i)
        seq=self.events.get(str(i),[])
        from cue_sheet import muted_breath
        if seq:seq=[e for e in seq if e[0]!='SFX' or not muted_breath(e[1])]
        from voice_fx import insert
        import chorus
        extra=self.choir.get(chorus.key(text)) if chorus.active(seq) else None
        from chapter_fill import paced_voice
        import voice_bank
        self.base_speed=self.rates[0]*self.rates[1+voice_bank.who(text)] if self.rates else 1.
        dry=paced_voice(dry,text,self.rates,seq)
        processed=insert(seq,dry,extra)
        if self.voice_only:
            self.clean=dry;self.clock+=len(dry);self.cost+=time.perf_counter()-start
            return processed if processed is not None else np.column_stack((dry,dry))
        opt=next((o for b,k,f,o in seq if b=='MIX'),{})
        lead=frames(opt.get('留白',0));tail=frames(opt.get('尾音',0))
        quiet=frames(opt.get('静默',0))
        mask=quiet+frames(.08) if quiet else 0
        head=re.match(r'<\|speaker:(\d+)\|>',text)
        body=re.sub(r'<\|speaker:\d+\|>|\[[a-z]+\]','',text).strip()
        room=self.current_room=self.room.select(seq,opt)
        self._pov=list(self._pov_tail)
        import film_direction as film
        self.launch(i,seq,body,dry,lead,mask)
        # Only treat an actual window movement as a change of acoustic aperture.
        aperture=[]
        if not (head and head[1]!='0') and opt.get('动作')!='关闭' and not opt.get('静默') and any(tr['bus']=='AMB' for tr in self.tracks):
            for m in re.finditer('推开木窗|打开木窗|推开窗户|拉开窗户|推开窗扇|开窗|打开窗户|关上窗户|合上木窗|关窗',body):
                if re.search('没有|还没|尚未|仿佛|如果|准备|未曾|不许|想要|正要|别|不要',re.split('[，。！？；]',body[:m.start()])[-1]):continue
                aperture.append((lead+round(len(dry)*m.start()/max(1,len(body))),m[0].startswith(('关','合'))))
        if last:

            import grand_cast,fracture_rules,element_scene
            for tr in self.tracks:
                if tr['bus']!='SFX' or '_slice' in tr or tr['slot'] not in grand_cast.ALL|fracture_rules.WIDE|element_scene.ALL|{'江潮拔起','洪峰碾压','浪爆回落','雷法轰击','逆潮蓄压'} and 'layers' not in tr:continue
                try:
                    src=self.source(tr)
                    if src is None:continue
                    end=tr.get('b',min(frames(tr['opt'].get('时长',12)),frames(4.3) if 'layers' in tr else src.n))
                    remain=min(end-tr['pos'],tr.get('_windframes',end))
                    tail=max(tail,min(frames(12),tr['delay']+remain-lead-len(dry)+frames(.22)))
                except (OSError,ValueError,RuntimeError,KeyError):continue
        focus=film.point(opt,body,len(dry)+lead,lead)
        if last:self.flush_marks()
        if last:
            tail=max(tail,frames(max(1.1,ROOMS[room][0]*.82)) if room!='干声' or self.tracks or self.room.tail.size else 0)
        self.clean=x=np.pad(dry,(lead,tail));n=len(x)
        voice=pan(x,opt.get('声像',{1:-9,2:10,3:6,4:-8}.get(int(head[1]) if head else 0,0)))
        if processed is not None:
            pos=opt.get('声像',{1:-9,2:10,3:6,4:-8}.get(int(head[1]) if head else 0,0))
            voice=np.pad(processed,((lead,tail),(0,0)))*pan(np.ones_like(x),pos)
        # New beds should not inherit the previous line's held attenuation.
        # Keep outgoing tracks at the previous depth during their crossfade.
        entering=lead>=frames(.35) and not mask and any(b in ('BGM','AMB') and f for b,k,f,o in seq)
        previous=self.duck
        if entering:self.duck=0.;self.hold=0
        duck=self.control(x)
        if entering:
            for tr in self.tracks:
                if tr['bus'] in ('BGM','AMB') and not tr['out'] and tr['pos']==0 and tr['phase']==0:
                    tr['fade']=min(tr['fade'],max(.32,lead/R*(.52 if tr['bus']=='AMB' else .78)))
                    tr['intro_at']=self.clock
                    tr['intro_frames']=lead
            oldcurve=np.maximum(duck,previous*np.clip(1-np.arange(n,dtype='f')/max(1,lead*1.65),0,1))
        music_safe=np.zeros_like(voice) if self._pov or opt.get('情势') or opt.get('听点') else None
        wet=np.zeros_like(voice);remaining=[];local=np.zeros_like(voice)
        nxt=self.events.get(str(i+1),[])
        nextquiet=any(b=='MIX' and o.get('静默',0)>0 for b,k,f,o in nxt)
        stop=next((o for b,k,f,o in nxt if b=='BGM' and k=='停'),None)
        # Look one line ahead, so the musical phrase can fall away before the silence.
        def fadeout(length):
            u=np.linspace(0,1,length,dtype='f')
            return (1-u*u*(3-2*u))**1.35
        import cinema
        dramatic=cinema.dynamics(opt,n)
        music=np.ones(n,'f')
        gap_next=any(b=='BGM' and f and o.get('空拍') and '_region' not in o for b,k,f,o in nxt)
        if nextquiet or last or gap_next:
            seconds=3.2 if last else (stop or {}).get('淡化',2.6)
            k=min(n,frames(max(2.4,seconds)))
            music[-k:]=fadeout(k)
        if mask:
            # Entering a pause without stopping the soundtrack resumes it softly.
            k=min(n-mask,frames(.65))
            music[:mask]=0;music[mask:mask+k]*=1-fadeout(k)
        if nextquiet:
            for tr in self.tracks:
                if tr['bus']=='BGM':tr['prequiet']=True
        if self.regions:desk_regions.launch(self,n)
        for t in self.tracks:
            dt=min(t['delay'],n);t['delay']-=dt
            if dt>=n:remaining.append(t);continue
            try:
                src=self.source(t)
                if src is None:continue
                y,keep=desk_regions.render(self,t,src) if '_slice' in t else self.draw(t,src,n-dt)
                if keep:remaining.append(t)
                if y is None:continue
                sl=slice(dt,dt+len(y))
                if t['bus']=='SFX':
                    if self.output_levels:
                        from mix_levels import bus_for
                        y=y*self.output_levels.get(bus_for('SFX',t['slot']),1.)
                    if t['opt'].get('遮挡') or t['opt'].get('听感')=='聚焦':
                        import perspective
                        y=perspective.shade(t,y)
                    local[sl]+=y*(1-duck_depth(t['slot'])*duck[sl,None])
                else:
                    if t['bus']=='BGM':
                        if mask and t.get('prequiet') and t['out']:continue
                        if '_slice' not in t or mask or nextquiet:y*=music[sl,None]
                        if mask:t.pop('prequiet',None)
                    if '转场' in opt:cinema.perspective(y,t,opt,lead,dt)
                    if t['bus']=='AMB' and (aperture or t.get('_closed8') or t.get('_target8')):
                        from life_scene import window_filter
                        y=window_filter(y,t,aperture,dt,R)
                    if '情势' in opt and t['bus']!='BGM':y*=dramatic[sl]
                    if opt.get('现场') or opt.get('焦点'):y=y*film.curve(opt,t['bus'],focus,dt+np.arange(len(y),dtype='f'),n)
                    # Retain the scored fades, editor envelope, dialogue duck and user gain.
                    # Only a quarter of music follows scene filtering and SFX perspectives.
                    safe=None
                    if music_safe is not None and t['bus']=='BGM':
                        safe=y*.75
                        y=y*.25
                        if '情势' in opt:y*=dramatic[sl]
                    if opt.get('听点'):
                        import stage_dsp
                        y=stage_dsp.bed(y,opt,dt+np.arange(len(y),dtype='f'),n,t['bus'])
                    depth=duck[sl]
                    if entering and '_slice' not in t and t.get('intro_at')!=self.clock:depth=oldcurve[sl]
                    if not t['out'] and 'intro_at' in t:
                        # A modest foreground lift, tapering off before narration.
                        span=t['intro_frames']
                        u=np.clip(((self.clock+dt-t['intro_at'])+np.arange(len(y),dtype='f'))/span,0,1)
                        blend=np.clip((u-.48)/.52,0,1)
                        lift=2.0 if t['bus']=='AMB' else 1.
                        intro=(1+(gain(lift)-1)*(1-blend*blend*(3-2*blend)))[:,None]
                        y*=intro
                        if safe is not None:safe*=intro
                        if self.clock+n>=t['intro_at']+span:
                            t.pop('intro_at');t.pop('intro_frames')
                    if safe is not None:music_safe[sl]+=safe*getattr(self,'output_levels',{}).get('BGM',1.)*(1-depth[:,None]*(1-gain(-self.cfg['duck'])))
                    wet[sl]+=y*self.output_levels.get(t['bus'],1.)*(1-depth[:,None]*(1-gain(-self.cfg['duck'])))
            except Exception as exc:self.log.append(f"{t['slot']}：{exc}")
        self.tracks=[a for a in remaining if not ((nextquiet and stop is not None or gap_next and '_slice' not in a) and a['bus']=='BGM')]
        if self.extras:
            import extras
            if opt.get('现场') or opt.get('焦点'):
                ambient_cast=np.zeros_like(local)
                extras.layer(self,seq,ambient_cast,duck,mask,pan,self.output_levels.get('EXTRA',1.))
                local+=ambient_cast*film.curve(opt,'EXTRA',focus,np.arange(n,dtype='f'),n)
            else:
                extras.layer(self,seq,local,duck,mask,pan,self.output_levels.get('EXTRA',1.))
        voice=desk_dsp.track(voice,self.desk,'VOICE')
        voice,echo=self.room.process(room,voice,local,opt,bool(head and head[1]=='0' and not chorus.active(seq)),duck,mask)
        if self._pov:
            import perspective
            perspective.process(self._pov,wet,lead,n)
            self._pov_tail=[(at-n,mode) for at,mode in self._pov if at+frames(2.2 if mode=='聚焦' else 3.1)>n]
        if music_safe is not None:wet+=music_safe
        wet+=local+echo
        if mask:
            wet[:mask]*=np.clip(1-np.arange(mask)[:,None]/frames(.08),0,1)
            k=min(n-mask,frames(.012));wet[mask:mask+k]*=np.linspace(0,1,k)[:,None]
        if last:
            k=min(n,frames(1.8));wet[-k:]*=fadeout(k)[:,None]
        y=1.36*(voice+.32*np.tanh(wet/.32));y*=shape(y)[:,None]
        import cine_qc
        cine_qc.meter(self.qc,i,y,voice,wet,seq,last)
        self.clock+=n;self.cost+=time.perf_counter()-start
        return np.clip(y,-.86,.86).astype('f')





"""Offline item print using the timeline monitor. No plugin binary runs in the reader."""
import os,sys,json,time,uuid,re,shutil,threading,queue,subprocess
from pathlib import Path
import numpy as np,soundfile as sf
from desk_session import Session,R,CHUNK,LANES
from desk_dsp import adjust
PREF=Path(__file__).with_name('reaper_preferences.json')
VST=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Programs/Common/VST3'
def prefs():
    try:return json.loads(PREF.read_text('utf8'))
    except Exception:return {}
def quote(x):
    return '"'+re.sub(r'[\x00-\x1f"\x7f]',' ',str(x))[:110]+'"'
def fxtext(f):
    if not f:return ''
    p=Path(f)
    if p.suffix.lower()!='.rfxchain' or not p.is_file():raise ValueError('找不到效果链 '+f)
    data=p.read_text('utf-8-sig').strip()
    if data.startswith('<FXCHAIN') and data.endswith('>'):data='\n'.join(data.splitlines()[1:-1])
    depth=0;lines=[]
    for line in data.splitlines():
        t=line.strip()
        if t.startswith('<'):depth+=1
        if t=='>':depth-=1
        if depth<0 or '\0' in line:raise ValueError('无效效果链 '+f)
        if t.startswith('FXID '):line='FXID {'+str(uuid.uuid4())+'}'
        lines.append(line)
    if depth or 'BYPASS ' not in data:raise ValueError('请使用 REAPER 保存的 .RfxChain 文件')
    return '<FXCHAIN\nSHOW 0\nLASTSEL 0\nDOCKED 0\n'+'\n'.join(lines)+'\n>'
class Focus:
    def __init__(self):
        from scipy.signal import butter,sosfilt
        self.sos=butter(2,[1100,4300],fs=R,btype='bandpass',output='sos')
        self.filter=sosfilt;self.states={}
    def process(self,it,z,duck):
        if it.bus not in ('BGM','AMB') or not len(z):return z
        y,st=self.filter(self.sos,z.mean(axis=1),zi=self.states.get(it.key,np.zeros((2,2))))
        self.states[it.key]=st
        return z-(y*np.clip(duck,0,1)*(.26 if it.bus=='BGM' else .19))[:,None]
def snapshot(s):
    d=s.compile()
    if s.timing:
        d['mix']['rates']=s.timing['mix']['rates']
        d=dict(d,bounds=s.bounds,_editor_length=s.timing['_editor_length'])
    return Session(s.path,d,s.levels,d if s.timing else None,offline=True)
def export(s,dest,cfg,progress=lambda *_:None,cancel=lambda:False):
    folder=Path(dest)/time.strftime('听笺-%Y%m%d-%H%M%S-') 
    folder=folder.with_name(folder.name+uuid.uuid4().hex[:5])
    tmp=folder.with_name(folder.name+'.partial')
    fx={b:fxtext(cfg.get(b)) for b in LANES}
    tmp.mkdir()
    try:
        (tmp/'Media').mkdir()
        render(s,tmp,fx,cfg.get('focus'),progress,cancel)
        tmp.rename(folder)
        return folder/'听笺.rpp'
    except BaseException:
        shutil.rmtree(tmp,ignore_errors=True);raise
def render(s,folder,fx,focus,progress,cancel):
    clips={};peak=0;processor=Focus() if focus else None
    mute={b:s.trims.get(b,{}).get('mute',False) for b in LANES}
    s.trims={b:dict(c,mute=False) for b,c in s.trims.items()}
    def tap(it,y,sl,duck):
        a=sl.start or 0
        z=adjust(adjust(y,s.ctrl(it)),s.trims.get(it.bus))*s.levels.get(it.bus,1.)*1.36
        if processor:z=processor.process(it,z,duck)
        if not np.isfinite(z).all():raise ValueError('异常音频 '+it.name)
        if not mute[it.bus]:master[sl]+=z
        if it.key not in pieces:pieces[it.key]=np.zeros_like(master)
        pieces[it.key][sl]+=z
    p=0
    while p<s.total:
        if cancel():raise InterruptedError('已取消')
        i=s.index(p);n=min(R,s.bounds[i+1]-p)
        if n<1:raise ValueError('时间轴长度无效')
        for j in s.near(p):
            if j not in s.lines:s.read_line(j)
        for it in s.background:
            if it.at>=p+n or it.end<=p:continue
            off=s.region(it)['offset']
            for j in range((max(0,p-it.at)+off)//CHUNK,(min(p+n,it.end)-1-it.at+off)//CHUNK+1):
                if (it.key,j) not in s.beds:s.read_bed(it,j)
                s.beds.move_to_end((it.key,j))
        pieces={};master=np.zeros((n,2),'f')
        if s.mix(p,n,tap) is None:raise RuntimeError('轨道缓存不足，请减少同时间重叠的长素材')
        peak=max(peak,float(abs(master).max()))
        for key,z in pieces.items():
            it=s.items[key]
            if key not in clips:
                start=max(p,min(p+n-1,it.at))
                clips[key]=[it,start,start,'Media/%05d_%s.wav'%(len(clips)+1,it.bus)]
            _,a,end,file=clips[key]
            lo=max(a,p);hi=min(p+n,it.end) if it.bus!='VOICE' else min(p+n,s.bounds[it.i]+len(s.lines[it.i][0][it.key][0][1]))
            if hi<=lo:continue
            path=folder/file
            with (sf.SoundFile(path,'r+') if path.exists() else sf.SoundFile(path,'w',R,2,subtype='FLOAT')) as wf:
                wf.seek(end-a)
                if lo>end:wf.write(np.zeros((lo-end,2),'f'))
                wf.write(z[lo-p:hi-p])
            clips[key][2]=hi
        p+=n;progress(p,s.total)
    gain=min(1,.79/max(peak,1e-6))
    lines=['<REAPER_PROJECT 0.1 "7.0/win64" '+str(int(time.time())),'SAMPLERATE 48000 1 0','ITEMMIX 1','TIMELOCKMODE 0','TEMPO 120 4 4','ZOOM %.7f 0 0'%(max(.01,1050*R/s.total)),'MASTER_VOLUME %.10f 0 -1 -1 1'%gain]
    mark=0
    for i in range(s.n):
        for bus,k,f,o in s.seqs[i]:
            note=('主题 · '+o['主题']) if bus=='BGM' and o.get('主题') else ' / '.join(str(o[x]) for x in ('走位','听点','空间') if o.get(x)) if bus=='MIX' else ''
            if note:
                mark+=1;when=s.bounds[i]/R
                lines.append('MARKER %d %.8f %s 0 0 1 B'%(mark,when,quote(note)))
            if bus!='BGM' or not o.get('_sync') or o.get('_region') or o.get('_manual_edit'):continue
            sec,a,j=o['_sync']
            if j>=s.n or not a or a not in s.d['parts'][j]:continue
            mark+=1;when=(s.bounds[i]/R+sec)
            if s.timing and s.d['bounds'][j]!=s.bounds[j]:
                when=s.bounds[j]/R+(s.d['parts'][j].index(a)/max(1,len(s.d['parts'][j])))*(s.bounds[j+1]-s.bounds[j])/R
            lines.append('MARKER %d %.8f %s 0 0 1 B'%(mark,when,quote('配乐节点 · '+a)))
    for b,name in LANES.items():
        color=dict(VOICE=0xff99ad,EXTRA=0xc9d664,BREATH=0xaadef8,SFX=0x75bfff,AMB=0xffb57f,BGM=0x99d892)[b]
        lines.extend(['<TRACK','PEAKCOL '+str(color|0x1000000),'NAME '+quote(name),'MUTESOLO %d 0 0'%mute[b],'VOLPAN 1 0 -1 -1 1','FX 1',fx[b]])
        for it,a,end,file in sorted(clips.values(),key=lambda t:t[1]):
            if it.bus!=b or end<=a:continue
            if sf.info(folder/file).frames!=end-a:raise IOError(file)
            lines.extend(['<ITEM','POSITION %.12f'%(a/R),'LENGTH %.12f'%((end-a)/R),'LOOP 0','FADEIN 1 0 0 1 0 0 0','FADEOUT 1 0 0 1 0 0 0','NAME '+quote(it.name),'VOLPAN 1 0 1 -1','<SOURCE WAVE','FILE "'+file.replace('/','\\')+'"','>','>'])
        lines.append('>')
    lines.append('>')
    (folder/'听笺.rpp').write_text('\n'.join(lines)+'\n','utf8')
    (folder/'说明.txt').write_text(f'工程与 Media 请一起移动。24 kHz 原生浮点分片，工程 48 kHz。已印入听笺监听的声像、增益、避让、淡化和包络，独听仅供预览。主控预留峰值增益 {gain:.4f}，不含后加 FX，请复核电平。对白频段让位 {bool(focus)}。插件须另行安装。请在 REAPER 中渲染带插件的成品。','utf8')

def install_plugin(src):
    src=Path(src)
    if src.suffix.lower()!='.vst3' or src.is_symlink():raise ValueError('仅支持独立 VST3 文件或文件夹')
    VST.mkdir(parents=True,exist_ok=True)
    to=VST/src.name
    if to.exists():raise FileExistsError('已存在同名插件，请通过原安装程序更新。')
    temp=VST/uuid.uuid4().hex
    try:
        if src.is_dir():
            if any(p.is_symlink() or getattr(p.stat(follow_symlinks=False),'st_file_attributes',0)&1024 for p in src.rglob('*')):raise ValueError('插件包含链接，请用原安装器')
            shutil.copytree(src,temp)
        else:shutil.copyfile(src,temp)
        temp.rename(to)
    finally:
        if temp.is_dir():shutil.rmtree(temp)
        elif temp.exists():temp.unlink()
    return to
def dialog(ed):
    if ed.busy:return
    import tkinter as tk
    from tkinter import filedialog as fd,messagebox as mb
    from desk_ui import BG,PANEL,ACC,FG,DIM,button,label
    ed.s.player=False
    top=tk.Toplevel(ed.win);top.title('REAPER  /  工程与插件');top.transient(ed.win);top.configure(bg=BG);top.grab_set()
    cfg=prefs();busy=False;stop=threading.Event()
    def row():
        r=tk.Frame(top,bg=BG);r.pack(fill='x',padx=14,pady=4);return r
    def close():
        if busy:stop.set();status.config(text='正在取消…');return
        top.destroy();ed.win.grab_set()
    top.protocol('WM_DELETE_WINDOW',close)
    def error(e):mb.showerror('REAPER',str(e),parent=top)
    vs={}
    def field(key,title,default,ext):
        r=row();label(r,title,FG).config(width=11);v=vs[key]=tk.StringVar(top,cfg.get(key,default))
        tk.Entry(r,textvariable=v,width=51,bg=PANEL,fg=FG,relief='flat',insertbackground=FG).pack(side='left',fill='x',expand=True,ipady=6)
        def browse():
            p=Path(v.get()).parent if v.get() else Path(vs['exe'].get()).parent/'FXChains'
            a=fd.askopenfilename(parent=top,initialdir=str(p),filetypes=[(ext,'*.'+ext)])
            if a:v.set(a)
        button(r,'选择',browse);button(r,'清除',lambda:v.set(''))
    label(row(),'工程与效果链',FG,14)
    field('exe','REAPER 位置',str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'REAPER/reaper.exe'),'exe')
    label(row(),'可选 · 每轨载入已保存的 .RfxChain。只使用可信插件和效果链，效果在 REAPER 中生效。')
    for b,name in LANES.items():field(b,name,'','RfxChain')
    def plugin(bundle):
        a=fd.askdirectory(parent=top) if bundle else fd.askopenfilename(parent=top,filetypes=[('独立效果器','*.vst3')])
        if not a or not mb.askyesno('安装插件',f'确认来自可信来源？\n{a}\n将复制到当前用户 VST3 目录。REAPER 扫描时会执行插件代码。',parent=top):return
        try:install_plugin(a);mb.showinfo('安装完成','在 REAPER 偏好设置 → 插件 → VST 重新扫描，再点轨道 FX 添加。',parent=top)
        except Exception as e:error(e)
    def show():
        VST.mkdir(exist_ok=True,parents=True);os.startfile(VST)
    r=row();button(r,'安装 VST3 文件',lambda:plugin(False));button(r,'安装 VST3 文件夹',lambda:plugin(True));button(r,'打开插件目录',show)
    label(row(),'带安装器的插件请使用厂家安装程序。VST2、CLAP 和 JSFX 可在 REAPER 内管理。')
    focus=tk.BooleanVar(top,cfg.get('focus',False));auto=tk.BooleanVar(top,cfg.get('auto',False))
    r=row()
    for title,v in [('对白频段让位 · 轻压背景中频',focus),('导出后用 REAPER 打开',auto)]:
        tk.Checkbutton(r,text=title,variable=v,bg=BG,fg=FG,selectcolor=PANEL,activebackground=PANEL,activeforeground=FG).pack(side='left')
    status=label(row(),'包含当前未应用的编辑 · 复用人声与龙套 · 单独试听状态不导出',DIM)
    def save():
        d={k:v.get().strip().strip('"') for k,v in vs.items()}
        d.update(focus=focus.get(),auto=auto.get())
        PREF.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');status.config(text='设置已保存');return d
    def run():
        nonlocal busy
        if busy:return
        dest=fd.askdirectory(parent=top,title='选择存放工程的父目录，将自动新建独立文件夹')
        if not dest:return
        try:
            d=save()
            if d['auto'] and (not Path(d['exe']).is_file() or Path(d['exe']).name.lower()!='reaper.exe'):raise ValueError('请先选择 reaper.exe')
            session=snapshot(ed.s)
        except Exception as e:error(e);return
        busy=True;ed.busy=True;stop.clear();q=queue.Queue();go.config(state='disabled')
        def work():
            try:q.put(export(session,dest,d,lambda p,n:q.put(int(100*p/n)),stop.is_set))
            except Exception as e:q.put(e)
        def poll():
            nonlocal busy
            while not q.empty():
                x=q.get()
                if isinstance(x,int):status.config(text=f'正在写入分轨素材   {x}%');continue
                busy=False;ed.busy=False;go.config(state='normal')
                if isinstance(x,Exception):
                    status.config(text='导出已取消或中止')
                    if not isinstance(x,InterruptedError):error(x)
                    return
                status.config(text='工程已导出')
                try:
                    if d['auto']:subprocess.Popen([d['exe'],'-newinst',str(x)])
                    elif mb.askyesno('已导出',str(x)+'\n打开文件夹？',parent=top):os.startfile(x.parent)
                except Exception as e:error(str(x)+'\n'+str(e))
                return
            top.after(80,poll)
        threading.Thread(target=work,daemon=True).start();poll()
    r=row();go=button(r,'导出 RPP 工程',run,ACC);button(r,'保存设置',save);button(r,'关闭 / 取消导出',close)


"""Save mono input to the mixer and rebuild the current take without a speech engine."""
import os,uuid,time,shutil,threading,queue,json
from pathlib import Path
import numpy as np
import cue_sheet as cue

def append(path,d,i,dry):
    ends=d.get('dry_bounds')
    if ends is None:return
    if len(ends)!=i+1 or dry.ndim!=1:raise IOError('独立人声缓存与段落不一致')
    p=path.with_suffix('.dry')
    with p.open('r+b' if i else 'wb') as f:
        if f.seek(0,2)<ends[-1]*4:raise IOError('独立人声缓存缺失')
        f.seek(ends[-1]*4);f.write(np.asarray(dry,'f').tobytes());f.truncate()
        f.flush();os.fsync(f.fileno())
    ends.append(ends[-1]+len(dry))

def reason(j,d,tape):
    if not j or not d or not tape or not tape.times:return '请先合成带背景音的正式朗读。'
    if not d.get('mix',{}).get('events'):return '本次缓存没有配乐、环境音或音效。请先用 AI 小说或带声音标签的稿件合成。'
    if not d.get('dry_bounds'):return '旧版缓存没有独立人声。首次需重新合成带混音的稿件，之后可以反复调音。'
    if len(d['dry_bounds'])!=len(tape.times)+1 or not j.current.with_suffix('.dry').exists():return '独立人声缓存不完整，原音频已保留。'
    return ''

def build(source,d,levels,dest,progress,dry_source=None,retime=False,allow_tail=False,keep_takes=False):
    bounds=[0];times=[]
    from studio_mix import Mixer
    from spatial import Director
    plan=d['mix'];plan['config'].update(levels)
    if d.get('cast') and not keep_takes:
        import breath_cache
        breath_cache.refresh(d)
    stereo=plan.get('stereo')
    if retime and stereo and not keep_takes and d.get('times'):
        import score_cache
        score_cache.align(d,cue.LIB)
    mix=Director(plan) if stereo else Mixer(plan)
    ends=d['dry_bounds'];lines=d.get('spoken') or d['parts']
    dry_source=dry_source or source.with_suffix('.dry')
    with dry_source.open('rb') as f,dest.open('xb') as out:
        for i,(lo,hi) in enumerate(zip(ends,ends[1:])):
            x=np.fromfile(f,dtype='f',count=hi-lo)
            if len(x)!=hi-lo or not len(x):raise IOError('独立人声不完整')
            last=i+1==len(lines)
            y=mix.mix(i,x,last,cue.calm(lines[i],d['engine']!=5)[0]) if stereo else mix.mix(i,x,last)
            if retime:
                old=d['bounds'][i+1]-d['bounds'][i]
                bounds.append(bounds[-1]+len(y))
                times.append([round(t*len(y)/old) for t in d['times'][i]])
            if allow_tail and last and len(y)>d['bounds'][-1]-d['bounds'][-2]:
                # The first SFX on an otherwise dry final line creates a decay tail.
                old_end=d['bounds'][-1]
                d['bounds'][-1]=d['bounds'][-2]+len(y)
                d['times'][-1]=list(d['times'][-1])
                d['times'][-1][-1]=len(y)
                if d['pos']==old_end:d['pos']=d['bounds'][-1]
            if not retime and last and mix.repair.empty and len(y)<d['bounds'][i+1]-d['bounds'][i]:
                y=np.pad(y,[(0,d['bounds'][i+1]-d['bounds'][i]-len(y))]+[(0,0)]*(y.ndim-1))
            if (not retime and len(y)!=d['bounds'][i+1]-d['bounds'][i]) or not np.isfinite(y).all():raise IOError('混音时间轴不匹配')
            errors=[msg for msg in mix.log if msg!='按字数估算落点']
            if errors:raise IOError(errors[0])
            y.tofile(out)
            if stereo:mix.report.clear()
            progress(i+1,len(ends)-1)
        out.flush();os.fsync(out.fileno())
    if retime:
        from role_patch import relocate
        d.update(pos=relocate(d['pos'],d['bounds'],bounds),times=times,bounds=bounds)
    d['material_notice']=mix.repair.note()
    if mix.repair.changed and not mix.repair.empty:plan['events']=mix.events
    d['mixstate']=mix.snapshot()
    try:os.link(dry_source,dest.with_suffix('.dry'))
    except OSError:shutil.copyfile(dry_source,dest.with_suffix('.dry'))

def dialog(parent,j,record,tape,commit):
    from tkinter import ttk,messagebox
    import tkinter as tk
    top=tk.Toplevel(parent);top.title('重新混音 · 复用人声');top.transient(parent);top.grab_set()
    ttk.Label(top,text=f'复用 {len(tape.times)} 段人声和原素材，保留播放位置。−60 dB 为静音。',padding=14).pack()
    values={};cfg={'EXTRA':0,**record['mix']['config']};controls=[]
    for bus,title,hi in [('BGM','背景音乐',-6),('AMB','环境音',-8),('SFX','动作音效',-6),('EXTRA','龙套声相对音量',1)]:
        if bus=='EXTRA' and not record['mix'].get('extras'):continue
        v=values[bus]=tk.DoubleVar(value=cfg[bus])
        slider=tk.Scale(top,variable=v,label=f'{title}  {bus}   当前 {cfg[bus]:g} dB',from_=-60,to=hi,orient='horizontal',length=420)
        slider.pack(fill='x',padx=14);controls.append(slider)
    status=tk.StringVar(value='仅调整本次朗读。更换角色音色请另行合成人声。')
    ttk.Label(top,textvariable=status,padding=10).pack()
    bar=ttk.Frame(top,padding=10);bar.pack()
    def preset(c):
        for k,v in values.items():v.set(c.get(k,0))
    def apply():
        levels={k:v.get() for k,v in values.items()}
        for c in controls:c.configure(state='disabled')
        top.protocol('WM_DELETE_WINDOW',lambda:None)
        source=j.current
        dest=source.with_name(uuid.uuid4().hex+'.pcm')
        data=json.loads(json.dumps(record,ensure_ascii=False))
        data['id']=dest.stem
        q=queue.Queue();begin=time.perf_counter()
        def worker():
            try:
                build(source,data,levels,dest,lambda i,n:q.put(('step',f'正在重新混音  {i} / {n} 段')))
                q.put(('ok',None))
            except Exception as e:q.put(('fail',str(e)))
        def check():
            while not q.empty():
                kind,msg=q.get()
                if kind=='step':status.set(msg);continue
                if kind=='ok':
                    try:commit(dest,data,time.perf_counter()-begin)
                    except Exception as e:msg=str(e)
                if msg:
                    if j.current!=dest:
                        for path in (dest,dest.with_suffix('.dry')):
                            try:path.unlink(missing_ok=True)
                            except OSError:pass
                    messagebox.showerror('重新混音未完成',msg,parent=top)
                top.destroy();return
            top.after(60,check)
        threading.Thread(target=worker,daemon=True).start();check()
    for title,fn in [('读取声音库音量',lambda:preset(cue.settings())),('还原滑块',lambda:preset(cfg)),('取消',top.destroy),('应用混音',apply)]:
        b=ttk.Button(bar,text=title,command=fn);b.pack(side='left',padx=3);controls.append(b)
    return top


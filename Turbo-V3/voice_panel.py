"""Voice insert panel and local dry-cache handling."""
import json,time,os,queue,threading,uuid,tempfile
from pathlib import Path
import cue_sheet as cue,voice_bank as bank
from voice_fx import NAMES

def source(j,d):
    if not d.get('mix'):
        if d.get('channels',1)!=1:raise ValueError('旧成品缺少独立人声。')
        return j.current,d['bounds']
    p=j.current.with_suffix('.dry')
    if not p.is_file() or len(d.get('dry_bounds') or [])!=len(d['bounds']):
        raise ValueError('旧版混音没有独立人声。保留原成品，无法无损添加特效。')
    return p,d['dry_bounds']

def setfx(d,indices,name,amount):
    if not d.get('mix'):
        d['mix']=dict(stereo=True,config=cue.settings(),events={},voice_only=True)
        d['dry_bounds']=list(d['bounds']);d['channels']=2
    ev=d['mix']['events']
    for i in indices:
        key=str(i);items=[x for x in ev.get(key,[]) if x[0]!='VOICE']
        if name!='原声' and amount:items.append(['VOICE',name,'',{'强度':int(amount)}])
        if items:ev[key]=items
        else:ev.pop(key,None)
    d['fx_edited']=True

def panel(parent,box,j,record,tape,names,commit):
    import tkinter as tk,winsound
    from tkinter import ttk,messagebox
    import soundfile as sf,numpy as np,voice_fx,remix
    ready=bool(j and record and tape and tape.times)
    if ready:path,cuts=source(j,record)
    top=tk.Toplevel(parent);top.title('人声特效 · 缓存试听');top.transient(parent);top.grab_set()
    frame=ttk.Frame(top,padding=16);frame.pack(fill='both',expand=True)
    nameset=['原声',*NAMES];chosen='原声';strength=65
    def combo(title,items,idx):
        row=ttk.Frame(frame);row.pack(fill='x',pady=5)
        ttk.Label(row,text=title,width=11).pack(side='left')
        widget=ttk.Combobox(row,width=42,state='readonly',values=items)
        widget.current(idx);widget.pack(side='left',fill='x',expand=True)
        return widget
    if ready:
        n=len(record['times']);sp=record['spans']
        sel=box.tag_ranges('sel')
        if sel:ids=[i for i,(a,b) in enumerate(sp) if box.compare(sel[0],'<',b) and box.compare(sel[1],'>',a)]
        else:ids=[min(range(len(sp)),key=lambda i:0 if box.compare(sp[i][0],'<=','insert') and box.compare('insert','<',sp[i][1]) else abs(int(sp[i][0].split('.')[0])-int(box.index('insert').split('.')[0]))+1)]
        if not ids:ids=[0]
        roles=[bank.who(t) for t in record['spoken']] if record.get('cast') and record.get('spoken') else [0]*len(sp)
        used=sorted(set(roles));rl=record.get('names16') or ['旁白']+['']*15
        scope=combo('处理范围',[f'选中或光标所在段 · 共 {len(ids)} 段','指定角色的所有段落','全文所有段落'],0)
        person=combo('角色',[f'{i:02}  {bank.title(rl,i)}'+(' · '+names[record['cast'][i]] if record.get('cast') else '') for i in used],used.index(roles[ids[0]]))
        def targets():
            return ids if scope.current()==0 else [i for i,k in enumerate(roles) if k==used[person.current()]] if scope.current()==1 else list(range(len(sp)))
        hint=tk.StringVar()
        ttk.Label(frame,textvariable=hint,wraplength=485,foreground='#5942b0').pack(anchor='w',pady=5)
    effect=combo('人声特效',nameset,0 if ready else 1)
    scale=tk.Scale(frame,label='强度  ·  0 为原声，100 为完整效果',from_=0,to=100,length=475,orient='horizontal',highlightthickness=0)
    scale.set(strength);scale.pack(fill='x')
    if ready:
        def refresh(event=None):
            person.config(state='readonly' if scope.current()==1 else 'disabled')
            active=targets();i=active[0];ev=(record.get('mix') or {}).get('events',{})
            def getfx(k):return next(((x[1],x[3].get('强度',65)) for x in ev.get(str(k),[]) if x[0]=='VOICE'),('原声',65))
            name,amount=getfx(i)
            effect.current(nameset.index(name));scale.set(amount or 65)
            mixed=' · 当前多种效果' if len({getfx(q) for q in active})>1 else ''
            hint.set(f'共 {len(active)} 段{mixed} · 第 {i+1} 段起  '+record['parts'][i][:45])
        scope.bind('<<ComboboxSelected>>',refresh);person.bind('<<ComboboxSelected>>',refresh);refresh()
    status=tk.StringVar(value='试听使用缓存干声，应用后自动重混。选择原声可撤掉特效。' if ready else '将标签插入光标所在行之前，仅作用于下一朗读段。')
    ttk.Label(frame,textvariable=status,wraplength=490).pack(anchor='w',pady=8)
    bar=ttk.Frame(frame);bar.pack(fill='x')
    clip=Path(tempfile.gettempdir())/('tj-'+uuid.uuid4().hex+'.wav')
    def stop():
        winsound.PlaySound(None,0)
        try:clip.unlink(missing_ok=True)
        except OSError:pass
    def close():stop();top.destroy()
    def preview(raw=False):
        stop()
        try:
            i=next((k for k in targets() if k<n),None)
            if i is None:status.set('所选内容还没有人声缓存。');return
            with path.open('rb') as f:
                f.seek(4*cuts[i]);x=np.fromfile(f,'f',count=min(12*24000,cuts[i+1]-cuts[i]))
            extra=None
            if effect.get()=='万人齐声' and not raw:
                import chorus
                line=cue.calm((record.get('spoken') or record['parts'])[i],False)[0]
                data=(record.get('mix') or {}).get('choir',{}).get(chorus.key(line))
                if data:extra=chorus.decode(data,cuts[i+1]-cuts[i])[:len(x)]
            y=voice_fx.process(x,'原声' if raw else effect.get(),scale.get(),extra)
            sf.write(clip,y,24000)
            winsound.PlaySound(str(clip),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
            status.set(f'正在试听第 {i+1} 段 · '+('原声' if raw else effect.get())+' · 最长 12 秒')
        except Exception as e:messagebox.showerror('试听失败',str(e),parent=top)
    def apply():
        name=effect.get();amount=scale.get()
        if not ready:
            if name=='原声' or amount==0:status.set('请选一种特效和非零强度。');return
            box.insert('insert linestart',f'[VOICE:{name}|强度={amount}]\n')
            close();return
        stop()
        src=j.current;dest=src.with_name(uuid.uuid4().hex+'.pcm')
        data=json.loads(json.dumps(record,ensure_ascii=False));data['id']=dest.stem
        active=targets()
        if not any(i<n for i in active):status.set('所选段落还没合成。');return
        setfx(data,active,name,amount)
        for child in [scope,person,effect,scale,*bar.winfo_children()]:child.configure(state='disabled')
        top.protocol('WM_DELETE_WINDOW',lambda:None)
        begin=time.perf_counter();q=queue.Queue()
        def run():
            try:
                remix.build(src,data,{},dest,lambda i,total:q.put(('step',f'正在处理 {i} / {total} 段')),dry_source=path)
                q.put(('ok',None))
            except Exception as ex:q.put(('error',str(ex)))
        def check():
            while not q.empty():
                kind,msg=q.get()
                if kind=='step':status.set(msg);continue
                if kind=='ok':
                    try:commit(dest,data,time.perf_counter()-begin)
                    except Exception as ex:msg=str(ex)
                if msg:
                    if j.current!=dest:
                        from role_patch import discard
                        discard(dest)
                    messagebox.showerror('特效处理未完成',msg,parent=top)
                close();return
            top.after(75,check)
        threading.Thread(target=run,daemon=True).start();check()
    if ready:
        for label,fn in [('试听原声',lambda:preview(True)),('试听特效',preview),('停止',stop)]:
            ttk.Button(bar,text=label,command=fn,width=9).pack(side='left',padx=2)
    ttk.Button(bar,text='应用并重混' if ready else '插入标签',command=apply).pack(side='right',padx=4)
    ttk.Button(bar,text='取消',command=close,width=7).pack(side='right')
    top.protocol('WM_DELETE_WINDOW',close)
    return top


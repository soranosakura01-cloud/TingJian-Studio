"""Independent, linear post-fader levels. A playback block sees one immutable snapshot."""
import json,os,uuid
from breath_volume import level,load as old_level,kind
LABELS={'BGM':'BGM 配乐','AMB':'环境音','SFX':'普通音效','EXTRA':'龙套音','BREATH':'角色气声'}
def load(root):
    values=dict.fromkeys(LABELS,100)
    values['BREATH']=old_level(root)
    try:data=json.loads((root/'mix_levels.json').read_text('utf8'))
    except (OSError,ValueError):return values
    if isinstance(data,dict):
        for key in values:
            try:values[key]=level(data[key])
            except (KeyError,TypeError,ValueError,OverflowError):pass
    return values
def store(root,values):
    tmp=root/(uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps({k:level(values[k]) for k in LABELS}),'utf8')
        os.replace(tmp,root/'mix_levels.json')
    finally:tmp.unlink(missing_ok=True)
def current(tape):
    return getattr(tape,'mix_levels',None) or {'BREATH':getattr(tape,'breath_gain',1.)}
def bus_for(bus,slot):
    return 'BREATH' if bus=='SFX' and kind(slot) else bus
def available(plan,count=None):
    if not plan or not plan.get('stereo') or plan.get('voice_only'):return set()
    return {bus_for(b,k) for i,seq in plan['events'].items() if count is None or int(i)<count
            for b,k,f,opt in seq if b=='EXTRA' or (b in ('BGM','AMB','SFX') and f)}
def ramps(old,new,n):
    import numpy as np
    return {k:np.linspace(old.get(k,1.),new.get(k,1.),n,dtype='f')[:,None]
            for k in LABELS if old.get(k,1.)!=new.get(k,1.)}

def panel(parent,variables,labels,nsfw):
    import tkinter as tk
    from tkinter import ttk
    win=tk.Toplevel(parent);win.title('实时音量');win.transient(parent)
    win.resizable(True,False)
    main=ttk.Frame(win,padding=18);main.pack(fill='both',expand=True)
    main.columnconfigure(1,weight=1)
    ttk.Label(main,text='实时音量',font=('Microsoft YaHei UI',14,'bold')).grid(row=0,column=0,columnspan=5,sticky='w')
    ttk.Label(main,text='100% 为原混音。调整后自动保存，导出 MP3 时沿用。').grid(row=1,column=0,columnspan=5,sticky='w',pady=(3,14))
    locked=[]
    for j,(key,label) in enumerate(LABELS.items(),2):
        var=variables[key]
        ttk.Label(main,text=label,width=11).grid(row=j,column=0,sticky='w')
        bar=ttk.Scale(main,from_=0,to=400,length=240,variable=var)
        bar.grid(row=j,column=1,sticky='ew',padx=(0,8),pady=10)
        ttk.Label(main,textvariable=labels[key],width=6,anchor='e').grid(row=j,column=2,padx=(0,10))
        controls=[bar]
        for col,(caption,num) in enumerate([('静音',0),('原音量',100),('2×',200)],3):
            btn=ttk.Button(main,text=caption,width=7,command=lambda v=var,x=num:v.set(x))
            btn.grid(row=j,column=col,padx=2);controls.append(btn)
        if key=='BREATH':locked=controls
    def sync(*args):
        for c in locked:c.configure(state='normal' if nsfw.get() else 'disabled')
    sync();trace=nsfw.trace_add('write',sync)
    win.bind('<Destroy>',lambda e:nsfw.trace_remove('write',trace) if e.widget is win else None)
    ttk.Separator(main).grid(row=7,column=0,columnspan=6,sticky='ew',pady=10)
    ttk.Label(main,text='主角对白和旁白保持原音量。').grid(row=8,column=0,columnspan=3,sticky='w')
    ttk.Button(main,text='全部恢复 100%',command=lambda:[v.set(100) for v in variables.values()]).grid(row=8,column=3,columnspan=2,sticky='ew')
    ttk.Button(main,text='完成',width=7,command=win.destroy).grid(row=8,column=5)
    win.bind('<Escape>',lambda _:win.destroy())
    return win


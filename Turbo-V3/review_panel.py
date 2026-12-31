"""The modal is opened only for unresolved roles. Closing it never starts a worker."""
from tkinter import ttk, messagebox
import winsound
import cast_plan as cp
import tkinter as tk
import cast_audit as audit
def confirm(parent,rows,voices):
    pending=[r for r in rows if r['why']]
    if not pending:return True
    win=tk.Toplevel(parent);win.title('渲染前 · 角色复核');win.transient(parent)
    win.geometry(f'{min(865,parent.winfo_screenwidth()-55)}x{min(670,parent.winfo_screenheight()-90)}')
    answer=[];fields=[]
    import age_cast as ac
    ids=[i for i in range(len(voices)) if ac.active_voice(i)==i]
    def value(box):return ids[box.current()]
    exceptions={}
    def check(r,a,b):
        if not r['i'] or exceptions[r['i']].get():return ''
        if a.get() not in audit.POOLS:return '请选择年龄和性别'
        if value(b) not in audit.POOLS[a.get()] or (r.get('expected') and r['expected']!=audit.gender(value(b))):return '音色与人物信息不符'
        return ''
    def blocked():
        return any(not ok.get() or check(r,a,b) for r,a,b,ok in fields)
    prev=parent.grab_current()
    ttk.Label(win,text=f'检查了 {len(rows)} 项    ·    请复核 {len(pending)} 项',font=('Microsoft YaHei UI',13,'bold'),padding=(16,10)).pack(anchor='w')
    ttk.Label(win,text='默认全部勾选。可试听或更换音色，核对无误后直接点「确认并继续」。取消「允许反串或保留未定」可恢复该角色的严格检查。',padding=(16,3),wraplength=760).pack(anchor='w')
    bar=ttk.Frame(win,padding=12);bar.pack(side='bottom',fill='x')
    wrap=ttk.Frame(win);wrap.pack(fill='both',expand=True)
    canvas=tk.Canvas(wrap,bg='#f5f4fa',highlightthickness=0)
    sb=ttk.Scrollbar(wrap,command=canvas.yview)
    canvas.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');canvas.pack(fill='both',expand=True)
    content=ttk.Frame(canvas);handle=canvas.create_window(0,0,window=content,anchor='nw')
    content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(handle,width=e.width))
    win.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
    state=tk.StringVar(win)
    ttk.Label(bar,textvariable=state).pack(side='left')
    playing=False
    def stop_preview():
        nonlocal playing
        if playing:
            winsound.PlaySound(None,0)
            playing=False
    def preview(n):
        nonlocal playing
        try:
            stop_preview()
            ref=cp.ROOT/(f'{n}-demo.wav' if 36<=n<=39 else f'{n}.wav')
            if not ref.is_file():ref=cp.ROOT/f'{n}.wav'
            if not ref.is_file():raise FileNotFoundError(f'缺少音色样音 {ref.name}')
            winsound.PlaySound(str(ref),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
            playing=True
        except Exception as ex:messagebox.showerror('试听失败',str(ex),parent=win)
    win.bind('<Destroy>',lambda e:stop_preview() if e.widget is win else None,add='+')
    ttk.Button(bar,text='停止试听',command=stop_preview).pack(side='left',padx=10)
    def finish():
        if blocked():return
        for r,age,voice,ok in fields:
            r.update(kind=age.get(),voice=value(voice))
        answer.append(True);win.destroy()
    submit=ttk.Button(bar,text='确认并继续',command=finish,state='disabled');submit.pack(side='right')
    ttk.Button(bar,text='取消渲染',command=win.destroy).pack(side='right',padx=12)
    def summary():
        n=sum(not flag.get() for _,_,_,flag in fields)
        state.set(f'还有 {n} 项待确认' if n else '已全部勾选，可直接继续')
        bad=next((check(r,a,b) for r,a,b,_ in fields if check(r,a,b)),'')
        if bad:state.set(bad)
        submit.configure(state='disabled' if blocked() else 'normal')

    choices=[f'{j:02}  {("男" if audit.gender(j)==1 else "女")} · {title}' for j,title in enumerate(voices)]
    for r in pending:
        frame=ttk.Frame(content,padding=10);frame.pack(fill='x',padx=5,pady=3)
        ttk.Label(frame,text=f'{r["i"]:02}  {r["label"]}  ·  '+r['why'],foreground='#9b4618',wraplength=770).pack(anchor='w')
        if r['example']:ttk.Label(frame,text=r['example'],foreground='#55546a',wraplength=770).pack(anchor='w',pady=4)
        f=ttk.Frame(frame);f.pack(fill='x')
        age=ttk.Combobox(f,width=11,state='readonly',values=['未定',*audit.POOLS]);age.set(r['kind']);age.pack(side='left')
        voice=ttk.Combobox(f,width=31,state='readonly',values=[choices[j] for j in ids]);voice.current(ids.index(ac.active_voice(r['voice'])));voice.pack(side='left',padx=8)
        ok=tk.BooleanVar(win,True);fields.append((r,age,voice,ok))
        if r['i']==0:age.config(state='disabled');voice.config(state='disabled')
        exceptions[r["i"]]=tk.BooleanVar(win,True)
        def update(e,a=age,b=voice):
            stop_preview()
            if e.widget is a and a.get() in audit.POOLS and value(b) not in audit.POOLS[a.get()]:
                b.current(ids.index(audit.POOLS[a.get()][0]))
            summary()
        for widget in (age,voice):
            widget.bind('<<ComboboxSelected>>',update);widget.bind('<MouseWheel>',lambda e:'break')
        ttk.Button(f,text='试听',width=6,command=lambda b=voice:preview(value(b))).pack(side='left')
        ttk.Checkbutton(f,text='确认本项',variable=ok,command=summary).pack(side='left',padx=4)
        if r['i']:ttk.Checkbutton(frame,text='仅此角色允许反串或保留未定',variable=exceptions[r['i']],command=summary).pack(anchor='w')
    corrected=[r for r in rows if r['changed'] and not r['why']]
    for r in corrected:
        row=ttk.Frame(content);row.pack(fill='x')
        ttk.Button(row,text='试听',width=6,command=lambda n=ac.active_voice(r['voice']):preview(n)).pack(side='left',padx=8)
        ttk.Label(row,text=f'已自动修正   {r["i"]:02} {r["label"]} · {r["kind"]} · {choices[r["voice"]]}',foreground='#16704c',padding=5).pack(anchor='w')
    summary();win.grab_set();parent.wait_window(win)
    if prev and prev.winfo_exists():prev.grab_set()
    return bool(answer)


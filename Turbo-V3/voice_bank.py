import re,json,age_cast as ac
from pathlib import Path
import cast_plan as cp
DEFAULT=(6,12,0,14,7,18,5,17,10,23,29,22,28,20,3,24)
MEN=list(range(12,28))+[32,34,36,37,48,49,50,51];WOMEN=list(range(12))+list(range(28,32))+[33,35]+list(range(38,48))
import new_voices
GROUPS=[list(new_voices.TEXT)+list(range(79)) for _ in range(16)]
MORE=["川野 · 开朗","青禾 · 亲和","松伯 · 苍老","闻远 · 书生","凛冬 · 冷峻","江临 · 新闻","阿澄 · 少年","岳峰 · 威严","阿满 · 幽默","景行 · 沉静","云深 · 夜话","陆阳 · 果断","兰姨 · 长辈","清霜 · 冷静","明姝 · 大气","芽芽 · 轻盈"]
MORE+=['小树 · 男童风格','果果 · 女童风格','小舟 · 男童风格','豆豆 · 女童风格']
MORE+=['槐翁 · 苍老沙哑','鹤伯 · 年迈温和']
MORE+=['桂婆婆 · 慈祥微颤', '秋姥姥 · 沧桑低哑', '朝柚 · 元气领队', '书音 · 文静学姐', '飞羽 · 假小子', '雾凛 · 清冷剑士', '莓果 · 俏皮傲娇', '棉月 · 软萌治愈', '星澜 · 飒爽女侠', '绫灯 · 慵懒神秘', '大石 · 憨厚朴实', '阿福 · 老实温吞', '铁岩 · 粗犷豪迈', '山魁 · 沙哑重低']
MORE+=['豆丁 · 活泼顽皮', '小栎 · 认真乖巧', '果芽 · 天真好奇', '团团 · 软糯安静', '阿岚 · 热血少年', '景初 · 腼腆书生', '凌野 · 叛逆不羁', '洛川 · 冷静少年', '桃枝 · 俏皮机灵', '白露 · 清冷优雅', '小葵 · 大方爽快', '阿绫 · 胆怯细柔', '伯安 · 市井掌柜', '铁杉 · 沙场骑士', '阿洛 · 吟游诗人', '衡叔 · 粗粝船夫', '修远 · 温厚医者', '墨衡 · 阴郁谋士', '栀娘 · 爽朗店主', '茵茵 · 甜美花商', '青黛 · 严谨女官', '林姨 · 朴实邻居', '银霜 · 冷艳法师', '晚棠 · 温柔母亲', '柏翁 · 爽朗老兵', '松岩 · 迟缓老匠', '梅婶 · 健谈长辈', '兰婆 · 低缓慈和']
MEN+=[52, 53, 56, 57, 58, 59, 64, 65, 66, 67, 68, 69, 76, 77]
WOMEN+=[54, 55, 60, 61, 62, 63, 70, 71, 72, 73, 74, 75, 78]
MORE+=list(new_voices.LABELS.values())
MEN+=new_voices.POOLS['成年男']
WOMEN+=[n for n in new_voices.TEXT if n not in MEN]
def who(line):
    m=re.match(r'<\|speaker:(\d+)\|>',line)
    if not m or int(m[1])>15:raise ValueError('无效角色编号')
    return int(m[1])
def read(path):
    data=json.loads(Path(path).read_text('utf-8-sig'))
    names=data['names'];voices=data.get('voices',list(DEFAULT))
    if not isinstance(names,list) or len(names)>16 or not all(isinstance(n,str) and len(n)<=50 for n in names):raise ValueError('人物表 names 应为不超过 16 个名字的数组')
    if isinstance(voices,list):voices=[ac.active_voice(v) for v in voices]
    if not isinstance(voices,list) or len(voices)!=16 or not all(type(n)==int and n in g for n,g in zip(voices,GROUPS)):raise ValueError('人物表 voices 应为 16 个有效音色编号')
    return names+['']*(16-len(names)),voices
def read_all(path):
    ns,vs=read(path)
    d=json.loads(Path(path).read_text('utf-8-sig'))
    ages=d.get('ages',['未定']*16)
    if not isinstance(ages,list) or len(ages)!=16 or any(x not in ('未定',*ac.POOLS) for x in ages):ages=['未定']*16
    locks=d.get('locks',[False]*16)
    if not isinstance(locks,list) or len(locks)!=16 or any(type(x)!=bool for x in locks):raise ValueError('locks 应为 16 个布尔值')
    import voice_guard
    voice_guard.fix(ns,vs,ages,locks)
    return ns,vs,ages,locks
def save(path,names,voices,ages=None,locks=None):
    Path(path).write_text(json.dumps(dict(names=names,voices=[ac.active_voice(v) for v in voices],ages=ages or ['未定']*16,locks=locks or [False]*16),ensure_ascii=False,indent=2),'utf8')
def resolve(decisions,labels,voices):
    # Preserve assigned names across chapters. Only assign new slots to identifiable speakers.
    rows=[];overflow=set()
    for lo,hi,gender,fx,name,uncertain,*age in decisions:
        slot=gender
        if name and name not in ('他','她','你','我','男','女','未知','旁白','某人','不明','无','路人','说话人','男人','女人','男声','女声'):
            found=next((i for i,n in enumerate(labels) if i and name in [x.strip() for x in re.split('[、,，/]',n)]),None)
            if found:slot=found
            elif gender in (1,2):
                order=list(range(gender,16,2))+list(range(3,16))
                free=next((i for i in order if not labels[i]),None)
                if free:
                    slot=free;labels[slot]=name
                    pool=MEN if gender==1 else WOMEN
                    if voices[slot] not in pool and slot>=3:
                        voices[slot]=next((v for v in pool if v not in voices),pool[0])
                else:overflow.add(name)
        rows.append((lo,hi,slot,fx,name,uncertain and not slot,ac.tag(age[0],gender) if age and slot and name not in overflow else '未定',age[1] if len(age)>1 else '未知',age[2] if len(age)>2 else '',age[3] if len(age)>3 else 1.,gender))
    return rows,overflow
def title(labels,i):
    return labels[i] or (['旁白','男声','女声'][i] if i<3 else f'角色 {i}')
def editor(parent,labels,voices,names,on_commit,ages=None,locks=None,rendered=None,on_replace=None,allow_breath=False):
    import tkinter as tk,winsound
    from tkinter import ttk,messagebox,filedialog
    top=tk.Toplevel(parent);top.title('角色音色对照 · 16 个位置 / 101 种预设');top.transient(parent)
    top.configure(bg='#f5f4fa')
    top.geometry(f'{min(1050,parent.winfo_screenwidth()-50)}x{min(720,parent.winfo_screenheight()-110)}')
    tk.Label(top,text='同书按姓名记忆，别名用 / 分隔。手选自动锁定。「局部换声」仅重录改动的对白，气声同步切换。'+('右键「试听」可听气声。' if allow_breath else ''),bg='#f5f4fa',fg='#493b7b',pady=10).pack()
    foot=ttk.Frame(top);foot.pack(side='bottom',fill='x',pady=8)
    def library():
        import os
        try:os.startfile(str(Path.home()/'Downloads'/'听笺V3-角色音素材'/'情绪试听.html'))
        except OSError as exc:messagebox.showerror('找不到情绪试听库',str(exc),parent=top)
    ttk.Button(foot,text='情绪试听库',command=library).pack(side='left',padx=3)
    sc=ttk.Scrollbar(top);sc.pack(side='right',fill='y')
    canvas=tk.Canvas(top,highlightthickness=0,yscrollcommand=sc.set);canvas.pack(fill='both',expand=True)
    sc.config(command=canvas.yview)
    table=ttk.Frame(canvas);window=canvas.create_window(0,0,anchor='nw',window=table)
    canvas.bind('<Configure>',lambda ev:canvas.itemconfigure(window,width=ev.width))
    table.bind('<Configure>',lambda ev:canvas.configure(scrollregion=canvas.bbox('all')))
    top.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
    fields=[];boxes=[];tags=[];manual=[tk.BooleanVar(value=x) for x in (locks or [False]*16)]
    def selected(i):
        kind=tags[i].get()
        if kind in ac.POOLS:
            boxes[i].current(GROUPS[i].index(ac.POOLS[kind][0]))
            manual[i].set(True)
        else:manual[i].set(False)
    def userpick(i):
        manual[i].set(True)
    def agevals():return [e.get() for e in tags]
    def choices():return [g[c.current()] for g,c in zip(GROUPS,boxes)]
    def named():return [e.get().strip() for e in fields]
    def demo(i):
        try:
            n=choices()[i]
            ref=cp.ROOT/(f'{n}-demo.wav' if n in (36,37,38,39) else f'{n}.wav')
            if not ref.is_file():ref=cp.ROOT/f'{n}.wav'
            if not ref.is_file():raise ValueError(f'请配置授权参考音 {ref}')
            winsound.PlaySound(str(ref),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        except Exception as ex:messagebox.showerror('试听失败',str(ex),parent=top)
    def breath_menu(e,i):
        if not allow_breath or not i:return
        import breath_cache as bc,cue_sheet as cue
        n=choices()[i];age=agevals()[i]
        if hasattr(top,'breath_menu'):top.breath_menu.destroy()
        menu=top.breath_menu=tk.Menu(top,tearoff=False)
        if age not in ('成年男','成年女','老年男','老年女') or n not in bc.audit.POOLS[age]:
            menu.add_command(label='请先确认成年或老年声龄与音色',state='disabled')
        else:
            sex='女' if bc.audit.gender(n)==2 else '男'
            menu.add_command(label=names[n],state='disabled');menu.add_separator()
            for kind in bc.KINDS:
                files=bc.cached(cue.LIB,'NSFW/'+sex+'声·'+kind,n,kind)
                def play(key=kind,options=files):
                    import random
                    path=cue.folder('SFX','NSFW/'+sex+'声·'+key)/random.choice(options)
                    try:winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
                    except Exception as ex:messagebox.showerror('气声试听失败',str(ex),parent=top)
                menu.add_command(label=f'{kind}  ·  {len(files)} 条',command=play,state='normal' if files else 'disabled')
        try:menu.tk_popup(e.x_root,e.y_root)
        finally:menu.grab_release()
    for i,t in enumerate(['编号','人物名 / 别名','年龄标签','下次合成音色','锁定','','缓存中的音色']):
        ttk.Label(table,text=t).grid(row=0,column=i,pady=5)
    table.columnconfigure(1,weight=1);table.columnconfigure(3,weight=2)
    for i,g in enumerate(GROUPS):
        ttk.Label(table,text=f'{i:02} '+({0:'旁白'}.get(i,''))).grid(row=i+1,column=0,padx=10,pady=5)
        old=rendered.get(i,'—') if rendered else '—'
        ttk.Label(table,text=old,foreground='#5942b0').grid(row=i+1,column=6,padx=5)
        entry=ttk.Entry(table,width=12);entry.grid(row=i+1,column=1,sticky='ew',padx=5);fields.append(entry)
        box=ttk.Combobox(table,width=20,state='readonly',values=[('男  ' if k in MEN else '女  ')+names[k] for k in g])
        vals=['未定']+[k for k,pool in ac.POOLS.items() if pool[0] in g]
        agebox=ttk.Combobox(table,width=8,state='readonly' if i else 'disabled',values=vals)
        agebox.grid(row=i+1,column=2,padx=4)
        agebox.bind('<<ComboboxSelected>>',lambda ev,i=i:selected(i))
        agebox.bind('<MouseWheel>',lambda e:'break')
        tags.append(agebox)
        box.bind('<<ComboboxSelected>>',lambda ev,i=i:userpick(i))
        box.grid(row=i+1,column=3,sticky='ew',padx=5);boxes.append(box)
        box.bind('<MouseWheel>',lambda e:'break')
        ttk.Checkbutton(table,variable=manual[i]).grid(row=i+1,column=4,padx=3)
        audition=ttk.Button(table,text='试听',width=6,command=lambda i=i:demo(i))
        audition.grid(row=i+1,column=5,padx=8)
        if allow_breath and i:audition.bind('<Button-3>',lambda e,i=i:breath_menu(e,i))
    def setall(ns,vs,ts=None,ls=None):
        for var,x in zip(manual,ls or [False]*16):var.set(x)
        for i,t in enumerate(tags):
            t.set(ts[i] if ts and ts[i] in t.cget('values') else '未定')
        for i,(field,box) in enumerate(zip(fields,boxes)):
            field.delete(0,'end');field.insert(0,ns[i]);box.current(GROUPS[i].index(ac.active_voice(vs[i])))
    setall(labels,voices,ages,locks)
    def close():
        winsound.PlaySound(None,0);top.destroy()
    def apply(replace=False):
        ns=named()
        entries=[n for i,s in enumerate(ns) if i for n in re.split('[、,，/]',s) if n]
        if len(set(entries))<len(entries) or any(len(n)>50 for n in ns):
            messagebox.showerror('请检查人物名','人物名或别名不能重复，每栏最多 50 字。',parent=top);return
        args=(ns,choices(),agevals(),[m.get() for m in manual])
        if replace:
            if not on_replace(*args):return
        else:on_commit(*args)
        close()
    def fileop(write):
        path=(filedialog.asksaveasfilename if write else filedialog.askopenfilename)(parent=top,defaultextension='.json',filetypes=[('角色表','*.json')])
        if not path:return
        try:
            if write:save(path,named(),choices(),agevals(),[m.get() for m in manual])
            else:setall(*read_all(path))
        except Exception as ex:messagebox.showerror('角色表',str(ex),parent=top)
    def unify():
        from tkinter import simpledialog
        i=simpledialog.askinteger('同类同声','以哪个角色编号为准？相同年龄标签的现有角色将使用该音色。',parent=top,minvalue=1,maxvalue=15)
        if i is None:return
        age=tags[i].get();v=choices()[i]
        if age=='未定':messagebox.showinfo('同类同声','请先选择年龄标签。',parent=top);return
        for j,t in enumerate(tags):
            if t.get()==age and v in GROUPS[j]:
                boxes[j].current(GROUPS[j].index(v));manual[j].set(True)
    ttk.Button(foot,text='同类同声',command=unify).pack(side='right',padx=4)
    for title,fn in [('导入角色表',lambda:fileop(False)),('保存角色表',lambda:fileop(True)),('重置',lambda:setall(['旁白']+['']*15,DEFAULT))]:
        ttk.Button(foot,text=title,command=fn).pack(side='left',padx=4)
    if on_replace:
        ttk.Button(foot,text='局部换声并重混',command=lambda:apply(True)).pack(side='right',padx=5)
    ttk.Button(foot,text='应用',command=apply).pack(side='right',padx=8)
    ttk.Button(foot,text='取消',command=close).pack(side='right')
    top.protocol('WM_DELETE_WINDOW',close);top.grab_set()


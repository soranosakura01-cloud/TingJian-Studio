import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import os,shutil,threading,queue,tempfile
from pathlib import Path
import cue_sheet as cue
def copy_batch(items,dest):
    good=skip=0;errors=[]
    for src in map(Path,items):
        if src.suffix.lower() not in cue.EXT or not src.is_file():skip+=1;continue
        target=dest/src.name
        if target.exists():skip+=1;continue
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=dest,suffix='.part',delete=False) as stream:
                tmp=Path(stream.name)
                with src.open('rb') as rd:shutil.copyfileobj(rd,stream,1024*1024)
            tmp.rename(target);good+=1
        except OSError as ex:errors.append(str(ex))
        finally:
            if tmp:tmp.unlink(missing_ok=True)
    return good,skip,errors
def show(parent,box):
    cue.init()
    w=tk.Toplevel(parent);w.title('听笺 · 声音库与混音')
    w.geometry(f'{min(1100,w.winfo_screenwidth()-60)}x{min(735,w.winfo_screenheight()-120)}')
    w.minsize(740,500);w.configure(bg='#f5f4fa')
    def row(p=w):
        fr=ttk.Frame(p);fr.pack(fill='x',padx=12,pady=5);return fr
    def button(fr,label,fn):
        bt=ttk.Button(fr,text=label,command=fn);bt.pack(side='left',padx=3);return bt
    h=row();ttk.Label(h,text='声音库',font=('Microsoft YaHei UI',16,'bold')).pack(side='left',padx=10)
    cfg=cue.settings();enable=tk.BooleanVar(value=bool(cfg['enabled']))
    ttk.Checkbutton(h,text='合成时混音',variable=enable).pack(side='left',padx=14)
    button(h,'打开素材根目录',lambda:os.startfile(cue.LIB))
    button(h,'刷新',lambda:refresh(True))
    status=tk.StringVar(value='自动同步文件夹 · Ctrl / Shift 多选 · Ctrl+A 全选当前槽 · Delete 移入回收站')
    ttk.Label(w,textvariable=status,foreground='#514086',wraplength=950).pack(side='bottom',anchor='w',padx=16,pady=6)
    def tips():
        helpwin=tk.Toplevel(w);helpwin.title('立体声导演 · 标签示例')
        helpwin.geometry('670x535')
        area=tk.Text(helpwin,wrap='word',padx=20,pady=16,font=('Microsoft YaHei UI',11),spacing3=5)
        area.pack(fill='both',expand=True)
        area.insert('1.0','''在「合成时混音」开启时使用。选中示例可复制，标签独占一行，紧贴下一句。可在声音库选空间、距离和混响，点击「标注到正文」。场景持续到下次换场，距离与混响只影响这一句。
[MIX:立体声|空间=山洞|距离=远|混响=90]
空间选自动时跟随环境音，干声关闭反射。

换场提前秒控制新合成的片头和环境切换，0 关闭。手写留白优先，纯换曲不延迟。旧缓存重混保持原时长。\n片头留出 1.2 秒。配乐从起点开始，按指定范围循环。
[MIX:立体声|留白=1.2]
[BGM:古代/平静日常|起点=2|终点=42|淡化=1.5]

动作跟着原文中的词走。声像从左向右扫过，0 为居中。
[SFX:刀锋破空|锚=挥剑|偏移=-0.1|声像=-70>70]
<|speaker:0|>她挥剑斩向身后的黑影。

战斗按动作锚点分层，前景近，后景柔和并随空间产生反射。普通交手不用停乐。
[SFX:轻剑快切|锚=挥剑|景别=前景|偏移=-0.12|声像=-40>36|增益=-6]
[SFX:并刃架招|锚=架住|景别=中景|增益=-5]
[SFX:远处兵刃|锚=远处|景别=后景|增益=-10]
大招按元素选一种蓄势。只有真实释放才加破势爆发，已被打断则用蓄力中断。
[SFX:雷能蓄势|锚=汇聚|景别=中景|增益=-8]
[SFX:破势爆发|锚=轰出|景别=前景|增益=-5]

自动选战斗高潮，连续交替七次。相邻两击左右换位。
[BGM:古代/热血战斗|段=高潮]
[SFX:刀剑碰撞|连击=7|间隔=0.42|交替=格挡|声像=-40|时长=0.8]

先淡出，再静默 0.32 秒，爆炸声领先下一句约 1.75 秒。
[MIX:立体声|留白=2.16|静默=0.32]
[SFX:爆炸|偏移=-1.75|增益=4]

有高级参数即整篇启用双声道。声像范围 -100 到 100。锚点必须在下一段恰好出现一次。负偏移受留白限制。新稿用「开始朗读」，旧存档续听保留原声。''')
        area.configure(state='disabled')
    button(h,'导演标签',tips)


    opt=row();levels={}
    def save():
        out={'enabled':bool(enable.get()),**{k:v.get() for k,v in levels.items()}}
        tmp=cue.SETTINGS.with_suffix('.tmp');tmp.write_text(cue.json.dumps(out),'utf8');tmp.replace(cue.SETTINGS)
        status.set('混音设置已保存，下次新合成时使用。续听仍使用原配音和原混音。')
    for k,title,lo,hi,step in [('BGM','音乐 dB',-60,-6,1),('AMB','环境 dB',-60,-8,1),('SFX','音效 dB',-60,-6,1),('duck','避让 dB',0,18,1),('fade','换曲秒数',.5,6,.5),('scene_lead','换场提前秒',0,3,.25)]:
        levels[k]=tk.DoubleVar(value=cfg[k])
        tk.Scale(opt,label=title,variable=levels[k],from_=lo,to=hi,resolution=step,orient='horizontal',length=106,highlightthickness=0,font=('Microsoft YaHei UI',9)).pack(side='left',expand=True,fill='x')
    button(opt,'保存设置',save)
    # Update the existing direction on this turn instead of stacking MIX headers.
    spacebar=row()
    ttk.Label(spacebar,text='场景空间').pack(side='left')
    place=ttk.Combobox(spacebar,values=['自动',*cue.ROOMS],state='readonly',width=9)
    place.current(0);place.pack(side='left',padx=6)
    ttk.Label(spacebar,text='本句距离').pack(side='left')
    distance=ttk.Combobox(spacebar,values=cue.DISTANCES,state='readonly',width=7)
    distance.set('正常');distance.pack(side='left',padx=6)
    ttk.Label(spacebar,text='本句混响 %').pack(side='left')
    amount=tk.StringVar(value='100')
    ttk.Spinbox(spacebar,textvariable=amount,from_=0,to=150,increment=10,width=4).pack(side='left',padx=6)
    def stage(copy=False):
        import re
        try:
            pct=int(amount.get())
            if not 0<=pct<=150:raise ValueError()
        except ValueError:
            status.set('混响强度请填写 0 到 150 的整数');return
        line=int(box.index('insert').split('.')[0])
        def read(j):return box.get(f'{j}.0',f'{j}.end').strip()
        total=int(box.index('end-1c').split('.')[0])
        while line<total and (not read(line) or cue.CUE.fullmatch(read(line))):line+=1
        mixer=None
        for j in range(line,0,-1):
            value=read(j)
            if value.startswith('[MIX:') or value.startswith('[MIX：'):
                mixer=j;break
            if j<line and value and not cue.CUE.fullmatch(value):break
        keep=[]
        if mixer and not copy:
            current=read(mixer)
            if not cue.CUE.fullmatch(current):
                status.set('当前行含多个标签，请先将它们拆开。');return
            keep=[p for p in current[1:-1].split('|')[1:] if p.split('=')[0] not in ('空间','距离','混响')]
        tag='[MIX:立体声|'+'|'.join(keep+['空间='+place.get(),'距离='+distance.get(),'混响='+str(pct)])+']'
        if copy:w.clipboard_clear();w.clipboard_append(tag);status.set('已复制 '+tag);return
        if mixer:box.replace(f'{mixer}.0',f'{mixer}.end',tag)
        else:box.insert(f'{line}.0',tag+'\n')
        status.set('已标注 '+place.get()+'，空间延续到下次切换，距离与混响只影响这一句。新合成生效。')
    button(spacebar,'标注到正文',stage)
    button(spacebar,'复制',lambda:stage(True))


    nav=row();query=tk.StringVar()
    categories=['全部','BGM 配乐','AMB 环境','现代','古代','西方幻想','通用旧版']+list(dict.fromkeys(g for (b,n),g in cue.SLOTS.items() if b=='SFX'))
    cat=ttk.Combobox(nav,values=categories,width=16,state='readonly');cat.current(0);cat.pack(side='left')
    ttk.Label(nav,text='   搜索槽位 / 文件名  ').pack(side='left')
    entry=ttk.Entry(nav,textvariable=query);entry.pack(side='left',fill='x',expand=True)
    populated=tk.BooleanVar(value=False)
    ttk.Checkbutton(nav,text='仅有素材',variable=populated,command=lambda:refresh()).pack(side='left',padx=6)
    button(nav,'清除筛选',lambda:(cat.current(0),populated.set(False),query.set('')))
    pane=ttk.Panedwindow(w,orient='horizontal');pane.pack(fill='both',expand=True,padx=12,pady=5)
    left=ttk.Frame(pane);right=ttk.Frame(pane);pane.add(left,weight=5);pane.add(right,weight=6)
    table=ttk.Treeview(left,columns=('bus','group','name','count'),show='headings',selectmode='browse')
    for col,title,width in zip(table['columns'],('类型','大类','声音槽','数量'),(60,110,120,50)):
        table.heading(col,text=title);table.column(col,width=width,minwidth=44)
    sb=ttk.Scrollbar(left,command=table.yview);sb.pack(side='right',fill='y')
    table.configure(yscrollcommand=sb.set);table.pack(fill='both',expand=True)
    current=tk.StringVar();ttk.Label(right,textvariable=current,font=('Microsoft YaHei UI',12,'bold'),foreground='#5942b0').pack(anchor='w',padx=8,pady=8)
    bar=row(right)
    listing=tk.Listbox(right,selectmode='extended',relief='flat',exportselection=False,selectbackground='#6853b2',activestyle='none')
    listing.pack(fill='both',expand=True,padx=8,pady=4)
    from library_preview import Preview
    player=Preview(right,status)
    drop=tk.Label(right,text='可拖入音频  ·  ↑ ↓ 切换  ·  空格播放 / 停止  ·  Delete 移入回收站',bg='#e9e5fa',fg='#463476',pady=2)
    drop.pack(fill='x',padx=8,pady=3)
    import take_index
    displayed=None;visible=[]
    def picked():
        return [visible[i] for i in listing.curselection() if i<len(visible)] if displayed==selected() else []
    def path_now():
        paths=picked();return paths[0] if paths else None
    def properties(ev=None):
        p=path_now()
        if not p:return
        if len(listing.curselection())>1:
            status.set(f'已选 {len(listing.curselection())} 个文件 · Delete 移入回收站 · 试听和偏好只针对第一项');return
        d=take_index.Selection(cue.LIB).info(p)
        if d.get('error'):return status.set(d['error'])
        status.set(('时长 %.2fs · 峰值 %.1fdBFS · 均方 %.1fdBFS'%(d['seconds'],d['peak'],d['level'])+(' · 约 %s 处声响'%d.get('hits',0) if 'first' in d else '')+(' · 可能削波' if d.get('clip',0)>.004 else '')) if 'seconds' in d else d.get('error','请点「分析库」建立素材档案'))
    def rate(value):
        p=path_now()
        if not p:return status.set('先选一条素材')
        take_index.vote(cue.LIB,p,value);ix=listing.curselection()[0];choose();listing.selection_set(ix);listing.see(ix)
        status.set((value or '恢复正常')+' · 下次选材生效，已有混音不变')
    def scan():
        q=queue.Queue();scanbtn.configure(state='disabled')
        def run():
            try:
                import score_cache
                score_cache.scan(cue.LIB,2,lambda a,b:q.put(('scan',(a,b))))
                q.put(('done',take_index.scan(cue.LIB,lambda a,b:q.put(('scan',(a,b))))))
            except Exception as e:q.put(('error',str(e)))
        def step():
            while not q.empty():
                msg,data=q.get()
                if msg=='scan':status.set('分析素材 %s / %s'%data)
                else:
                    scanbtn.configure(state='normal');refresh(True)
                    status.set('共 %s 条 · 更新 %s 条 · 解码失败 %s 条'%data if msg=='done' else data)
                    return
            w.after(150,step)
        threading.Thread(target=run,daemon=True).start();step()
    continuous=tk.BooleanVar(w,True)
    def preview(event=None):
        p=path_now()
        if p:player.play(p)
        listing.focus_set()
        return 'break'
    def play_pause(event=None):
        player.toggle(path_now());return 'break'
    def selected_file(event=None):
        properties()
        paths=picked()
        if len(paths)==1:player.play(paths[0],continuous.get())
        else:player.clear()
    def jump(i):
        if not visible:return
        i=min(len(visible)-1,max(0,i))
        listing.selection_clear(0,'end');listing.selection_set(i)
        listing.activate(i);listing.selection_anchor(i);listing.see(i);listing.focus_set()
        selected_file()
    def step(event):
        if event.state & 5:return
        indexes=listing.curselection()
        delta=1 if event.keysym=='Down' else -1
        if not recycling:jump((indexes[-1] if delta>0 else indexes[0])+delta if indexes else (0 if delta>0 else len(visible)-1))
        return 'break'
    listing.bind('<<ListboxSelect>>',selected_file);listing.bind('<Double-Button-1>',preview)
    listing.bind('<Up>',step);listing.bind('<Down>',step);listing.bind('<space>',play_pause)
    listing.bind('<Return>',preview)
    ttk.Checkbutton(bar,text='连续试听',variable=continuous,command=lambda:(selected_file(),listing.focus_set())).pack(side='left',padx=3)
    controls=row(right)
    for title,value in [('喜欢','喜欢'),('少用','少用'),('禁用','禁用'),('恢复','')]:
        ttk.Button(controls,text=title,width=5,command=lambda v=value:rate(v)).pack(side='left',padx=2)
    ttk.Button(controls,text='试听',width=5,command=preview).pack(side='left',padx=2)
    scanbtn=ttk.Button(controls,text='分析库',width=7,command=scan);scanbtn.pack(side='left',padx=2)


    btns=row(right)
    ttk.Label(right,text='BGM 和环境音持续到切换或停用。短音效混音最长 12 秒。',wraplength=465).pack(anchor='w',padx=10,pady=2)
    library={};items=list(cue.SLOTS)
    def selected():
        sel=table.selection()
        return items[int(sel[0])] if sel else None
    def choose(ev=None):
        nonlocal displayed,visible
        keep=set(picked());pos=listing.yview()[0] if listing.size() else 0.
        listing.delete(0,'end');pair=displayed=selected()
        visible=list(library.get(pair,[]))
        if player.path and player.path not in visible:player.clear()
        if not pair:current.set('无匹配槽位');return
        current.set(f'[{pair[0]}:{pair[1]}]  ·  {len(library[pair])} 个文件')
        prefs=take_index.records(cue.LIB/'.film-prefs.json')
        for p in library[pair]:
            tagname=prefs.get(take_index.key(cue.LIB,p),'')
            listing.insert('end',('['+tagname+'] ' if tagname else '')+p.name)
            if p in keep:listing.selection_set('end')
        if keep:listing.yview_moveto(pos)
    def refresh(scan=False):
        pair=selected()
        if scan or not library:library.update({k:cue.files(*k) for k in items})
        table.delete(*table.get_children())
        text=query.get().lower().strip()
        for i,k in enumerate(items):
            b,n=k;g=cue.SLOTS[k]
            if g=='情绪' and not library[k] and cat.get()!='通用旧版':continue
            if populated.get() and not library[k]:continue
            if cat.current()==1 and b!='BGM' or cat.current()==2 and b!='AMB' or cat.current()>2 and cat.get()!=('通用旧版' if g=='情绪' else g):continue
            aliases={'肉体拍击':'肉体碰撞 拍打 啪啪啪','湿软刺入':'棍状 圆柱 刺入 软湿','黏液摩擦':'粘稠 黏稠 粘液 液体摩擦'}
            extra=next((alias for label,alias in aliases.items() if label in n),'') if g=='NSFW' else ''
            if text and text not in (b+g+n+extra+{'SFX':'音效','BGM':'音乐配乐','AMB':'环境音'}[b]).lower() and not any(text in p.name.lower() for p in library[k]):continue
            table.insert('','end',iid=str(i),values=(b,'通用旧版' if g=='情绪' else g,n.split('/')[-1],len(library[k])))
        ids=table.get_children()
        if ids:
            old=str(items.index(pair)) if pair else '-'
            idx=old if old in ids else ids[0]
            table.selection_set(idx);table.see(idx)
        choose()
    def copy_available():
        refresh(True)
        tags=[f'[{b}:{n}]' for (b,n),paths in library.items() if paths and cue.SLOTS[b,n]!='情绪' and (cue.SLOTS[b,n]!='NSFW' or cat.get()=='NSFW')]
        if not tags:status.set('目前没有已放入素材的槽位，请先选择声音槽并导入音频。');return
        w.clipboard_clear()
        w.clipboard_append('请只用以下已有素材的听笺声音标签，普通动作、对白、环境安静均沿用音乐，换曲直接写新曲。仅明确乐声终止或完全失声时允许 [BGM:停]，下一段恢复。禁止自动生成强制停乐。环境单独用 [AMB:停]。\n'+'\n'.join(tags))
        status.set(f'已复制 {len(tags)} 个有素材的标签，可交给 AI 排版。不包含文件路径。')
    button(h,'复制可用标签',copy_available)
    def tag(action):
        pair=selected()
        if not pair:return
        bus,name=pair
        if action=='stop':
            if bus=='SFX':status.set('短音效会自动结束');return
            name='停'
        text='[BGM:停|强制=是|淡化=3]' if bus=='BGM' and name=='停' else f'[{bus}:{name}]'
        if action=='copy':w.clipboard_clear();w.clipboard_append(text);status.set('已复制 '+text)
        else:
            box.insert('insert linestart',text+'\n');status.set('已插入 '+text+' · 编辑后请开始新的朗读')
    def import_files(paths):
        pair=selected()
        if not pair:status.set('请先选择左侧的槽位');return
        if not paths:return
        dest=cue.folder(*pair);q=queue.Queue()
        def run():
            result=copy_batch(paths,dest)
            try:
                take_index.scan(cue.LIB,paths=cue.files(*pair))
                if pair[0]=='BGM':
                    import score_cache
                    score_cache.scan(cue.LIB,1)
            finally:q.put(result)
        def tick():
            if q.empty():w.after(120,tick);return
            a,b,errors=q.get();refresh(True)
            status.set(f'{pair[1]} · 导入 {a} 个 · 跳过 {b} 个 · 失败 {len(errors)} 个 '+(errors[0] if errors else ''))
        status.set('正在复制到 '+str(dest));threading.Thread(target=run,daemon=False).start();tick()
    button(bar,'批量导入',lambda:import_files(filedialog.askopenfilenames(parent=w,filetypes=[('声音','*.mp3 *.wav *.flac *.ogg')])))
    button(bar,'打开此槽',lambda:os.startfile(cue.folder(*selected())) if selected() else None)
    import library_ops
    changes=queue.Queue();stop=threading.Event();recycling=False
    def sync():
        snapshot=None
        while not changes.empty():snapshot=changes.get()
        if snapshot is not None and snapshot!=library:
            library.update(snapshot);refresh()
        if not stop.is_set():w.after(300,sync)
    def remove(event=None):
        nonlocal recycling
        if recycling:return 'break'
        pair=selected();paths=picked()
        if not paths:status.set('先选择素材，可按 Ctrl 或 Shift 多选。');return 'break'
        try:
            library_ops.checked(cue.LIB,pair,paths)
            ids=[(p.stat().st_ino,p.stat().st_mtime_ns) for p in paths]
        except (OSError,ValueError):
            refresh(True);status.set('目录已变化，请重新选择。');return 'break'
        summary='\n'.join(p.name[:72] for p in paths[:4])
        if len(paths)>4:summary+='\n…'
        if not messagebox.askyesno('移入回收站',f'将 [{pair[0]}:{pair[1]}] 的 {len(paths)} 个文件移入 Windows 回收站？\n\n{summary}\n\n可从回收站还原。旧稿重混时优先从同槽替补。',parent=w,default='no'):return 'break'
        last=visible.index(paths[-1])
        removed=set(paths);successors=visible[last+1:]+[p for p in reversed(visible[:last]) if p not in removed]
        player.clear()
        recycling=True;trash.config(state='disabled');q=queue.Queue()
        def run():
            try:
                if ids!=[(p.stat().st_ino,p.stat().st_mtime_ns) for p in paths]:raise ValueError('文件发生变化，请重新选择')
                count=library_ops.recycle(cue.LIB,pair,paths)
                q.put(f'已移入回收站 {count} 个文件 · 可在 Windows 回收站还原')
            except Exception as ex:q.put('操作未全部完成，已刷新列表 · '+str(ex)[:120])
        def done():
            nonlocal recycling
            if q.empty():w.after(100,done);return
            recycling=False;trash.config(state='normal')
            msg=q.get()
            library[pair]=cue.files(*pair);refresh()
            if msg.startswith('已移入') and selected()==pair and visible and not (set(picked())-removed):
                next_path=next((p for p in successors if p in visible),visible[0])
                jump(visible.index(next_path))
            elif selected()==pair:listing.focus_set()
            status.set(msg)
        threading.Thread(target=run,daemon=False).start();done()
        return 'break'
    trash=button(bar,'移入回收站',remove)
    listing.bind('<Delete>',remove)
    def select_all(e):
        listing.selection_set(0,'end');selected_file();return 'break'
    listing.bind('<Control-a>',select_all)
    w.bind('<Destroy>',lambda e:stop.set() if e.widget is w else None,add='+')
    threading.Thread(target=library_ops.monitor,args=(cue.LIB,items,changes,stop),daemon=True).start()
    w.after(300,sync)
    button(btns,'插入标签',lambda:tag('add'));button(btns,'插入停止',lambda:tag('stop'));button(btns,'复制标签',lambda:tag('copy'))
    try:
        for target in (listing,drop):
            target.drop_target_register('DND_Files')
            target.dnd_bind('<<Drop>>',lambda e:(import_files(w.tk.splitlist(e.data)),'copy')[1])
    except Exception:drop.config(text='可点击“批量导入”，或将文件拖入此槽的文件夹')
    table.bind('<<TreeviewSelect>>',choose)
    cat.bind('<<ComboboxSelected>>',lambda e:refresh())
    query.trace_add('write',lambda *_:refresh());refresh(True)
    return w


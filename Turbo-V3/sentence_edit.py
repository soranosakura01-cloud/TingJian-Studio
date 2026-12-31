"""Sentence-level edits in a saved Drama 3 production."""
import re,bisect,secrets
import cue_sheet as cue
import voice_bank as bank

FX={'自然':'','低语':'[whisper]','愤怒':'[angry]','笑着说':'[laughing]','笑出声':'[laughs]','叹气':'[sighs]'}
def pick(box,d):
    sel=box.tag_ranges('sel')
    a,b=sel if sel else (box.index('insert'),)*2
    rows=[]
    for i,(l,r) in enumerate(d['spans']):
        if box.compare(a,'<',r) and box.compare(b,'>' if sel else '>=',l):
            lo=len(box.get(l,a));hi=min(len(d['parts'][i]),len(box.get(l,b)))
            if sel and not d['parts'][i][lo:hi].strip():continue
            rows.append((i,lo,hi))
    if len(rows)!=1:raise ValueError('请在一段已缓存的文字内选句，也可以把光标放在句中。')
    i,lo,hi=rows[0]
    if i>=len(d['times']):raise ValueError('这句还没合成。')
    text=d['parts'][i]
    if box.get(*d['spans'][i])!=text:raise ValueError('缓存与正文不一致，请恢复原稿。')
    splits=[0]+[m.end() for m in re.finditer(r'(?:[。！？!?；…]+|(?<!\d)\.(?!\d))[”’」』）】"\x27]*\s*',text)]
    if splits[-1]!=len(text):splits.append(len(text))
    left=splits[bisect.bisect_right(splits,lo)-1]
    right=splits[bisect.bisect_left(splits,max(hi,lo+1))]
    return i,left,right

def events(d):
    out={}
    for key,seq in (d.get('mix') or {}).get('events',{}).items():
        for bus,name,file,opt in seq:
            if isinstance(opt,dict):opt={k:v for k,v in opt.items() if not k.startswith('_')}
            out.setdefault(key,[]).append((bus,name,opt))
    return out

def dialog(w,d,names,where,submit):
    import tkinter as tk
    from tkinter import ttk,messagebox
    i,l,r=where;old=d['parts'][i];line=d['spoken'][i]
    top=tk.Toplevel(w);top.title('单句修正');top.transient(w);top.grab_set()
    frame=ttk.Frame(top,padding=16);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=f'第 {i+1} 段 · 只重录下方文字，其余人声沿用缓存。',padding=(0,5)).pack(anchor='w')
    text=tk.Text(frame,width=54,height=5,wrap='char',undo=True,font=('Microsoft YaHei UI',12),padx=8,pady=8)
    text.pack(fill='both',expand=True);text.insert('1.0',old[l:r]);text.focus_set()
    row=ttk.Frame(frame);row.pack(fill='x',pady=10)
    roles=[f'{k:02}  {bank.title(d["names16"],k)} · {names[v]}' for k,v in enumerate(d['cast'])]
    ttk.Label(row,text='角色  ').pack(side='left')
    who=ttk.Combobox(row,values=roles,width=30,state='readonly');who.current(bank.who(line));who.pack(side='left')
    ttk.Label(row,text='    情绪  ').pack(side='left')
    emo=ttk.Combobox(row,values=list(FX),width=10,state='readonly')
    emo.current(next((j for j,t in enumerate(FX.values()) if t and t in line[:-len(old)]),0));emo.pack(side='left')
    anchors={}
    for idx,(bus,name,_,opt) in enumerate((d.get('mix') or {}).get('events',{}).get(str(i),[])):
        if bus=='SFX' and isinstance(opt,dict) and opt.get('锚') and opt['锚'] in old[l:r]:
            sub=ttk.Frame(frame);sub.pack(fill='x')
            ttk.Label(sub,text=name+' · 动作落点词  ').pack(side='left')
            val=tk.StringVar(value=opt['锚']);anchors[idx]=val
            ttk.Entry(sub,textvariable=val,width=20).pack(side='left')
    ttk.Label(frame,text='可直接重录同一句。修正只保存到当前朗读，不覆盖原 TXT。',padding=(0,8)).pack(anchor='w')
    def ok():
        new=text.get('1.0','end-1c').strip()
        if not re.search(r'\w',new) or len(new)>78 or re.search(r'[\r\n\[\]<>]',new):
            messagebox.showinfo('单句修正','请输入 1 至 78 字的单行正文，不含控制标签。',parent=top);return
        edits={k:v.get().strip() for k,v in anchors.items()}
        for word in edits.values():
            if not re.fullmatch(r'\w{1,24}',word) or new.count(word)!=1:
                messagebox.showinfo('动作落点','落点词要在修改后的句子里恰好出现一次，请同步修改。',parent=top);return
        fx=FX[emo.get()]
        if fx and fx not in cue.calm(f'<|speaker:{who.current()}|>'+fx+new)[0]:
            messagebox.showinfo('语气保护','旁白和拟声词会抑制过强情绪，请修改角色或选择自然语气。',parent=top);return
        if submit((i,l,r,new,who.current(),fx,edits,secrets.randbelow(2000000000)+1000)):top.destroy()
    ttk.Button(frame,text='重录这一句并重混',command=ok).pack(side='right')
    ttk.Button(frame,text='取消',command=top.destroy).pack(side='right',padx=8)
    top.bind('<Control-Return>',lambda e:ok())
    return top

def cut(samples,ts,k,lead):
    # Search for quiet frames around the stored word boundary.
    import numpy as np
    n=len(samples);center=max(1,min(n-1,ts[k]-lead))
    a=max(0,center-7200);b=min(n,center+2160)
    if b-a<480:raise ValueError('原句太短，建议选中所在整段。')
    j=np.arange(a+120,b-120,48)
    e=np.r_[0.,np.cumsum(samples[a:b].astype('d')**2)]
    energy=(e[j-a+120]-e[j-a-120])/240
    cost=energy+(abs(j-(center-1440))/6000)**2*1.e-5
    p=int(j[cost.argmin()])
    return p-24+int(np.argmin(abs(samples[p-24:p+25])))

def edit(d,source,request):
    import numpy as np
    i,l,r,new,who,fx,anchors,seed=request
    orig=d['parts'][i];oldline=d['spoken'][i];prefix=oldline[:-len(orig)]
    fragments=[orig[:l],new,orig[r:]]
    start=0 if l else 1;stop=3 if r<len(orig) else 2
    items=fragments[start:stop];extra=len(items)-1;idx=i+1-start
    newlines=[(f'<|speaker:{who}|>'+fx if j==idx else prefix)+t for j,t in enumerate(items,i)]
    plan=d.get('mix') or {};old_ev=plan.get('events',{});seq=old_ev.get(str(i),[])
    lead=round(24000*next((o.get('留白',0) for b,n,f,o in seq if b=='MIX'),0))
    offsets=d['dry_bounds'] if plan else d['bounds']
    lo,hi=offsets[i:i+2];points=[0]
    if extra:
        with (source.with_suffix('.dry') if plan else source).open('rb') as f:
            f.seek(lo*4);x=np.fromfile(f,'f',count=hi-lo)
        if len(x)!=hi-lo:raise IOError('人声文件不完整')
        for k in (l,r):
            if 0<k<len(orig):points.append(cut(x,d['times'][i],k,lead))
    points.append(hi-lo)
    if min(np.diff(points))<120:raise ValueError('没有找到可靠的切分位置，请选中所在整段。')
    if plan:d['dry_bounds'][i+1:i+1]=[lo+p for p in points[1:-1]]
    base=d['bounds'][i];d['bounds'][i+1:i+1]=[base+lead+p for p in points[1:-1]]
    d['parts'][i:i+1]=items;d['spoken'][i:i+1]=newlines
    from studio_audio import marks
    d['times'][i:i+1]=[marks(None,t,range(d['bounds'][j+1]-d['bounds'][j])) for j,t in enumerate(items,i)]
    d['ends']=[k+extra if k>=i else k for k in d['ends']]
    if d['target']>i:d['target']+=extra
    if plan:
        ev={str(int(k)+(extra if int(k)>i else 0)):v for k,v in old_ev.items() if int(k)!=i}
        for k,(bus,name,file,o) in enumerate(seq):
            j=i
            if bus=='SFX' and isinstance(o,dict) and o.get('锚'):
                at=orig.index(o['锚'])
                j=i if at<l else idx if at<r else i+extra
                if k in anchors:o['锚']=anchors[k]
                if items[j-i].count(o['锚'])!=1:raise ValueError('请将动作落点词完整选入句中。')
            if bus=='VOICE' and extra:
                for z in range(i,i+extra+1):
                    if bank.who(d['spoken'][z])==bank.who(oldline):
                        ev.setdefault(str(z),[]).append([bus,name,file,dict(o)])
                continue
            if bus=='MIX' and extra:
                tail=o.pop('尾音',None)
                if tail:ev.setdefault(str(i+extra),[]).append([bus,name,file,{'尾音':tail}])
                for z in range(i+1,i+extra+1):
                    opts={key:o[key] for key in ('距离','声像','混响','语速') if key in o}
                    if opts:
                        controls=ev.setdefault(str(z),[])
                        if controls and controls[0][0]=='MIX':controls[0][3].update(opts)
                        else:controls.append([bus,name,file,opts])
            ev.setdefault(str(j),[]).append([bus,name,file,o])
        plan['events']=dict(sorted(ev.items(),key=lambda x:int(x[0])))
    update_text(d,i,l,r,orig,items,new)
    sync_numbered(d,i,len(items))
    d.update(decisions=None,layout=None,corrected=True)
    return idx,seed

def update_text(d,i,l,r,orig,items,new):
    # Preserve untouched paragraphs and indices, including lines outside a cursor render.
    def pos(s):return tuple(map(int,s.split('.')))
    def units(t):return len(t.encode('utf-16-le'))//2
    row,col=pos(d['spans'][i][0])
    left=col+units(orig[:l]);right=col+units(orig[:r]);delta=units(new)-(right-left)
    def shift(s):
        a,b=pos(s)
        if a!=row or b<=left:return s
        return f'{a}.{b+delta if b>=right else left+round((b-left)*units(new)/(right-left))}'
    lines=d['text'].split('\n');raw=lines[row-1].encode('utf-16-le')
    if raw[left*2:right*2].decode('utf-16-le')!=orig[l:r]:raise ValueError('正文和缓存位置不一致')
    lines[row-1]=(raw[:2*left]+new.encode('utf-16-le')+raw[2*right:]).decode('utf-16-le')
    d['text']='\n'.join(lines)
    d['heard']=[shift(x) for x in d['heard']]
    sp=[[shift(a),shift(b)] for a,b in d['spans']]
    adjusted=[]
    for t in items:
        adjusted.append([f'{row}.{col}',f'{row}.{col+units(t)}']);col+=units(t)
    sp[i:i+1]=adjusted;d['spans']=sp

def sync_numbered(d,i,number):
    """Keep visible speaker tags consistent in numbered scripts, including split lines."""
    if '<|speaker:' not in d['text']:return
    def point(s):return tuple(map(int,s.split('.')))
    def units(s):return len(s.encode('utf-16-le'))//2
    lines=d['text'].split('\n')
    row,_=point(d['spans'][i][0])
    first=i;end=i+number
    while first and point(d['spans'][first-1][0])[0]==row:first-=1
    while end<len(d['spans']) and point(d['spans'][end][0])[0]==row:end+=1
    old=lines[row-1]
    if '<|speaker:' not in old:return
    # Leave text outside the rendered range untouched.
    body=re.sub(r'<\|speaker:\d+\|>|\[(?:whisper|laughing|angry|laughs|sighs)\]|\s+','',old)
    if body!=re.sub(r'\s+','',''.join(d['parts'][first:end])):return
    before=row-1
    while before and cue.CUE.fullmatch(lines[before-1].strip()):before-=1
    tags=events(d)
    if before<row-1 and not tags:return
    revised=[];sp=[];index=[]
    for j in range(first,end):
        entry=cue.marked([d['spoken'][j]],{'0':tags.get(str(j),[])})
        revised.extend(entry)
        nr=before+len(revised);start=units(entry[-1])-units(d['parts'][j])
        sp.append([f'{nr}.{start}',f'{nr}.{units(entry[-1])}'])
        index.append((point(d['spans'][j][0])[1],point(d['spans'][j][1])[1],nr,start))
    shift=len(revised)-(row-before)
    def remap(s,stop=False):
        a,b=point(s)
        if a>row:return f'{a+shift}.{b}'
        if a!=row:return s
        order=index if stop else reversed(index)
        for l,r,n,c in order:
            if l<=b<=r:return f'{n}.{c+b-l}'
        return sp[0][0] if b<index[0][0] else sp[-1][1]
    d['heard']=[remap(x,k%2==1) for k,x in enumerate(d['heard'])]
    d['spans'][first:end]=sp
    for j in range(end,len(d['spans'])):d['spans'][j]=[remap(x) for x in d['spans'][j]]
    lines[before:row]=revised;d['text']='\n'.join(lines)


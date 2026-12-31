"""TingJian timeline window."""
from tkinter import ttk,messagebox
import tkinter as tk
from pathlib import Path
import math,time,threading,queue,copy
from desk_session import Session,LANES,SHOTS,R,cue,CHUNK
import take_index,desk_regions as regions,numpy as np
BG='#141822';PANEL='#202633';EDGE='#333b4d';FG='#eef2fa';DIM='#a4b2ca';ACC='#8b73ee';GOLD='#ffce78'
COL=dict(zip(LANES,['#ad99ff','#64d6c9','#f89daa','#ffbf75','#7fb5ff','#92d899']))
def stamp(p):
 s=max(0,p)/R
 return f'{int(s//60):02}:{s%60:06.3f}'
def blend(color,f=.27):
 return '#'+''.join(f'{round(int(color[i:i+2],16)*f+int(BG[i:i+2],16)*(1-f)):02x}' for i in (1,3,5))
def button(frame,title,fn,fill=EDGE):
 b=tk.Button(frame,text=title,command=fn,relief='flat',bd=0,bg=fill,fg=FG,activebackground=ACC,activeforeground='white',font=('Microsoft YaHei UI',10),cursor='hand2',padx=10,pady=6)
 b.pack(side='left',padx=3);return b
def label(f,t,fg=FG,size=10):
 a=tk.Label(f,text=t,bg=f.cget('bg'),fg=fg,font=('Microsoft YaHei UI',size),anchor='w');a.pack(side='left',padx=6);return a
class Editor:
 def __init__(self,parent,path,data,tape,pos,commit,export,private,timing=None):
    import mix_levels
    self.commit=commit;self.export=export;self.private=private
    self.s=s=Session(path,data,dict(mix_levels.current(tape)),timing);s.seek(pos if pos<s.total else 0)
    self.key='SFX';self.drag=None;self.busy=False;self.dirty=False;self.pos0=0;self.lastview=None;self.rect={};self.hdr={};self.prepared=False
    self.win=w=tk.Toplevel(parent);w.title('听笺 V3     /     多轨编辑');w.configure(bg=BG)
    w.geometry(f'{min(1420,w.winfo_screenwidth()-56)}x{min(860,w.winfo_screenheight()-90)}')
    w.minsize(850,590);w.transient(parent);w.protocol('WM_DELETE_WINDOW',self.exit)
    def row(bg,side='top'):
        f=tk.Frame(w,bg=bg,pady=7,padx=8);f.pack(side=side,fill='x');return f
    top=row(PANEL);label(top,'多轨编辑',FG,14)
    self.go=button(top,'▶ 播放',self.toggle,ACC)
    button(top,'回到开头',lambda:self.jump(0))
    self.clock=label(top,stamp(s.pos),GOLD,12);self.clock.configure(font=('Consolas',14,'bold'),width=10)
    button(top,'撤销',lambda:self.back(False));button(top,'重做',lambda:self.back(True))
    button(top,'－',lambda:self.zoom(.65));button(top,'＋',lambda:self.zoom(1.55))
    button(top,'全览',self.fit);button(top,'声音库',self.library,ACC)
    right=tk.Frame(top,bg=PANEL);right.pack(side='right')
    button(right,'应用',lambda:self.save(False));button(right,'应用并导出 MP3',lambda:self.save(True),ACC)
    statusbar=row(BG,'bottom')
    import cine_qc
    qcbtn=button(statusbar,'混音质检',lambda:messagebox.showinfo('缓存质检',cine_qc.summary((s.d.get('mixstate') or {}).get('qc')),parent=w))
    qcbtn.pack_configure(side='right')
    self.note=label(statusbar,'正在读取缓存…',DIM,9)
    self.note.configure(wraplength=1160)
    bar=row(PANEL,'bottom')
    self.name=label(bar,'动作音效',GOLD);self.name.configure(width=13)
    self.vars={};self.readouts={};self.setting=False
    for k,title,lo,hi,res in [('db','增益',-60,12,.5),('pan','声像',-100,100,1)]:
        label(bar,title,DIM)
        var=self.vars[k]=tk.DoubleVar()
        sc=tk.Scale(bar,orient='horizontal',variable=var,from_=lo,to=hi,resolution=res,showvalue=False,length=136,bg=PANEL,troughcolor=BG,highlightthickness=0,activebackground=ACC,sliderlength=14,bd=0)
        sc.pack(side='left',fill='x',expand=True);sc.bind('<ButtonPress-1>',lambda e:s.checkpoint())
        sc.bind('<KeyPress>',lambda e:s.checkpoint())
        var.trace_add('write',lambda *_,k=k:self.move(k))
        self.readouts[k]=label(bar,'');self.readouts[k].configure(width=8)
    self.swap=button(bar,'替换素材',self.replace)
    button(bar,'复位',self.reset)
    info=row(BG,'bottom')
    self.desc=label(info,'',DIM,9);self.desc.config(width=49)
    self.snap=tk.BooleanVar(value=False)
    tk.Checkbutton(info,text='吸附 0.1 秒',variable=self.snap,bg=BG,fg=DIM,activebackground=BG,activeforeground=FG,selectcolor=PANEL,bd=0).pack(side='right')
    button(info,'定位试听',self.audition);button(info,'取消独听',self.unsolo)
    from desk_reaper import dialog
    button(info,'REAPER 工程 / FX',lambda:dialog(self),ACC)
    self.scroll=ttk.Scrollbar(w,orient='horizontal',command=self.scroll_to);self.scroll.pack(side='bottom',fill='x')
    self.drawer=tk.Frame(w,bg=PANEL,width=225);self.drawer.pack_propagate(False)
    self.payload=self.bdrag=None
    self.cv=cv=tk.Canvas(w,bg=BG,highlightthickness=0);cv.pack(fill='both',expand=True)
    self.L=168;self.scale=58.;self.start=0.
    cv.bind('<Button-3>',self.context);w.bind('<Delete>',self.remove)
    cv.bind('<Configure>',self.resize);cv.bind('<Button-1>',self.down);cv.bind('<B1-Motion>',self.motion);cv.bind('<ButtonRelease-1>',self.up)
    cv.bind('<MouseWheel>',self.wheel);cv.bind('<Double-Button-1>',self.double)
    w.bind('<space>',lambda e:None if self.in_entry() else (self.toggle(),'break')[1]);w.bind('<Control-z>',lambda e:self.back(False));w.bind('<Control-y>',lambda e:self.back(True))
    w.bind('<Control-s>',lambda e:self.save(False));w.bind('<Escape>',lambda e:self.exit())
    w.bind('<Left>',lambda e:self.nudge(-1));w.bind('<Right>',lambda e:self.nudge(1))
    w.bind('<Control-MouseWheel>',self.wheel)
    self.select('SFX');w.grab_set();w.after(60,self.tick)
 def library(self):
    if self.drawer.winfo_ismapped():
        self.drawer.pack_forget();self.cv.focus_set();return
    self.drawer.pack(side='left',fill='y',before=self.cv)
    if self.drawer.winfo_children():return
    bar=tk.Frame(self.drawer,bg=PANEL);bar.pack(fill='x',pady=4)
    label(bar,'声音库',FG,11);button(bar,'插入播放头',self.insert_here)
    self.kind=ttk.Combobox(self.drawer,state='readonly',values=['动作音效','环境音','背景音乐'],width=19)
    self.kind.current(0);self.kind.pack(fill='x',padx=8,pady=4)
    self.search=tk.StringVar()
    entry=tk.Entry(self.drawer,textvariable=self.search,bg=BG,fg=FG,insertbackground=FG,relief='flat',width=21)
    entry.pack(fill='x',padx=8,ipady=5)
    entry.bind('<KeyPress>',lambda e:None)
    hint=tk.Label(self.drawer,text='按槽名或文件名搜索 · 拖到右侧',bg=PANEL,fg=DIM,font=('Microsoft YaHei UI',9))
    hint.pack(pady=4)
    holder=tk.Frame(self.drawer,bg=PANEL);holder.pack(fill='both',expand=True,padx=6)
    sb=ttk.Scrollbar(holder);sb.pack(side='right',fill='y')
    l=self.assets=tk.Listbox(holder,bg=BG,fg=FG,selectbackground=ACC,exportselection=False,highlightthickness=0,bd=0,
                       width=22,font=('Microsoft YaHei UI',9),yscrollcommand=sb.set)
    l.pack(side='left',fill='both',expand=True);sb.config(command=l.yview)
    self.asset_info=tk.Label(self.drawer,bg=PANEL,fg=DIM,wraplength=210,justify='left',height=3,font=('Microsoft YaHei UI',9))
    self.asset_info.pack(fill='x')
    index=take_index.Selection(cue.LIB);self.library_cache={}
    def refresh(*_):
        b=('SFX','AMB','BGM')[self.kind.current()]
        if b not in self.library_cache:
            rows=[]
            for bus,k in cue.SLOTS:
                if bus!=b or bus_for_safe(b,k)=='BREATH' or not self.private and cue.SLOTS[b,k]=='NSFW':continue
                for j,p in enumerate(cue.files(b,k)):
                    if index.allowed(p):rows.append((b,k,p.name,f'{k}  ·  {j+1:02}  {p.stem}'))
            self.library_cache[b]=rows
        term=self.search.get().strip().lower();self.files=[r for r in self.library_cache[b] if term in r[3].lower()]
        l.delete(0,'end')
        if self.files:l.insert('end',*[r[3] for r in self.files]);l.selection_set(0)
        show()
    def show(*_):
        self.asset_info.config(text=self.files[l.curselection()[0]][2] if l.curselection() else '没有匹配的素材')
    self.search.trace_add('write',refresh);self.kind.bind('<<ComboboxSelected>>',refresh)
    l.bind('<<ListboxSelect>>',show);l.bind('<ButtonPress-1>',self.grab_file)
    l.bind('<B1-Motion>',self.hover_file);l.bind('<ButtonRelease-1>',self.release_file)
    refresh();entry.focus_set()
 def grab_file(self,e):
    if not self.files or self.busy:return 'break'
    j=self.assets.nearest(e.y);self.assets.selection_clear(0,'end');self.assets.selection_set(j)
    self.asset_info.config(text=self.files[j][2]);self.payload=self.files[j]
    return 'break'
 def hover_file(self,e):
    if self.payload:
        b,k,f,_=self.payload;x=e.x_root-self.cv.winfo_rootx()
        self.cv.delete('drop')
        if x>=self.L:
            y,v=self.hdr[b]
            self.cv.create_rectangle(x,y,x+5,v,fill=GOLD,outline='',tags='drop')
            self.cv.create_text(x+8,y+10,text=k+'  '+stamp(self.frame(x)),anchor='w',fill=GOLD,tags='drop')
    return 'break'
 def release_file(self,e):
    payload=self.payload;self.payload=None;self.cv.delete('drop')
    x=e.x_root-self.cv.winfo_rootx();y=e.y_root-self.cv.winfo_rooty()
    if payload and self.L<=x<=self.cv.winfo_width() and 0<=y<=self.cv.winfo_height():
        at=self.frame(x)
        if self.snap.get():at=round(at/2400)*2400
        self.insert(payload,at)
    return 'break'
 def insert_here(self):
    sel=self.assets.curselection()
    if sel:self.insert(self.files[sel[0]],self.s.pos)
 def insert(self,payload,at):
    if self.busy:return
    if not 0<=at<self.s.total:self.msg('请拖到章节时长范围内');return
    try:key=self.s.drop(*payload[:3],at,self.private)
    except Exception as exc:self.msg(str(exc));return
    self.cv.focus_set();self.dirty=True;self.select(key)
    self.msg(f'已加入{LANES[payload[0]]} · {payload[1]} · {stamp(at)}   Delete 删除，Ctrl+Z 撤销')
 def remove(self,e=None):
    if self.busy or self.in_entry():return
    it=self.s.items.get(self.key)
    if not it or not it.event:return
    self.s.delete(self.key);self.dirty=True;self.select(it.bus)
 def in_entry(self):
    return isinstance(self.win.focus_get(),(tk.Entry,ttk.Entry))
 def db_y(self,box,db):
    _,y,_,v=box
    return y+min(14,(v-y)*.3)+(12-db)/48*max(3,v-y-min(14,(v-y)*.3)-4)
 def envelope(self,it,x,u,box):
    c=self.cv;s=self.s;r=s.region(it);a,y,b,v=box
    if b-a<8 or v-y<9:return
    def tpos(px):return self.frame(px)-it.at+r['offset']
    def ypos(px):
        pts=r['points']
        return self.db_y(box,np.interp(tpos(px),*zip(*pts)) if pts else 0)
    points=[(a,ypos(a))]
    for idx,(t,db) in enumerate(r['points']):
        px=self.x(it.at+t-r['offset'])
        if a<=px<=b:points.append((px,self.db_y(box,db)))
    points.append((b,ypos(b)))
    c.create_line(*[n for pair in points for n in pair],fill='#ffdc81',width=2)
    for px,py in points[1:-1]:c.create_oval(px-4,py-4,px+4,py+4,fill=GOLD,outline=BG)
    for left,span in [(True,r['attack']),(False,r['release'])]:
        edge=x if left else u;handle=edge+(1 if left else -1)*span*self.scale/R
        coords=[]
        for j in range(25):
            px=edge+(handle-edge)*j/24
            if a<=px<=b+1:coords.extend((px,v-2-(v-y-7)*math.sin(j*math.pi/48)))
        if len(coords)>=4:c.create_line(*coords,fill='#ffffff',width=1.5)
        if a<=handle<=b+1:
            c.create_polygon(handle-6,y+1,handle+6,y+1,handle,y+11,fill='white',outline=BG)
        if a<=edge<=b+1:c.create_line(edge,y+12,edge,v,fill=COL[it.bus],width=3)
 def bed_hit(self,it,e,box):
    a,y,b,v=box;r=self.s.region(it);x=self.x(it.at);u=self.x(it.end)
    if e.y-y<=12:
        if abs(e.x-self.x(it.at+r['attack']))<8 or abs(e.x-x)<8:return 'in',None
        if abs(e.x-self.x(it.end-r['release']))<8 or abs(e.x-u)<8:return 'out',None
    if abs(e.x-x)<=6:return 'left',None
    if abs(e.x-u)<=6:return 'right',None
    for j,(t,db) in enumerate(r['points']):
        if abs(e.x-self.x(it.at+t-r['offset']))<7 and abs(e.y-self.db_y(box,db))<7:return 'point',j
    pts=r['points'];pos=self.frame(e.x)-it.at+r['offset']
    val=float(np.interp(pos,*zip(*pts))) if pts else 0
    if (e.state&1 or abs(e.y-self.db_y(box,val))<=4) and e.y>y+9:return 'new',val
    return 'move',None
 def bed_press(self,it,e,box):
    kind,j=self.bed_hit(it,e,box);r=self.s.region(it)
    if kind=='new':
        self.s.checkpoint();t=max(0,self.frame(e.x)-it.at+r['offset'])
        pts=[p for p in r['points'] if p[0]!=t]+[[t,j]];pts.sort();j=pts.index([t,j])
        r=dict(r,points=pts);self.s.set_region(it.key,r);self.dirty=True;self.draw()
    self.bdrag=(it.key,e.x,r,'point' if kind=='new' else kind,j,kind=='new',box)
 def bed_motion(self,e):
    key,x,r,mode,j,moved,box=self.bdrag
    if not moved:self.s.checkpoint();self.bdrag=(key,x,r,mode,j,True,box)
    self.dirty=True;pos=self.frame(e.x)
    if mode=='move':pos=r['start']+round((e.x-x)*R/self.scale)
    if self.snap.get():pos=round(pos/2400)*2400
    if mode=='point':
        pts=list(r['points']);src=r['offset']+pos-r['start']
        lo=max(r['offset'],pts[j-1][0]+1 if j else 0);hi=r['offset']+r['end']-r['start']
        if j+1<len(pts):hi=min(hi,pts[j+1][0]-1)
        db=12-48*(e.y-self.db_y(box,12))/(self.db_y(box,-36)-self.db_y(box,12))
        pts[j]=[min(hi,max(lo,src)),round(max(-36,min(12,db)),1)];new=dict(r,points=pts)
        self.msg(f'包络点   {stamp(pts[j][0]+r["start"]-r["offset"])}     {pts[j][1]:+.1f} dB')
    else:new=regions.move(r,mode,pos,self.s.total)
    self.s.set_region(key,new);self.region_info(new);self.draw()
 def region_info(self,r):
    self.desc.config(text=f'{stamp(r["start"])} — {stamp(r["end"])}   淡入 {r["attack"]/R:.2f}s   淡出 {r["release"]/R:.2f}s')
 def context(self,e):
    if self.busy:return
    for k,box in reversed(list(self.rect.items())):
        a,y,b,v=box;it=self.s.items[k]
        if a<=e.x<=b and y<=e.y<=v and it.bus in regions.BEDS:
            self.select(k);r=self.s.region(it);mode,j=self.bed_hit(it,e,box)
            def clear(one=False):
                self.s.checkpoint();self.dirty=True
                self.s.set_region(k,dict(r,points=[x for i,x in enumerate(r['points']) if one and i!=j]));self.draw()
            menu=tk.Menu(self.win,tearoff=0)
            def precision():
                from tkinter.simpledialog import askfloat
                pts=list(r['points'])
                db=askfloat('包络控制点','增益 dB（−36 至 +12）',initialvalue=pts[j][1],minvalue=-36,maxvalue=12,parent=self.win)
                if db is None or not math.isfinite(db):return
                pts[j]=[pts[j][0],round(db,2)]
                self.s.checkpoint();self.dirty=True;self.s.set_region(k,dict(r,points=pts));self.draw()
            if mode=='point':menu.add_command(label='精确输入增益…',command=precision)
            if mode=='point':menu.add_command(label='删除此包络点',command=lambda:clear(True))
            menu.add_command(label='清空音量包络',command=clear)
            menu.add_command(label='删除片段',command=self.remove)
            menu.tk_popup(e.x_root,e.y_root);return


 def msg(self,t):self.note.configure(text=t)
 def resize(self,e):
    if e.width<200:return
    if not self.prepared:
        self.scale=min(105,max(26,(e.width-self.L)*R/self.s.total));self.prepared=True;self.start=max(0,self.s.pos/R-3)
    self.draw()
 def span(self):return max(1,self.cv.winfo_width()-self.L)/self.scale
 def scroll_to(self,how,amt,unit=''):
    self.start=float(amt)*self.s.total/R if how=='moveto' else self.start+int(amt)*self.span()*(.8 if unit=='pages' else .09);self.draw()
 def wheel(self,e):
    if e.state&4:self.zoom(1.3 if e.delta>0 else 1/1.3,max(0,e.x-self.L))
    else:self.scroll_to('scroll',-1 if e.delta>0 else 1)
    return 'break'
 def fit(self):
    self.start=0;self.scale=(self.cv.winfo_width()-self.L)*R/self.s.total;self.draw()
 def zoom(self,k,pixel=None):
    x=pixel if pixel is not None else min(max(0,(self.s.pos/R-self.start)*self.scale),self.cv.winfo_width()-self.L)
    t=self.start+x/self.scale;self.scale=max((self.cv.winfo_width()-self.L)*R/self.s.total,min(1100,self.scale*k))
    self.start=t-x/self.scale;self.draw()
 def x(self,p):return self.L+(p/R-self.start)*self.scale
 def frame(self,x):return round((self.start+(x-self.L)/self.scale)*R)
 def playhead(self):
    c=self.cv;c.delete('head');x=self.x(self.s.pos)
    if x>=self.L:
        c.create_line(x,0,x,c.winfo_height(),fill=GOLD,width=2,tags='head')
        c.create_polygon(x-6,0,x+6,0,x+6,8,x,15,x-6,8,fill=GOLD,tags='head')
    self.clock.config(text=stamp(self.s.pos));self.go.config(text='Ⅱ 暂停' if self.s.player else '▶ 播放')
 def draw(self):
    c=self.cv;s=self.s;w=c.winfo_width();h=c.winfo_height();L=self.L
    if w<L+1:return
    self.start=max(0,min(self.start,s.total/R-self.span()))
    s.view=(max(0,self.frame(L)),min(s.total,self.frame(w)))
    self.scroll.set(self.start*R/s.total,min(1,(self.start+self.span())*R/s.total))
    c.delete('all');self.rect={};self.hdr={}
    def box(x,y,u,v,col,edge='',width=1):c.create_rectangle(x,y,u,v,fill=col,outline=edge,width=width)
    def tx(x,y,t,col=DIM,size=9):c.create_text(x,y,text=t,fill=col,anchor='w',font=('Microsoft YaHei UI',size))
    step=next((a for a in [.1,.2,.5,1,2,5,10,15,30,60,120,300,600,1200,3600] if a*self.scale>62),7200)
    row=(h-30)/9.5
    y=30
    for bus in LANES:
        end=y+row*(2.5 if bus=='SFX' else 2 if bus in regions.BEDS else 1)
        self.hdr[bus]=(y,end)
        box(0,y,w,end,('#1b212e' if self.bus()==bus else '#151a24'),EDGE);y=end
    for j in range(math.ceil(self.start/step),math.ceil((self.start+self.span())/step)+1):
        t=j*step;x=self.x(t*R);c.create_line(x,24,x,h,fill='#2b3342')
        tx(x+4,14,stamp(t*R)[:7 if step<1 else 5])
    visible=[]
    for it in list(s.items.values()):
        if not s.visible(it):continue
        at=s.at(it);x=self.x(at);u=max(x+7,self.x(at+it.end-it.at))
        if u<L or x>w:continue
        visible.append((x,u,it))
    stacks={b:[] for b in LANES};clips=[]
    for x,u,it in sorted(visible,key=lambda z:z[0]):
        b=it.bus;ends=stacks[b];sub=next((i for i,t in enumerate(ends) if t<=x+.5),len(ends))
        if sub==len(ends):ends.append(u)
        else:ends[sub]=u
        clips.append((x,u,it,sub))
    for x,u,it,sub in sorted(clips,key=lambda z:z[2].key==self.key):
        b=it.bus;yy,ee=self.hdr[b];hh=(ee-yy-6)/len(stacks[b]);y=yy+4+sub*hh;v=y+hh-2
        a=max(L,x);end=min(w,u-1);col=COL[b];chosen=it.key==self.key
        if end<=a:continue
        self.rect[it.key]=(a,y,end,v)
        muted=s.trims.get(b,{}).get('mute') or s.solo and b not in s.solo
        if muted:col='#616b7b'
        box(a,y,end,v,blend(col,.45 if chosen else .21),FG if chosen else blend(col,.64),2 if chosen else 1)
        width=end-a;env=s.wave.get(it.key)
        if width>10 and hh>=27 and (env or b in ('BGM','AMB')):
            mid=(v+y+14)/2
            for j in range(int(a)+3,int(end)-2,3):
                if b in ('BGM','AMB'):
                    block,rpos=divmod(max(0,self.frame(j)-it.at+s.region(it)['offset']),CHUNK)
                    wave=s.bed_wave.get((it.key,block))
                    if not wave:continue
                    value=wave[int(rpos*len(wave)/CHUNK)]
                else:value=env[min(len(env)-1,int((j-x)*len(env)/(u-x)))]
                r=max(.65,value**.63*(hh-21)*.47)
                c.create_line(j,mid-r,j,mid+r,fill=blend(col,.86),width=2)
        if width>17 and hh>=14:
            title=s.label(it).split('/')[-1] if b=='BGM' else s.label(it)
            tx(a+4,y+min(10,hh/2),title[:max(1,int((width-6)/14))],FG if chosen else col,9)
        if b in regions.BEDS:self.envelope(it,x,u,self.rect[it.key])
    box(0,0,L,30,PANEL);tx(11,14,'轨道',FG);tx(94,14,'静音  独听')
    for b,(y,v) in self.hdr.items():
        box(0,y,L,v,'#303649' if self.key==b else PANEL,EDGE);box(0,y,4,v,COL[b])
        mid=(v+y)/2;tx(10,mid-7,LANES[b],FG,10)
        ctrl=s.trims.get(b,{})
        if v-y>=39:tx(10,mid+12,f"{ctrl.get('db',0):+.1f} dB",DIM,8)
        for z,letter,on,col in [(96,'M',ctrl.get('mute'), '#b24f61'),(130,'S',b in s.solo,'#967127')]:
            box(z,mid-13,z+28,mid+13,col if on else EDGE);tx(z+8,mid,letter,FG)
    self.playhead()
 def bus(self):return self.key if isinstance(self.key,str) else self.s.items[self.key].bus
 def select(self,key):
    self.key=key;s=self.s;it=s.items.get(key);b=self.bus()
    ctrl=s.ctrl(it) if it else s.trims.get(b,{})
    self.setting=True
    for k,v in self.vars.items():v.set(ctrl.get(k,0))
    self.setting=False
    self.name.config(text=(s.label(it)[:13] if it else LANES[b]+' · 全轨'),fg=COL[b])
    self.swap.config(state='normal' if it and it.event and b!='BREATH' else 'disabled')
    self.desc.config(text=(stamp(s.at(it))+'    '+(s.changes.get(key,{}).get('replace',(None,it.event[2]))[1] if it.event else it.name)) if it else LANES[b]+'   /   整轨增益与左右平衡')
    self.msg('拖动音效改变落点，方向键微调 10 毫秒。单击轨名调整全轨。M 静音会导出，S 独听仅用于试听。')
    if it and b in regions.BEDS:
        self.region_info(s.region(it))
        self.msg('拖片身移动，左右边裁剪，白三角控制淡入淡出。点黄线加点，拖点调音量，右键删点。')
    self.draw()
 def move(self,k):
    n=round(self.vars[k].get(),1)
    self.readouts[k].config(text=(f'{n:+.1f} dB' if k=='db' else '居中' if n==0 else ('左' if n<0 else '右')+str(int(abs(n)))))
    if not self.setting and not self.busy:self.s.change(self.key,**{k:n});self.dirty=True
 def down(self,e):
    if self.busy:return
    self.cv.focus_set()
    if e.x<self.L:
        for b,(y,v) in self.hdr.items():
            if y<=e.y<v:
                if 96<=e.x<125:
                    self.s.checkpoint();self.s.change(b,mute=not self.s.trims.get(b,{}).get('mute'));self.dirty=True
                elif 130<=e.x<160:self.s.solo.symmetric_difference_update({b})
                self.select(b);return
        return
    for k,(x,y,u,v) in reversed(list(self.rect.items())):
        if x<=e.x<=u and y<=e.y<=v:
            self.select(k);it=self.s.items[k];self.s.focus=it.i;self.s.wake.set()
            if it.bus in regions.BEDS:self.bed_press(it,e,(x,y,u,v))
            elif it.bus in SHOTS:self.drag=(k,e.x,self.s.at(it),False)
            return
    self.s.seek(self.frame(e.x));self.playhead()
 def motion(self,e):
    if self.busy:return
    if self.bdrag:return self.bed_motion(e)
    if not self.drag:return
    k,x,p,moved=self.drag
    if not moved and abs(e.x-x)<3:return
    if not moved:self.s.checkpoint();self.drag=(k,x,p,True)
    at=p+round((e.x-x)*R/self.scale)
    if self.snap.get():at=round(at/2400)*2400
    self.s.change(k,at=at);self.dirty=True
    self.desc.config(text=stamp(self.s.at(self.s.items[k]))+f'    移动 {(at-p)/R:+.3f} 秒');self.draw()
 def up(self,e):
    if self.bdrag:self.bdrag=None;self.select(self.key);return
    if self.drag and self.drag[3]:self.select(self.key)
    self.drag=None
 def double(self,e):
    if e.x>=self.L and e.y>30 and not self.busy:
        self.down(e)
        if self.bus() not in regions.BEDS:self.audition()
 def nudge(self,d):
    if self.in_entry():return
    if self.busy:return 'break'
    it=self.s.items.get(self.key)
    if it and it.bus in regions.BEDS:
        self.s.checkpoint();self.s.set_region(it.key,regions.move(self.s.region(it),'move',it.at+d*240,self.s.total));self.dirty=True;self.select(it.key)
    elif it and it.bus in SHOTS:
        self.s.checkpoint();self.s.change(self.key,at=self.s.at(it)+d*240);self.dirty=True;self.select(self.key)
    else:self.jump(self.s.pos+d*R)
    return 'break'
 def back(self,redo):
    if not self.busy and not self.in_entry():
        self.s.undo(redo);self.dirty=True
        if self.key in self.s.items and not self.s.visible(self.s.items[self.key]):self.key=self.bus()
        self.select(self.key)
 def reset(self):
    if self.busy:return
    s=self.s;s.checkpoint()
    with s.lock:
        if isinstance(self.key,str):s.trims.pop(self.key,None)
        else:
            if self.key in s.added:s.changes[self.key].update(ctrl={})
            else:s.changes[self.key]={'ctrl':{}}
            s.sync_beds()
            s.invalidate(self.key)
    self.dirty=True;self.select(self.key)
 def unsolo(self):self.s.solo.clear();self.draw()
 def jump(self,p):
    self.s.seek(p);self.start=max(0,p/R-self.span()*.2);self.draw()
 def toggle(self):
    if self.busy:return
    if self.s.player:self.s.player=False
    else:
        try:self.s.play()
        except Exception as exc:self.msg('试听设备不可用 · '+str(exc))
    self.playhead()
 def audition(self):
    if self.busy:return
    it=self.s.items.get(self.key)
    if it:self.jump(max(0,self.s.at(it)-int(.45*R)))
    else:
        places=[self.s.at(q) for q in self.s.items.values() if q.bus==self.key]
        if not places:self.msg('这一轨在当前章节没有声音');return
        self.jump(max(0,min((x for x in places if x>=self.s.pos),default=min(places))-int(.45*R)))
    if not self.s.player:self.toggle()
 def replace(self):
    if self.busy:return
    s=self.s;it=s.items[self.key];b=it.event[0];slot=s.label(it)
    top=tk.Toplevel(self.win);top.title('替换素材');top.geometry('710x500');top.transient(self.win);top.grab_set();top.configure(bg=PANEL)
    slots=[k for (bus,k),g in cue.SLOTS.items() if b==bus and (self.private or g!='NSFW') and bus_for_safe(bus,k)==it.bus]
    selector=ttk.Combobox(top,values=slots,state='readonly');selector.set(slot);selector.pack(fill='x',padx=14,pady=8)
    term=tk.StringVar();ttk.Entry(top,textvariable=term).pack(fill='x',padx=14)
    listing=tk.Listbox(top,bg=BG,fg=FG,selectbackground=ACC,bd=0,highlightthickness=0,exportselection=False,font=('Microsoft YaHei UI',10))
    listing.pack(fill='both',expand=True,padx=14,pady=8)
    choices=[];index=take_index.Selection(cue.LIB)
    def refresh(*_):
        choices.clear();listing.delete(0,'end')
        for p in cue.files(b,selector.get()):
            if term.get().strip().lower() in p.name.lower() and index.allowed(p):
                choices.append(p.name);listing.insert('end',p.name)
        if choices:listing.selection_set(0)
    def close():top.destroy();self.win.grab_set()
    def apply(play=False):
        if not listing.curselection():return
        f=choices[listing.curselection()[0]];s.checkpoint()
        s.change(it.key,replace=(selector.get(),f));self.dirty=True;close();self.select(it.key)
        if play:self.audition()
    bar=tk.Frame(top,bg=PANEL,pady=10,padx=10);bar.pack(fill='x')
    button(bar,'替换并试听',lambda:apply(True),ACC);button(bar,'仅替换',apply);button(bar,'取消',close)
    label(bar,'上方输入框可筛选文件名',DIM,9)
    listing.bind('<Double-Button-1>',lambda e:apply(True));selector.bind('<<ComboboxSelected>>',refresh)
    term.trace_add('write',refresh);top.protocol('WM_DELETE_WINDOW',close);refresh()
 def tick(self):
    s=self.s
    if not self.win.winfo_exists():return
    if not self.busy:
        if not s.errors.empty():self.msg('读取失败 · '+s.errors.get()[:125])
        if not self.drag and s.player and not self.start<=s.pos/R<self.start+self.span():
            self.start=max(0,s.pos/R-.3);self.draw()
        view=(len(s.wave),len(s.bed_wave),len(s.loaded),s.revision)
        if view!=self.lastview and not self.drag and not self.bdrag:
            self.draw();self.lastview=view
            if self.key in s.items:
                it=s.items[self.key]
                self.desc.config(text=stamp(s.at(it))+'    '+(s.changes.get(self.key,{}).get('replace',(None,it.event[2]))[1] if it.event else it.name))
                if self.key in s.items and self.bus() in regions.BEDS:self.region_info(s.region(s.items[self.key]))
        else:self.playhead()
    self.win.after(65,self.tick)
 def exit(self):
    if self.busy:return
    self.s.player=False
    if self.dirty and not messagebox.askyesno('退出多轨编辑','放弃未应用的修改？',parent=self.win):return
    self.s.close();self.win.destroy()
 def save(self,export):
    if self.busy:return
    self.cv.focus_set()
    self.s.player=False;self.busy=True;w=self.win;w.configure(cursor='watch');self.msg('正在复用缓存合成编辑版…')
    q=queue.Queue();begin=time.perf_counter()
    def work():
        try:q.put(('ok',self.s.build(lambda i,n:q.put(('step',f'重混 {i} / {n} · 人声和龙套均复用缓存')))))
        except Exception as e:q.put(('error',str(e)))
    def poll():
        while not q.empty():
            k,data=q.get()
            if k=='step':self.msg(data);continue
            if k=='ok':
                dest,d=data
                try:self.commit(dest,d,time.perf_counter()-begin)
                except Exception as e:k='error';data=str(e)
            if k=='error':
                self.busy=False;w.configure(cursor='');messagebox.showerror('未能应用多轨修改',data,parent=w);return
            self.s.close();w.destroy()
            if export:w.master.after(60,self.export)
            return
        w.after(70,poll)
    threading.Thread(target=work,daemon=True).start();poll()
def bus_for_safe(b,k):
    from mix_levels import bus_for
    return bus_for(b,k)
def open_editor(parent,path,data,tape,pos,commit,export,private):
    args=(parent,path,data,tape,pos,commit,export,private)
    if not any(tape.factors[k]!=1 for k in set(tape.speakers[:len(tape.times)])):
        ed=Editor(*args);ed.win.editor=ed;return ed.win
    from desk_session import timed
    from role_patch import relocate
    wait=tk.Toplevel(parent);wait.title('多轨编辑');wait.transient(parent);wait.configure(bg=PANEL)
    status=label(wait,'正在同步主窗口语速…');status.pack_configure(padx=18,pady=22)
    wait.grab_set();q=queue.Queue();cancel=threading.Event()
    def stop():cancel.set();wait.destroy()
    wait.protocol('WM_DELETE_WINDOW',stop)
    def progress(i,n):
        if cancel.is_set():raise InterruptedError()
        q.put(('progress',f'同步语速  {i+1} / {n} 段'))
    def work():
        try:q.put(('ready',timed(path,data,tape.rates,progress)))
        except Exception as e:q.put(('failed',str(e)))
    def check():
        while not q.empty():
            mode,value=q.get()
            if mode=='progress':status.config(text=value);continue
            if mode=='failed':wait.destroy();messagebox.showerror('无法同步语速',value,parent=parent);return
            try:
                now=relocate(pos,data['bounds'],value['bounds'])
                wait.withdraw()
                ed=Editor(parent,path,data,tape,now,commit,export,private,value)
                ed.win.editor=ed
                ed.win.bind('<Destroy>',lambda e:wait.destroy() if e.widget==ed.win and wait.winfo_exists() else None,add='+')
                wait.editor=ed
            except Exception as e:wait.destroy();messagebox.showerror('多轨编辑',str(e),parent=parent)
            return
        wait.after(50,check)
    threading.Thread(target=work,daemon=True).start();check();return wait

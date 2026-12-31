import os,sys,re,queue,threading,multiprocessing as mp,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
STYLE='用甜美清亮的成年女性声音自然朗读，语气轻快、亲切，略带俏皮感。根据标点自然换气，随情节调整语气，不要夸张，不添加文字。'
ROLES=[
('糖梨 · 清甜自然','Vivian',STYLE),
('柚子 · 元气满满','Vivian','明亮饱满，字头干净，笑着说话，节奏轻快有弹性。重音落在动词上，句尾轻扬后收住，不要喊叫。'),
('桃桃 · 俏皮吐槽','Vivian','像在跟熟悉的朋友分享一件趣事。叙述略快，转折前停一拍，反问带笑，落句干脆。'),
('晴夏 · 甜酷直率','Vivian','清亮利落，气息稳定，语气自信，略带一点俏皮的锋芒。情绪通过重音体现，句尾不要拖长。'),
('茉莉 · 甜柔长读','Serena','音色细腻，温暖甜润，语调自然起伏。用舒适的中等语速讲故事，叙述平稳，对话亲切，避免过度表演。'),
('晚星 · 夜读陪伴','Serena','温柔安静，音量均匀，语速稍慢，声音清晰有实感。自然停顿，轻柔收尾，不用耳语。'),
('云舒 · 温柔知性','Serena','清晰从容，声音温润，语速适中。每句话只突出一个重点，段落结尾平稳下落，像在读一封信。'),
('小满 · 惊喜雀跃','Ono_Anna','清脆轻盈，带一点意外的惊喜。起句柔和，重点词轻轻跳起，句尾利落，像刚发现旅行中的美景。'),
('铃音 · 动漫元气','Ono_Anna','轻盈明快，像开朗的成年动画女主角。节奏有快慢变化，笑意明显，灵动活泼，咬字自然，不用尖嗓。'),
('知夏 · 灵动对白','Ono_Anna','自然口语，声音明亮，接话敏捷。问句轻轻上扬，陈述句快速回落。收敛夸张情绪，保留轻快感。'),
('初雪 · 暖甜治愈','Sohee','音色温暖柔甜，语气真诚，像在鼓励一位好朋友。情绪细腻，轻重有别，尾音柔和但不拖沓。'),
('诗雨 · 细腻叙事','Sohee','用有画面感的温暖声音讲故事，情绪从容，语调随剧情变化，留出短暂呼吸，避免哭腔。')]
def role_style(index):
    return ROLES[index][2] if not index else '请用成年女性声线，以清晰普通话忠实朗读原文。'+ROLES[index][2]
END=r'[。！？!?；;…]+[”’」』）】"\']*|(?<!\d)\.(?!\d)[”’"\']*'
SOFT=r'[，、：,:]+[”’」』）】"\']*|\s+'

def plan(text,buffer=0):
    paras=[p.strip() for p in text.splitlines() if p.strip()]
    weight=sum(map(len,paras))
    if not weight:return [],0,set()
    mid=weight/(2 if buffer==1 else 3)
    boundaries=[];n=0
    for p in paras[:-1]:
        n+=len(p);boundaries.append(n)
    cut=min(boundaries,key=lambda n:abs(n-mid),default=None)
    if cut is None or abs(cut-mid)>weight*(.18 if buffer==1 else .075):
        start=0
        for p in paras:
            if start<mid<start+len(p):
                for pat in (END,SOFT):
                    pts=[start+m.end() for m in re.finditer(pat,p) if (.25 if buffer==1 else .17)*weight<=start+m.end()<=(.75 if buffer==1 else .55)*weight]
                    if pts:
                        cut=min(pts,key=lambda i:abs(i-mid));break
                else:
                    if len(p)>94:cut=round(mid)
                    elif boundaries:cut=min(boundaries,key=lambda n:abs(n-mid))
                break
            start+=len(p)
    if cut is None:cut=weight
    parts=[];ends=set();first=0;n=0
    for p in paras:
        stop=n+len(p)
        pieces=[p[:cut-n],p[cut-n:]] if n<cut<stop else [p]
        for piece in pieces:
            n+=len(piece)
            s=piece.strip();pos=0
            while pos<len(s):
                cap=min(pos+94,len(s))
                if cap<len(s):
                    for pat in (END,SOFT):
                        pts=[m.end() for m in re.finditer(pat,s[pos:cap]) if m.end()>=12]
                        if pts:
                            cap=pos+pts[-1];break
                block=s[pos:cap].strip()
                if block:parts.append(block)
                pos=cap
            if n==cut:first=len(parts)
        ends.add(len(parts)-1)
    return parts,1 if buffer==2 else (first or len(parts)),ends

def load(fast=True):
    import torch
    if not torch.cuda.is_available():raise RuntimeError('未检测到可用的 NVIDIA CUDA 显卡。请检查驱动或重启电脑。')
    if fast:
        from faster_qwen3_tts import FasterQwen3TTS
        return FasterQwen3TTS.from_pretrained(str(ROOT/'model'),device='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa',backend='torch',max_seq_len=2048,local_files_only=True)
    from qwen_tts import Qwen3TTSModel
    return Qwen3TTSModel.from_pretrained(str(ROOT/'model'),device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True)

def synth(model,line,voice,style):
    import numpy as np
    wavs,sr=model.generate_custom_voice(text=line,speaker=voice,language='Chinese',instruct=style,max_new_tokens=min(1600,max(160,len(line)*14+100)))
    samples=np.asarray(wavs[0],dtype='float32').reshape(-1)
    if samples.size<sr*.04 or not np.isfinite(samples).all():raise ValueError('模型没有返回有效音频')
    return samples,int(sr)

def smooth(x,sr,pause):
    import numpy as np
    # Keep quiet consonants, shorten only excess edge silence.
    nz=np.flatnonzero(np.abs(x)>0.001)
    if not len(nz):return x
    edge=int(sr*.055)
    x=x[max(0,nz[0]-edge):nz[-1]+edge+1].copy()
    ramp=min(len(x)//2,int(sr*.004))
    if ramp:
        fade=np.linspace(0,1,ramp,dtype='float32')
        x[:ramp]*=fade;x[-ramp:]*=fade[::-1]
    return np.pad(x,(0,int(sr*pause))) if pause else x

def worker(jobs,events,go,kind,early=None):
    try:
        import sounddevice as sd
        from contextlib import ExitStack
        from concurrent.futures import ThreadPoolExecutor
        from collections import OrderedDict
        import engines,numpy as np
        pool=ThreadPoolExecutor(max_workers=1)
        model=pool.submit(engines.create,kind).result()
        cache=OrderedDict()
        used=0
        events.put(('ready',kind))
        while True:
            parts,first,ends,voice,style=jobs.get()
            if not parts:
                pool.submit(model.batch,['你好。'],voice,style).result()
                events.put(('done',1))
                continue
            seconds=elapsed=hits=cursor=0
            pending={}
            def render(text):
                nonlocal seconds,elapsed,hits,cursor,used
                i=cursor;cursor+=1
                assert parts[i]==text
                key=(voice,style,text)
                if i in pending:
                    return pending.pop(i)
                if key in cache:
                    cache.move_to_end(key)
                    hits+=1
                    events.put(('speed',(seconds,elapsed,hits)))
                    return cache[key]
                stop=min(first if i<first else len(parts),i+32)
                candidates=[j for j in range(i,stop) if j not in pending and (voice,style,parts[j]) not in cache]
                candidates.sort(key=lambda j:abs(len(parts[j])-len(text)))
                ids=candidates[:model.width]
                start=time.perf_counter()
                chunks=pool.submit(model.batch,[parts[j] for j in ids],voice,style).result()
                elapsed+=time.perf_counter()-start
                for j,(x,sr) in zip(ids,chunks,strict=True):
                    x=np.asarray(x,dtype='float32').reshape(-1)
                    if sr<=0 or x.size<sr*.04 or not np.isfinite(x).all() or abs(x).max()<.0001:
                        raise ValueError('无效音频，请切换引擎重试。')
                    seconds+=len(x)/sr
                    pending[j]=(x,int(sr))
                    k=(voice,style,parts[j])
                    if k in cache:used-=cache.pop(k)[0].nbytes
                    cache[k]=pending[j];used+=x.nbytes
                    while used>96*1024*1024 or len(cache)>128:
                        used-=cache.popitem(last=False)[1][0].nbytes
                events.put(('speed',(seconds,elapsed,hits)))
                return pending.pop(i)

            for i,text in enumerate(parts):
                x,sr=render(text)
                if sr!=24000:
                    from scipy.signal import resample_poly
                    x=resample_poly(x,24000,sr)
                gap=0 if i==len(parts)-1 else (.19 if i in ends else (.065 if re.search(END+'$',parts[i]) else .012))
                events.put(('audio',(i,smooth(x,24000,gap).astype('float32',copy=False))))
            events.put(('done',0))
    except Exception as e:
        events.put(('error',type(e).__name__+'  '+str(e)[:600]))

def main():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from tkinter.scrolledtext import ScrolledText
    w=tk.Tk();w.title('听笺 Turbo V3  ·  随点重听  ·  逐字高亮  ·  Qwen3-TTS 1.7B');w.geometry('960x820');w.minsize(790,670)
    w.configure(bg='#f5f4fa')
    font='Microsoft YaHei UI'
    w.option_add('*Font',(font,10))
    def row():
        f=tk.Frame(w,bg='#f5f4fa');f.pack(fill='x',padx=24,pady=6);return f
    def label(f,s,**kw):
        a=tk.Label(f,text=s,bg='#f5f4fa',fg='#312947',**kw);a.pack(side='left');return a
    def btn(f,title,cmd,primary=False):
        b=tk.Button(f,text=title,command=cmd,bg='#5942b0' if primary else '#e7e4f1',fg='white' if primary else '#312947',relief='flat',padx=13,pady=6,cursor='hand2')
        b.pack(side='left',padx=(0,8));return b
    h=row();label(h,'听笺 V3',font=(font,20,'bold'));label(h,'    Qwen3-TTS   /   1.7B     ·     本地朗读')
    f=row();voice=ttk.Combobox(f,state='readonly',width=30,values=[name+'  /  '+speaker for name,speaker,_ in ROLES]);voice.current(0);voice.pack(side='left',padx=(0,14))
    mode=ttk.Combobox(h,state='readonly',width=20,values=['自动 · 双引擎','短文 · audio.cpp','长文 · Triton × 8','兼容 · 原版推理'])
    mode.current(0);mode.pack(side='right')
    def insert_file():
        path=filedialog.askopenfilename(filetypes=[('文本','*.txt *.md'),('所有文件','*.*')])
        if not path:return
        try:
            b=Path(path).read_bytes()
            for enc in ('utf-8-sig','utf-16' if b[:2] in (b'\xff\xfe',b'\xfe\xff') else 'gb18030','gb18030'):
                try:s=b.decode(enc);break
                except UnicodeError:continue
            else:raise ValueError('请将文件保存为 UTF-8 文本')
            box.delete('1.0','end');box.insert('1.0',s)
        except Exception as e:messagebox.showerror('无法打开',str(e))
    btn(f,'打开 TXT',insert_file);btn(f,'试听',lambda:start('猜猜看，今天我带了什么回来？是你最喜欢的草莓蛋糕！'),False)
    btn(f,'清空',lambda:box.delete('1.0','end'))
    f=row()
    label(f,'开播时机   ')
    buffer=ttk.Combobox(f,state='readonly',width=22,values=['合成约 1/3 后播放','合成约 1/2 后播放','首段完成即播放'])
    buffer.current(0);buffer.pack(side='left',padx=(0,14))
    btn(f,'提前预热',lambda:start(warm=True))
    label(f,'   静音预热，空白时自动模式预热长文引擎。')
    f=row();label(f,'语气   ');style=tk.Entry(f,relief='flat',bg='white',fg='#453c60');style.insert(0,STYLE);style.pack(side='left',fill='x',expand=True,ipady=6)
    def select_role(event=None):
        style.delete(0,'end')
        style.insert(0,role_style(voice.current()))
        style.xview_moveto(0)
        status.set('已选择 '+voice.get()+'，下次播放生效。')
    voice.bind('<<ComboboxSelected>>',select_role)
    f=row();label(f,'双击已合成文字即可重听　·　浅紫底可播放　·　绿底已读　·　紫底正在读')
    status=tk.StringVar(value='就绪  ·  首次朗读会加载模型，停止并释放后可继续使用 ComfyUI。')
    bottom=tk.Frame(w,bg='#f5f4fa');bottom.pack(side='bottom',fill='x',padx=24,pady=12)
    tk.Label(bottom,textvariable=status,bg='#f5f4fa',fg='#5d4d86',anchor='w').pack(fill='x',pady=7)
    controls=tk.Frame(bottom,bg='#f5f4fa');controls.pack(fill='x')
    box=ScrolledText(w,wrap='char',font=(font,12),relief='flat',padx=18,pady=14,spacing3=7,undo=True,exportselection=False)
    box.pack(fill='both',expand=True,padx=24)
    speed=tk.StringVar(value='首次推理需要预热，同一窗口连续朗读可复用模型。')
    tk.Label(bottom,textvariable=speed,bg='#f5f4fa',fg='#312947',anchor='w').pack(fill='x')
    def change_engine(event):
        release()
        engine_label.set(mode.get())
        speed.set('已切换引擎，下次朗读时加载。')
    mode.bind('<<ComboboxSelected>>',change_engine)
    proc=events=go=jobs=early=None
    detail=tk.StringVar(value='默认约 1/3 自动开播。首段就绪后可点「立即开播」，其余段落继续合成。')
    tk.Label(bottom,textvariable=detail,bg='#f5f4fa',fg='#5942b0',anchor='w').pack(fill='x')
    current=0
    engine_name=['自动','audio.cpp','Triton × 8','兼容']
    engine_label=tk.StringVar(value='自动选择 · 短文用 audio.cpp，长文用 Triton 八段并行')
    tk.Label(bottom,textvariable=engine_label,bg='#f5f4fa',fg='#386557',anchor='w').pack(fill='x')
    parts=[];active=False;paused=False;last=''
    import bisect
    from playback import Replay,RATE
    tape=None;spans=[];playing=False;started=False;position=0;origin=None;rendering=False
    target=1;drag=None;follow_until=0;seeking=False
    box.tag_configure('rendered',foreground='#413675',background='#f2efff',underline=True)
    box.tag_configure('heard',foreground='#115641',background='#d6f3e4',underline=False)
    box.tag_configure('saying',foreground='white',background='#6541c2',underline=False)
    box.tag_raise('sel')
    bar=tk.Frame(bottom,bg='#f5f4fa');bar.pack(fill='x',before=controls,pady=4)
    clock=tk.StringVar(value='00:00 / 00:00')
    btn(bar,'从头重听',lambda:seek(0))
    tk.Label(bar,textvariable=clock,fg='#493d72',bg='#f5f4fa').pack(side='right')
    line=tk.Canvas(bar,bg='#f5f4fa',height=30,highlightthickness=0,cursor='hand2')
    line.pack(side='left',fill='x',expand=True,padx=10)
    def stamp(n):
        t=n//RATE
        return f'{t//60:02}:{t%60:02}'
    def draw(event=None):
        total=tape.bounds[-1] if tape else 0
        show=position if drag is None else drag
        clock.set(stamp(show)+' / '+stamp(total))
        width=max(1,line.winfo_width()-16)
        x=8+width*min(1,show/max(1,total))
        line.delete('all')
        line.create_line(8,15,width+8,15,width=6,fill='#d7d0ea',capstyle='round')
        line.create_line(8,15,x,15,width=6,fill='#6541c2',capstyle='round')
        line.create_oval(x-6,9,x+6,21,fill='#6541c2',outline='')
    def slide(ev):
        nonlocal drag
        if tape and tape.times:
            drag=int(tape.bounds[-1]*max(0,min(1,(ev.x-8)/max(1,line.winfo_width()-16))))
            draw()
    def drop(ev):
        nonlocal drag
        if drag is not None:
            p=drag;drag=None;seek(p)
    line.bind('<Configure>',draw)
    line.bind('<Button-1>',slide);line.bind('<B1-Motion>',slide);line.bind('<ButtonRelease-1>',drop)
    def seek(pos):
        nonlocal playing,paused,started,position,last,follow_until,seeking
        if not tape or not tape.times:return
        position=max(0,min(int(pos),tape.bounds[-1]-1))
        playing=started=True;paused=False;seeking=True;follow_until=0
        nowbtn.config(state='disabled');pausebtn.config(text='暂停')
        last='正在定位…';status.set(last);draw()
        tape.command('seek',position)
    def index(i,k):return box.index(f'{spans[i][0]} + {k} chars')
    def jump(ev):
        if not tape or not spans:return
        loc=box.index(f'@{ev.x},{ev.y}')
        for i,(a,b) in enumerate(spans[:len(tape.times)]):
            if box.compare(a,'<=',loc) and box.compare(loc,'<',b):
                k=len(box.get(a,loc))
                seek(tape.bounds[i]+max(0,tape.times[i][k]-1200))
                return 'break'
    box.bind('<Double-Button-1>',jump)
    def scrolling(ev):
        nonlocal follow_until
        follow_until=time.monotonic()+5
    box.bind('<MouseWheel>',scrolling,add='+')
    box.vbar.bind('<Button-1>',scrolling,add='+')
    def reset_tags():
        for tag in ('heard','saying','rendered'):box.tag_remove(tag,'1.0','end')
    def edited(ev=None):
        nonlocal spans
        if box.edit_modified():
            spans=[];reset_tags();box.edit_modified(False)
    box.edit_modified(False);box.bind('<<Modified>>',edited)
    def locate(txt,base):
        nonlocal spans
        reset_tags();spans=[];box.edit_modified(False)
        if base is None:return
        p=0;loc=box.index(base)
        for part in parts:
            j=txt.index(part,p)
            a=box.index(f'{loc}+{j-p} chars')
            loc=box.index(f'{a}+{len(part)} chars')
            spans.append((a,loc));p=j+len(part)
    def highlight(i,lo,hi):
        if not spans or i>=len(spans):return
        ts=tape.times[i];start=tape.bounds[i]
        a=max(0,bisect.bisect_right(ts,lo-start)-1)
        b=min(len(ts)-1,bisect.bisect_right(ts,hi-start)-1)
        if b>a:box.tag_add('heard',index(i,a),index(i,b))
        box.tag_remove('saying','1.0','end')
        if b<len(ts)-1:
            cur=index(i,b)
            box.tag_add('saying',cur,index(i,b+1))
            if time.monotonic()>follow_until and box.bbox(cur) is None:box.see(cur)
    def audio_poll():
        nonlocal last,playing,paused,position,seeking
        if not tape:return
        while True:
            try:k,x=tape.events.get_nowait()
            except queue.Empty:break
            if k=='fallback':
                engine_label.set(engine_name[current]+' · 文字时间按段内比例估算')
                continue
            if k=='located':seeking=False;continue
            if seeking:continue
            if k=='heard':
                i,lo,position=x
                highlight(i,lo,position)
                last=f'正在播放  {i+1} / {len(tape.times) if tape.complete else len(parts)}   ·   双击已合成文字可重听'
                draw()
            if k=='wait':last='等待下一段合成，可拖动进度条回听'
            if k in ('end','sound_error'):
                playing=paused=False
                pausebtn.config(text='暂停')
                box.tag_remove('saying','1.0','end')
                last='朗读完成 · 双击文字或拖动进度条重听' if k=='end' else '播放失败，可重试：'+x
            if not paused:status.set(last)

    def release():
        nonlocal proc,active,paused,playing
        if tape:
            tape.complete=True
            tape.command('pause')
            playing=False;box.tag_remove('saying','1.0','end')
        if proc is not None:
            if proc.is_alive():proc.terminate()
            proc.join(1)
            if proc.is_alive():proc.kill();proc.join(2)
            proc=None
        nowbtn.config(state="disabled")
        engine_label.set('已释放 · '+mode.get())
        active=paused=False;buffer.config(state='readonly');mode.config(state='readonly');pausebtn.config(text='暂停');detail.set('');status.set('已停止并释放显存，已合成部分仍可重听')
    def start(txt=None,warm=False,base=None):
        nonlocal proc,events,go,jobs,parts,active,paused,last,current,early
        nonlocal tape,position,started,playing,target,drag,seeking
        if active or playing:status.set('请先停止当前朗读，再启动新任务。');return
        if txt is None:
            base='sel.first' if box.tag_ranges('sel') else '1.0'
            txt=box.get(base,'sel.last' if base=='sel.first' else 'end-1c')
        newparts,first,ends=plan(txt,buffer.current())
        if not newparts and not warm:status.set('请先输入文章或打开 TXT 文件');return
        parts=newparts
        import engines
        chosen=engines.select(parts,mode.current())
        if warm:parts,first,ends=[],0,set()
        elif not parts:status.set('请先输入文章或打开 TXT 文件');return
        if current!=chosen and proc is not None:release()
        if not warm:
            if tape:tape.close()
            tape=Replay();started=playing=seeking=False;position=0;drag=None;target=first
            locate(txt,base);draw()
        current=chosen
        engine_label.set(('自动选择 · ' if not mode.current() else '已指定 · ')+engine_name[current])
        if proc is None or not proc.is_alive():
            jobs=mp.Queue();events=mp.Queue();go=mp.Event();early=mp.Event()
            proc=mp.Process(target=worker,args=(jobs,events,go,current,early),daemon=True);proc.start()
            last='正在将模型加载到显卡…'
        else:last='准备合成开播所需段落…'
        early.clear();nowbtn.config(state='disabled')
        buffer.config(state='disabled')
        mode.config(state='disabled')
        speed.set('等待合成，首次使用极速模式需要捕获 CUDA 图…' if current==2 else '等待合成…')
        detail.set(f'本次共 {len(parts)} 段，预先合成 {first} 段');active=True;paused=False;go.set();status.set(last)
        if warm:
            last='正在静音预热…';status.set(last);detail.set('预热完成后即可开始朗读')
        jobs.put((parts,first,ends,ROLES[voice.current()][1],style.get().strip() or role_style(voice.current())))
    def listen_now():
        seek(0)
    def toggle():
        nonlocal paused
        if not playing:return
        paused=not paused
        tape.command('pause' if paused else 'resume')
        status.set('已暂停' if paused else last)
        pausebtn.config(text='继续' if paused else '暂停')
    def poll():
        nonlocal active,last,paused
        if proc is not None:
            try:
                while True:
                    kind,x=events.get_nowait()
                    if kind=='error':
                        release()
                        if current!=3:
                            mode.current(3)
                            x+='\n已切至兼容模式，请重新点击朗读。'
                        status.set('朗读失败，请查看提示');messagebox.showerror('朗读失败',x);break
                    if kind=='ready' and parts:last='准备合成开播所需段落…'
                    if kind=='speed':
                        secs,elapsed,hits=x
                        ratio=f'{secs/elapsed:.2f} 倍实时' if elapsed else '已复用缓存'
                        speed.set(f'{ratio}   ·   新合成 {secs:.1f} 秒音频   ·   推理 {elapsed:.1f} 秒   ·   复用 {hits} 段')
                    if kind=='audio':
                        i,x=x
                        tape.add(parts[i],x);draw()
                        if spans:box.tag_add('rendered',*spans[i])
                        if not started:
                            last=f'开播前已合成 {i+1} / {target} 段，可立即开播'
                            if i+1>=target:seek(0)
                            else:nowbtn.config(state='normal')
                        detail.set(f'已合成 {i+1} / {len(parts)} 段 · 可回听 {stamp(tape.bounds[-1])}')
                    if kind=='done':
                        nowbtn.config(state='disabled')
                        buffer.config(state='readonly')
                        active=False
                        if x:
                            last='预热完成，可开始朗读';speed.set('模型已就绪');detail.set('')
                        else:tape.complete=True
                    if not paused:status.set(last)
            except queue.Empty:pass
            if proc is not None and not proc.is_alive():release();status.set('推理进程退出，请检查显存和驱动。')
        audio_poll()
        w.after(45,poll)
    btn(controls,'开始朗读',start,True)
    btn(controls,'从光标读',lambda:start(box.get('insert','end-1c'),base='insert'))
    nowbtn=btn(controls,'立即开播',listen_now,True)
    nowbtn.config(state='disabled')
    pausebtn=btn(controls,'暂停',toggle)
    btn(controls,'停止并释放显存',release)
    w.protocol('WM_DELETE_WINDOW',lambda:(release(),tape and tape.close(),w.destroy()))
    poll();w.mainloop()
if __name__=='__main__':
    mp.freeze_support()
    main()


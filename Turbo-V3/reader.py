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

def pump(parts,first,ends,render,play,report,early=None):
    import numpy as np,tempfile
    # One job owns the spool. Large jobs spill to an auto-deleting temp file.
    with tempfile.SpooledTemporaryFile(max_size=64*1024*1024) as audio:
        lock=threading.Lock()
        ready=queue.Queue()
        def prepare(i):
            x,sr=render(parts[i])
            gap=0 if i==len(parts)-1 else (.19 if i in ends else (.065 if re.search(END+'$',parts[i]) else .012))
            data=smooth(x,sr,gap).astype('float32',copy=False).tobytes()
            with lock:
                audio.seek(0,2);offset=audio.tell();audio.write(data)
            ready.put((offset,len(data),sr))
            report('progress',(i+1,first))
        gate=threading.Event()
        def produce():
            try:
                for i in range(len(parts)):
                    prepare(i)
                    if i+1==first:gate.set()
            except Exception as e:
                ready.put(e)
            finally:gate.set()
        producer=threading.Thread(target=produce,daemon=True)
        producer.start()
        while not gate.wait(.04):
            if early is not None and early.is_set():break
        for i in range(len(parts)):
            if ready.empty():report('segment',-1)
            item=ready.get()
            if isinstance(item,Exception):raise item
            offset,length,sr=item
            with lock:
                audio.seek(offset);data=audio.read(length)
            report('segment',i)
            play(np.frombuffer(data,dtype='float32'),sr)
        producer.join()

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

            with ExitStack() as stack:
                stream=None;rate=None
                def play(x,sr):
                    nonlocal stream,rate
                    go.wait()
                    if stream is None:
                        rate=sr
                        try:sd.check_output_settings(channels=1,samplerate=sr,dtype='float32')
                        except sd.PortAudioError:rate=int(sd.query_devices(kind='output')['default_samplerate'])
                        stream=stack.enter_context(sd.OutputStream(samplerate=rate,channels=1,dtype='float32'))
                    if rate!=sr:
                        from scipy.signal import resample_poly
                        from math import gcd
                        div=gcd(rate,sr)
                        x=resample_poly(x,rate//div,sr//div).astype('float32')
                    for k in range(0,len(x),1024):
                        go.wait()
                        stream.write(x[k:k+1024])
                pump(parts,first,ends,render,play,lambda k,v:events.put((k,v)),early)
            events.put(('done',0))
    except Exception as e:
        events.put(('error',type(e).__name__+'  '+str(e)[:600]))

def main():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from tkinter.scrolledtext import ScrolledText
    w=tk.Tk();w.title('听笺 Turbo V3  ·  女声角色库  ·  分段预缓冲  ·  Qwen3-TTS 1.7B');w.geometry('950x790');w.minsize(790,670)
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
    f=row();label(f,'粘贴文章，或选中文字后只读选区。使用「从光标读」可跳到正文中间。')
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
    def release():
        nonlocal proc,active,paused
        if proc is not None:
            if proc.is_alive():proc.terminate()
            proc.join(1)
            if proc.is_alive():proc.kill();proc.join(2)
            proc=None
        nowbtn.config(state="disabled")
        engine_label.set('已释放 · '+mode.get())
        active=paused=False;buffer.config(state='readonly');mode.config(state='readonly');pausebtn.config(text='暂停');detail.set('');status.set('已停止并关闭推理进程')
    def start(txt=None,warm=False):
        nonlocal proc,events,go,jobs,parts,active,paused,last,current,early
        if active:status.set('正在朗读，换文章或声音前请先停止。');return
        if txt is None:txt=box.get('sel.first','sel.last') if box.tag_ranges('sel') else box.get('1.0','end-1c')
        parts,first,ends=plan(txt,buffer.current())
        import engines
        chosen=engines.select(parts,mode.current())
        if warm:parts,first,ends=[],0,set()
        elif not parts:status.set('请先输入文章或打开 TXT 文件');return
        if current!=chosen and proc is not None:release()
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
        nonlocal paused,last
        if not active or early is None:return
        early.set();go.set();paused=False
        pausebtn.config(text='暂停');nowbtn.config(state='disabled')
        last='正在从第一段开播…';status.set(last)
    def toggle():
        nonlocal paused
        if not active:return
        paused=not paused
        if paused:go.clear();status.set('已暂停')
        else:go.set();status.set(last)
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
                    if kind=='progress':
                        n,first=x
                        if early.is_set():
                            detail.set(f'全文已合成  {n} / {len(parts)} 段')
                        elif n<=first:
                            nowbtn.config(state='normal' if n<first else 'disabled')
                            last='合成完成即播放' if first==len(parts) else '预缓冲完成后自动开播'
                            detail.set(('全文' if first==len(parts) else '开播前')+f'已合成  {n} / {first} 段')
                        else:detail.set(f'后续内容已合成  {n-first} / {len(parts)-first} 段')
                    if kind=='segment':
                        nowbtn.config(state='disabled')
                        last='正在缓冲下一段…' if x<0 else f'正在播放  {x+1} / {len(parts)}     {parts[x][:27]}'
                    if kind=='done':
                        nowbtn.config(state='disabled')
                        buffer.config(state='readonly')
                        if x:speed.set('模型已就绪');detail.set('')
                        active=paused=False;last='预热完成，可开始朗读' if x else '朗读完成  ·  模型保持就绪，可点击释放显存';pausebtn.config(text='暂停')
                    if not paused:status.set(last)
            except queue.Empty:pass
            if proc is not None and not proc.is_alive():release();status.set('推理进程退出，请检查显存和驱动。')
        w.after(120,poll)
    btn(controls,'开始朗读',start,True)
    btn(controls,'从光标读',lambda:start(box.get('insert','end-1c')))
    nowbtn=btn(controls,'立即开播',listen_now,True)
    nowbtn.config(state='disabled')
    pausebtn=btn(controls,'暂停',toggle)
    btn(controls,'停止并释放显存',release)
    w.protocol('WM_DELETE_WINDOW',lambda:(release(),w.destroy()))
    poll();w.mainloop()
if __name__=='__main__':
    mp.freeze_support()
    main()

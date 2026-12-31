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
        if kind in (4,5):
            from cast_bridge import Fish
            model=Fish()
        else:model=pool.submit(engines.create,kind).result()
        cache=OrderedDict()
        used=0
        events.put(('ready',kind))
        while True:
            job=jobs.get()
            parts,first,ends,voice,style=job[:5]
            if kind==5 and all(line.startswith(('<|speaker:0|>','<|speaker:1|>','<|speaker:2|>')) for line in parts):voice=voice[:3]
            if kind in (4,5):events.put(('fish',pool.submit(model.prepare,voice,style).result()))
            offset=job[5] if len(job)>5 else 0
            if not parts:
                pool.submit(model.batch,['<|speaker:0|>你好。' if kind==5 else '你好。'],voice,style).result()
                events.put(('done',1))
                continue
            seconds=elapsed=hits=0;cursor=offset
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
                # Keep every completed batch contiguous for immediate checkpointing.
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

            for i,text in enumerate(parts[offset:],offset):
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
    w=tk.Tk();w.title('听笺 Turbo V3  ·  本地 AI 分角  ·  自动续听  ·  随点重听  ·  逐字高亮  ·  Qwen3-TTS + Drama 3');w.geometry('960x820');w.minsize(790,670)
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
    h=row();label(h,'听笺 V3',font=(font,20,'bold'));label(h,'    Qwen3-TTS   /   Drama 3')
    f=row();voice=ttk.Combobox(f,state='readonly',width=30,values=[name+'  /  '+speaker for name,speaker,_ in ROLES]);voice.current(0);voice.pack(side='left',padx=(0,14))
    mode=ttk.Combobox(h,state='readonly',width=24,values=['自动 · 双引擎','短文 · audio.cpp','长文 · Triton × 8','兼容 · 原版推理','Drama 3 · Fish Audio','Drama 3 · 多角色'])
    mode.current(0);mode.pack(side='right')
    import cast_plan as cp
    castrow=row()
    import voice_bank as bank
    names=[n for n,_,_ in ROLES]+cp.MALE+bank.MORE
    role_names=['旁白']+['']*15
    extra=list(bank.DEFAULT[3:])
    age_tags=['未定']*16
    locked=[False]*16
    groups=bank.GROUPS[:3]
    combos=[]
    for title,choices,default in zip(['旁白  ','   男声  ','   女声  '],groups,cp.DEFAULT):
        label(castrow,title)
        cb=ttk.Combobox(castrow,state='readonly',width=14,values=[names[i] for i in choices])
        cb.bind('<<ComboboxSelected>>',lambda e,i=len(combos):locked.__setitem__(i,True))
        cb.current(choices.index(default));cb.pack(side='left');combos.append(cb)
    castrow.pack_forget()
    def casting():return tuple(ids[c.current()] for c,ids in zip(combos,groups))+tuple(extra)
    def restore_cast(ns,vs,ages=None,locks=None):
        age_tags[:]=ages or ['未定']*16
        locked[:]=locks or [False]*16
        role_names[:]=ns
        extra[:]=vs[3:] or bank.DEFAULT[3:]
        for c,g,n in zip(combos,groups,vs):c.current(g.index(n))
    def set_roles(ns,vs,ages=None,locks=None):
        restore_cast(ns,vs,ages,locks or [True]*16)
        status.set('角色配音已更新 · 新音色在下次合成时生效')
    def edit_roles():
        bank.editor(w,role_names,casting(),names,set_roles,age_tags,locked)
    cast_btn=btn(castrow,'角色配音',edit_roles,True)
    def routed(rows):
        vs=list(casting())
        result,overflow=bank.resolve(rows,role_names,vs)
        import age_cast
        for i,n in enumerate(casting()):
            if locked[i]:vs[i]=n
        age_cast.choose(role_names,vs,result,age_tags,locked)
        restore_cast(role_names,vs,age_tags,locked)
        if overflow:detail.set('角色超出 15 人，超出者共用男女默认声线')
        return result
    def lock_cast(lock):
        infer_btn.config(state='disabled' if lock else 'normal')
        cast_btn.config(state='disabled' if lock else 'normal')
        ai_toggle.config(state='disabled' if lock else 'normal')
        for c in people:c.config(state='disabled' if lock else 'normal')
        for c in combos:c.config(state='disabled' if lock else 'readonly')
    def show_cast():
        multi=mode.current()==5
        if multi:
            castrow.pack(fill='x',before=buffer.master,padx=24,pady=5)
        else:castrow.pack_forget()
        if multi:
            voice.pack_forget()
            ai_toggle.pack(side='left',padx=8)
        else:ai_toggle.pack_forget()
        if not multi and not voice.winfo_manager():voice.pack(side='left',before=voice.master.pack_slaves()[0],padx=(0,14))
        if multi:
            style.master.pack_forget()
            peoplerow.pack(fill='x',before=hintrow,padx=24,pady=6)
        else:
            peoplerow.pack_forget()
            style.master.pack(fill='x',before=hintrow,padx=24,pady=6)
        hint.config(text='AI 识别人物、年龄及语气 · 点击「角色配音」更改标签和音色 · 手动选择优先' if multi else oldhint)
    def aliases():return [x.get().strip() for x in people]
    import novel_ai as nai
    ai_var=tk.BooleanVar(value=True)
    inflight=None;cached=None;want=None
    def ai_key():return (box.get('1.0','end-1c'),tuple(aliases()))
    def ai_cancel():
        nonlocal inflight,want
        if inflight:
            inflight.cancel()
            inflight=None;want=None
            status.set('已取消本地分角，可重新分析。')
    def ai_ready(key,callback=None):
        nonlocal inflight,cached,want
        if cached and cached[0]==key:return True
        if inflight and inflight.input==key:
            if callback:want=callback
            status.set('正在本地分角，完成后自动继续…')
            return False
        ai_cancel()
        numbered=not nai.plain(key[0])
        task=inflight=nai.Task();task.input=key;want=callback
        messages=queue.Queue()
        status.set('正在启动本地 Qwen3 4B · 分析人物、对白与语气…')
        detail.set('本机 CPU 分析 · 可点停止取消 · 分析期间点击开始朗读可排队')
        def worker_ai():
            try:
                result=(nai.tagged if numbered else nai.analyse)(task,*key,lambda i,n:messages.put(('progress',(i,n))))
                messages.put(('done',result))
            except Exception as ex:messages.put(('error',str(ex)))
        def monitor():
            nonlocal inflight,cached,want
            if inflight is not task:return
            while True:
                try:kind,value=messages.get_nowait()
                except queue.Empty:break
                if kind=='progress':
                    i,n=value
                    detail.set(f'Qwen3 本地分角  {i} / {n}  ·  {i*100//n}%   ·   停止可取消')
                    continue
                inflight=None
                cb=want;want=None
                if ai_key()!=key or mode.current()!=5 or not ai_var.get():
                    status.set('稿件或设置已更改，请重新开始。');return
                if kind=='error':
                    status.set('本地分角未完成 · 可重试或取消勾选，改用规则分角')
                    detail.set(value[:100]);return
                if numbered:
                    import age_cast
                    vs=list(casting())
                    for row in value:
                        i=row[2];name=row[4]
                        if not role_names[i] and name not in ('她','他','我','未知','旁白','无') and name in key[0] and name not in role_names:role_names[i]=name
                    age_cast.choose(role_names,vs,value,age_tags,locked)
                    restore_cast(role_names,vs,age_tags,locked)
                    status.set('年龄推断完成 · 已保留原有编号、情绪和锁定音色')
                    detail.set(f'共 {len(value)} 位人物，年龄不明时保留已有音色')
                    if cb:cb()
                    return
                cached=(key,value)
                count=sum(bool(row[3]) for row in value)
                uncertain=sum(row[5] for row in value)
                status.set('本地分角完成 · 点击「分角预览」核对，或开始朗读')
                detail.set(f'识别 {len(value)} 处候选对白 · {count} 处语气 · {uncertain} 处待确认按旁白读')
                routed(value)
                if cb:cb()
                return
            w.after(80,monitor)
        threading.Thread(target=worker_ai,daemon=True).start()
        w.after(80,monitor)
        return False
    def ai_import():
        ai_cancel()
        if mode.current()==5 and ai_var.get() and not active and not playing:
            key=ai_key()
            if key[0].strip() and nai.plain(key[0]):
                if ai_ready(key):status.set('已复用分角结果。')
            else:status.set('已标注稿直接使用原有标签。')
    ai_toggle=ttk.Checkbutton(f,text='本地 AI 分角 · Qwen3 4B',variable=ai_var,command=ai_import)
    def check_cast():
        if inflight and want:status.set('已排队，分角完成后将继续。');return
        try:
            key=ai_key()
            if ai_var.get() and nai.plain(key[0]):
                if not ai_ready(key,check_cast):return
                _,_,_,turns,uncertain=nai.make_plan(key[0],0,routed(cached[1]))
            else:_,_,_,turns,uncertain=cp.plan(key[0],0,'',aliases())

        except ValueError as e:messagebox.showerror('分角色检查',str(e));return
        counts={bank.who(t) for t in turns};shown=role_names.copy();voices=casting();types=age_tags.copy()
        report=f'{len(counts)} 个声部 · {len(turns)} 段 · 未确认对白 {uncertain} 处按旁白读'
        subwin=tk.Toplevel(w);subwin.title('分角色预览 · 不改动原文');subwin.geometry('720x520')
        def export():
            target=filedialog.asksaveasfilename(parent=subwin,title='另存带标签的副本',defaultextension='.txt',initialfile='小说-多角色.txt',filetypes=[('文本','*.txt')])
            if target:
                try:
                    Path(target).write_text('\n'.join(turns),'utf8')
                    companion=Path(target).with_suffix('.cast.json')
                    if not companion.exists() or messagebox.askyesno('角色表','是否覆盖同名角色表？',parent=subwin):bank.save(companion,shown,voices,types)
                except OSError as e:messagebox.showerror('保存失败',str(e),parent=subwin)
        btnrow=tk.Frame(subwin);btnrow.pack(fill='x')
        btn(btnrow,'另存配音稿',export)
        tk.Label(btnrow,text=report,pady=12).pack()
        view=ScrolledText(subwin,wrap='char',padx=16,pady=12,spacing3=6)
        view.pack(fill='both',expand=True)
        for i,color in enumerate(['#4d4567','#135794','#9a3961']):view.tag_configure(str(i),foreground=color)
        for t in turns:
            idx=bank.who(t);view.insert('end',f"{idx:02} {bank.title(shown,idx)} · {types[idx] if idx else '叙述'} · {names[voices[idx]]}　"+t.split('|>',1)[1]+'\n',str(0 if not idx else 1 if voices[idx] in bank.MEN else 2))
        view.config(state='disabled')
    def insert_file():
        if active or playing:status.set('请先停止当前朗读再打开新文件。');return
        path=filedialog.askopenfilename(filetypes=[('文本','*.txt *.md'),('所有文件','*.*')])
        if not path:return
        try:
            b=Path(path).read_bytes()
            for enc in ('utf-8-sig','utf-16' if b[:2] in (b'\xff\xfe',b'\xfe\xff') else 'gb18030','gb18030'):
                try:s=b.decode(enc);break
                except UnicodeError:continue
            else:raise ValueError('请将文件保存为 UTF-8 文本')
            companion=Path(path).with_suffix('.cast.json')
            if companion.is_file() and mode.current()==5:restore_cast(*bank.read_all(companion))
            elif mode.current()==5 and any(role_names[1:]) and not any(n.strip() in s for g in role_names[1:] for n in re.split('[、,，/]',g) if n.strip()):
                if messagebox.askyesno('新稿件','正文中没有找到上一份角色表的人名。要为本稿重新分配角色和音色吗？',parent=w):
                    restore_cast(['旁白']+['']*15,bank.DEFAULT)
                    for entry in people:entry.delete(0,'end')
            box.delete('1.0','end');box.insert('1.0',s)
            edited()
            ai_import()
        except Exception as e:messagebox.showerror('无法打开',str(e))
    btn(f,'打开 TXT',insert_file);btn(f,'试听',lambda:start('旁白：一阵风吹过河面，两个人停下脚步。\n男：你听，远处是不是有人在唱歌？\n女：[laughs] 那是我的手机铃声。' if mode.current()==5 else '猜猜看，今天我带了什么回来？是你最喜欢的草莓蛋糕！'),False)
    btn(f,'清空',lambda:box.delete('1.0','end'))
    f=row()
    label(f,'开播时机   ')
    buffer=ttk.Combobox(f,state='readonly',width=22,values=['合成约 1/3 后播放','合成约 1/2 后播放','首段完成即播放'])
    buffer.current(0);buffer.pack(side='left',padx=(0,14))
    btn(f,'提前预热',lambda:start(warm=True))
    label(f,'   静音预热，空白时自动模式预热长文引擎。')
    f=row();label(f,'语气   ');style=tk.Entry(f,relief='flat',bg='white',fg='#453c60');style.insert(0,STYLE);style.pack(side='left',fill='x',expand=True,ipady=6)
    peoplerow=row();people=[]
    for title in ['男角名  ','   女角名  ']:
        label(peoplerow,title)
        entry=tk.Entry(peoplerow,width=15,relief='flat');entry.pack(side='left',ipady=5);people.append(entry)
    def infer_ages():
        if active or inflight or playing:return
        key=ai_key()
        if not key[0].strip():status.set('请先导入小说');return
        ai_var.set(True)
        if nai.plain(key[0]):
            if ai_ready(key,check_cast):check_cast()
        elif '<|speaker:' in key[0]:ai_ready(key,check_cast)
        else:status.set('请导入普通小说或含 speaker 编号的配音稿')
    label(peoplerow,'   ')
    infer_btn=btn(peoplerow,'推断年龄',infer_ages)
    btn(peoplerow,'分角预览',check_cast)
    peoplerow.pack_forget()
    def select_role(event=None):
        style.delete(0,'end')
        style.insert(0,role_style(voice.current()))
        style.xview_moveto(0)
        status.set('已选择 '+voice.get()+'，下次播放生效。')
    voice.bind('<<ComboboxSelected>>',select_role)
    f=row();hintrow=f;oldhint='双击已合成文字即可重听　·　浅紫底可播放　·　绿底已读　·　紫底正在读';hint=label(f,oldhint)
    status=tk.StringVar(value='就绪  ·  首次朗读会加载模型，停止并释放后可继续使用 ComfyUI。')
    bottom=tk.Frame(w,bg='#f5f4fa');bottom.pack(side='bottom',fill='x',padx=24,pady=12)
    tk.Label(bottom,textvariable=status,bg='#f5f4fa',fg='#5d4d86',anchor='w').pack(fill='x',pady=7)
    controls=tk.Frame(bottom,bg='#f5f4fa');controls.pack(fill='x')
    box=ScrolledText(w,wrap='char',font=(font,12),relief='flat',padx=18,pady=14,spacing3=7,undo=True,exportselection=False)
    box.pack(fill='both',expand=True,padx=24)
    speed=tk.StringVar(value='首次推理需要预热，同一窗口连续朗读可复用模型。')
    tk.Label(bottom,textvariable=speed,bg='#f5f4fa',fg='#312947',anchor='w').pack(fill='x')
    def change_engine(event):
        show_cast()
        release()
        if mode.current()==5 and not spans:ai_import()
        engine_label.set(mode.get() + (' · 用所选角色的样音引导，首次自定义风格需生成样音' if mode.current()==4 else ''))
        speed.set('已切换引擎，下次朗读时加载。')
    mode.bind('<<ComboboxSelected>>',change_engine)
    proc=events=go=jobs=early=None
    detail=tk.StringVar(value='默认约 1/3 自动开播。首段就绪后可点「立即开播」，其余段落继续合成。')
    tk.Label(bottom,textvariable=detail,bg='#f5f4fa',fg='#5942b0',anchor='w').pack(fill='x')
    current=0
    engine_name=['自动','audio.cpp','Triton × 8','兼容','Drama 3','Drama 3 · 多角色']
    engine_label=tk.StringVar(value='自动选择 · 短文用 audio.cpp，长文用 Triton 八段并行')
    tk.Label(bottom,textvariable=engine_label,bg='#f5f4fa',fg='#386557',anchor='w').pack(fill='x')
    parts=[];active=False;paused=False;last=''
    import bisect
    from saved_audio import Replay,RATE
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
            ai_cancel()
            spans=[];reset_tags();box.edit_modified(False)
    box.edit_modified(False);box.bind('<<Modified>>',edited)
    def locate(txt,base,multi=False):
        nonlocal spans
        reset_tags();spans=[];box.edit_modified(False)
        if base is None:return
        p=0;loc=box.index(base)
        for part in parts:
            if multi:
                match=re.compile(r'(?:\s+|<\|speaker:\d+\|>|\[(?:whisper|sighs|laughs|laughing|angry)\]|(?:旁白|男声?|女声?)[：:])+').match(txt,p)
                if match and txt.startswith(part,match.end()):p0=match.end()
                else:p0=p
                j=txt.index(part,p0)
            else:j=txt.index(part,p)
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
                save()
                last='朗读完成 · 双击文字或拖动进度条重听' if k=='end' else '播放失败，可重试：'+x
            if not paused:status.set(last)

    journal=record=None
    restore_btn=btn(bar,'继续上次',lambda:resume(),True)
    restore_btn.config(state='disabled')
    restore_btn.pack_forget()
    restore_btn.pack(side='left',before=line,padx=(0,8))
    saved_label=tk.StringVar(value='自动保存最近一次朗读 · 仅保存在本机')
    export_row=tk.Frame(bottom,bg='#f5f4fa')
    export_row.pack(fill='x')
    exporting=False;exit_after=False
    def export_mp3():
        nonlocal exporting
        if exporting:return
        source=tape
        if not source or source.closed or not source.bounds[-1]:
            messagebox.showinfo('导出 MP3','请先合成至少一段音频。',parent=w);return
        frames=source.bounds[-1]
        count=len(source.bounds)-1
        partial=count<source.total_parts
        desc=(f'已合成部分 {count}/{source.total_parts} 段' if partial else '全部已合成音频')+' · '+stamp(frames)
        filename='听笺-'+time.strftime('%Y%m%d-%H%M%S')+('-已合成部分' if partial else '')+'.mp3'
        exporting=True
        mpbtn.config(state='disabled',text='导出 MP3…')
        events_mp=queue.Queue()
        def reset():
            nonlocal exporting
            exporting=False
            mpbtn.config(state='normal',text='导出 MP3')
            if exit_after:w.after(1,quit_app)
        def finish():
            while True:
                try:k,x=events_mp.get_nowait()
                except queue.Empty:break
                if k=='progress':mpbtn.config(text=f'导出中 {x}%');continue
                reset()
                if k=='error':messagebox.showerror('MP3 导出失败',x,parent=w)
                elif not exit_after:messagebox.showinfo('MP3 已导出',desc+'\n'+str(path),parent=w)
                return
            w.after(90,finish)
        try:
            path=filedialog.asksaveasfilename(parent=w,title='导出 MP3 · '+desc,defaultextension='.mp3',filetypes=[('MP3 音频','*.mp3')],initialfile=filename,confirmoverwrite=True)
            if not path:reset();return
            def run():
                try:
                    from mp3_export import encode
                    encode(source,frames,RATE,path,lambda pct:events_mp.put(('progress',pct)))
                    events_mp.put(('done',None))
                except Exception as e:events_mp.put(('error',str(e)))
            threading.Thread(target=run,daemon=True).start()
            w.after(90,finish)
        except Exception as e:
            reset()
            messagebox.showerror('MP3 导出失败',str(e),parent=w)
    mpbtn=btn(export_row,'导出 MP3',export_mp3,True)
    mpbtn.pack(side='right',padx=0)
    mpbtn.config(state='disabled')
    tk.Label(export_row,textvariable=saved_label,bg='#f5f4fa',fg='#526477',anchor='w').pack(side='left',fill='x',expand=True)


    def save():
        if not journal or not record or not tape:return
        if spans:
            record['heard']=list(map(str,box.tag_ranges('heard')))
        record['pos']=position
        try:
            journal.save(record,tape)
            saved_label.set(f'已自动保存 · {stamp(position)} · {len(tape.times)} 段音频在本机')
        except Exception as e:saved_label.set('自动保存失败：'+str(e)[:100])
    def tick_save():
        if playing and not paused:save()
        w.after(1500,tick_save)
    def recall():
        nonlocal journal,record,tape,parts,spans,target,position,last,current,cached
        from journal import Journal
        try:
            journal=Journal(Path(__file__).resolve().parent/'resume')
            d=journal.load()
            if not d:return
            parts=d['parts'];target=d['target'];current=d['engine']
            box.insert('1.0',d['text']);box.edit_reset();box.edit_modified(False)
            spans=d['spans']
            voice.current(d['role']);mode.current(d['mode']);buffer.current(d['buffer'])
            style.delete(0,'end');style.insert(0,d['style']);style.xview_moveto(0)
            restore_cast(d.get('names16') or ['旁白']+['']*15,d.get('cast') or cp.DEFAULT,d.get('ages'),d.get('locks') or ([bool(n) for n in d.get('names16') or ['旁白']+['']*15] if d.get('cast') else None))
            for e,val in zip(people,d.get('people',['',''])):e.insert(0,val)
            ai_var.set(d.get('use_ai',True))
            if d.get('decisions') is not None:cached=(ai_key(),d['decisions'])
            show_cast()
            tape=Replay(journal.current,d,parts)
            tape.total_parts=len(parts)
            if tape.times:mpbtn.config(state='normal')
            tape.complete=True
            position=min(d['pos'],tape.bounds[-1])
            for a,b in spans[:len(tape.times)]:box.tag_add('rendered',a,b)
            for a,b in zip(d['heard'][::2],d['heard'][1::2]):box.tag_add('heard',a,b)
            if tape.times:
                i=min(len(tape.times)-1,bisect.bisect_right(tape.bounds,position)-1)
                k=max(0,bisect.bisect_right(tape.times[i],position-tape.bounds[i])-1)
                cur=index(i,min(k,len(parts[i])-1))
                box.mark_set('insert',cur)
                w.after(150,lambda:box.see('insert'))
                if position<tape.bounds[-1]:box.tag_add('saying',cur,cur+'+1c')
            record=d
            draw()
            restore_btn.config(state='normal')
            last='已恢复上次朗读 · 点击「继续上次」续听'
            status.set(last);speed.set('已缓存的音频可直接播放，不重新合成')
            detail.set(f'已恢复 {len(tape.times)} / {len(parts)} 段 · 可回听 {stamp(tape.bounds[-1])}')
            engine_label.set('上次使用 · '+engine_name[current])
            saved_label.set('本机自动保存 · 上次听到 '+stamp(position))
        except Exception as exc:
            saved_label.set('无法恢复或保存，请检查是否已打开另一窗口：'+str(exc)[:72])
    def resume():
        ai_cancel()
        nonlocal parts,active,proc,jobs,events,go,early,current,paused,started,last
        if not record or not tape or active:return
        if not spans:
            status.set('正文已编辑，原音频仍可用进度条回听。请重新打开听笺恢复原文。');return
        parts=record['parts'];count=len(tape.times)
        if count<len(parts):
            if proc is not None and current!=record['engine']:release()
            current=record['engine']
            if current==5:
                mode.current(5);show_cast()
                for e,val in zip(people,record.get('people',['',''])):e.delete(0,'end');e.insert(0,val)
                restore_cast(record.get('names16') or ['旁白']+['']*15,record['cast'],record.get('ages'),record.get('locks') or [True]*16)
            if proc is None or not proc.is_alive():
                jobs=mp.Queue();events=mp.Queue();go=mp.Event();early=mp.Event()
                proc=mp.Process(target=worker,args=(jobs,events,go,current,early),daemon=True);proc.start()
            active=True;paused=False;tape.complete=False;go.set()
            lock_cast(True);mode.config(state='disabled');buffer.config(state='disabled')
            restore_btn.config(state='disabled')
            jobs.put((record.get('spoken') or parts,target,set(record['ends']),tuple(record['cast']) if current==5 else ROLES[record['role']][1],record['style'],count))
            engine_label.set('断点续听 · '+engine_name[current])
            speed.set(f'已跳过 {count} 段缓存，从第 {count+1} 段继续合成')
            last='正在续接后续段落…';status.set(last)
            if not count:started=False;return
        if count and position>=tape.bounds[-1] and count<len(parts):
            seek(max(0,position-RATE//4))
        else:seek(0 if position>=tape.bounds[-1] else position)
    def quit_app():
        nonlocal exit_after
        if exporting:
            exit_after=True;mpbtn.config(text='导出后退出');status.set('正在保存 MP3，完成后将自动退出。');return
        if active and proc and proc.is_alive():
            poll()
        else:audio_poll()
        save()
        release()
        if tape:tape.close()
        if journal:journal.close()
        w.destroy()


    def release():
        ai_cancel()
        nonlocal proc,active,paused,playing
        if record:
            restore_btn.config(state='normal')
            save()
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
        active=paused=False;buffer.config(state='readonly');lock_cast(False);mode.config(state='readonly');pausebtn.config(text='暂停');detail.set('');status.set('已停止并释放显存，已合成部分仍可重听')
    def start(txt=None,warm=False,base=None):
        nonlocal proc,events,go,jobs,parts,active,paused,last,current,early
        nonlocal tape,position,started,playing,target,drag,seeking,record
        if exporting:status.set('正在保存 MP3，请稍后再开始新任务。');return
        if active or playing:status.set('请先停止当前朗读，再启动新任务。');return
        if txt is None and not warm and record and spans and not box.tag_ranges('sel') and voice.current()==record['role'] and mode.current()==record['mode'] and (mode.current()!=5 or (casting()[:len(record['cast'])]==tuple(record['cast']) and role_names==record.get('names16',role_names) and aliases()==record.get('people',['','']) and record.get('use_ai',ai_var.get())==ai_var.get())) and (style.get().strip() or role_style(voice.current()))==record['style']:
            resume();return
        if txt is None:
            base='sel.first' if box.tag_ranges('sel') else '1.0'
            txt=box.get(base,'sel.last' if base=='sel.first' else 'end-1c')
        spoken=None;unknown=0;decisions=None
        if inflight and not nai.plain(inflight.input[0]):
            status.set('年龄推断中，请稍候再开始朗读。');return
        if (warm or base is None) and inflight:
            status.set('请等待分角结束，或点击停止后再试听、预热。');return
        if mode.current()==5 and not warm:
            try:
                prefix=box.get(base+' linestart',base) if base else ''
                key=ai_key()
                if base and ai_var.get() and nai.plain(key[0]):
                    index=box.index(base)
                    if not ai_ready(key,lambda:start(txt,base=index)):return
                    decisions=cached[1]
                    left=len(box.get('1.0',index))
                    newparts,first,ends,spoken,unknown=nai.make_plan(key[0],buffer.current(),routed(decisions),left,left+len(txt))
                else:newparts,first,ends,spoken,unknown=cp.plan(txt,buffer.current(),prefix,aliases())
            except ValueError as ex:messagebox.showerror('多角色稿件',str(ex));return
        else:
            if not warm and '<|speaker:' in txt:
                status.set('检测到分角色稿，请在右上角选择 Drama 3 · 多角色。');return
            newparts,first,ends=plan(txt,buffer.current())
        if not newparts and not warm:status.set('请先输入文章或打开 TXT 文件');return
        parts=newparts
        import engines
        chosen=engines.select(parts,mode.current())
        if warm:parts,first,ends=[],0,set()
        elif not parts:status.set('请先输入文章或打开 TXT 文件');return
        if proc is not None and (current!=chosen or (chosen==4 and getattr(proc,'role_key',None)!=(voice.current(),style.get().strip()))):release()
        if not warm:
            save()
            if tape:tape.close()
            record=None;started=playing=seeking=False;position=0;drag=None;target=first
            locate(txt,base,chosen==5)
            restore_btn.config(state='disabled')
            if spans and journal:
                try:
                    data=dict(ages=age_tags.copy(),locks=locked.copy(),names16=role_names.copy(),use_ai=ai_var.get(),decisions=decisions,people=aliases() if chosen==5 else ['',''],cast=casting() if chosen==5 else None,spoken=spoken,parts=parts,target=target,ends=list(ends),engine=chosen,mode=mode.current(),role=voice.current(),buffer=buffer.current(),style=style.get().strip() or role_style(voice.current()),text=box.get('1.0','end-1c'),spans=spans,heard=[])
                    tape=Replay(journal.new(data));record=data;save()
                except Exception as e:
                    saved_label.set('自动保存不可用：'+str(e)[:80]);tape=Replay()
            else:
                tape=Replay()
                if base is None:saved_label.set('试听不覆盖正式朗读记录')
            tape.total_parts=len(parts)
            mpbtn.config(state='disabled')
            draw()
        current=chosen
        engine_label.set(('自动选择 · ' if not mode.current() else '已指定 · ')+engine_name[current])
        if proc is None or not proc.is_alive():
            jobs=mp.Queue();events=mp.Queue();go=mp.Event();early=mp.Event()
            proc=mp.Process(target=worker,args=(jobs,events,go,current,early),daemon=True);proc.start()
            last='正在将模型加载到显卡…'
        else:last='准备合成开播所需段落…'
        early.clear();nowbtn.config(state='disabled')
        buffer.config(state='disabled')
        lock_cast(True);mode.config(state='disabled')
        speed.set('等待合成，首次使用极速模式需要捕获 CUDA 图…' if current==2 else '等待合成…')
        detail.set(f'本次共 {len(parts)} 段，预先合成 {first} 段');active=True;paused=False;go.set();status.set(last)
        restore_btn.config(state='disabled')
        if warm:
            last='正在静音预热…';status.set(last);detail.set('预热完成后即可开始朗读')
        if current==4:proc.role_key=(voice.current(),style.get().strip())
        if unknown:detail.set(detail.get()+f' · {unknown} 处对白未确定，使用旁白')
        jobs.put((spoken or parts,first,ends,casting() if current==5 else ROLES[voice.current()][1],style.get().strip() or role_style(voice.current())))
    def listen_now():
        seek(0)
    def toggle():
        nonlocal paused
        if not playing:return
        paused=not paused
        tape.command('pause' if paused else 'resume')
        if paused:save()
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
                        if current not in (3,5):
                            mode.current(3)
                            x+='\n已切至兼容模式，请重新点击朗读。'
                        status.set('朗读失败，请查看提示');messagebox.showerror('朗读失败',x);break
                    if kind=='ready' and parts:last='准备合成开播所需段落…'
                    if kind=='fish':engine_label.set(x)
                    if kind=='speed':
                        secs,elapsed,hits=x
                        ratio=f'{secs/elapsed:.2f} 倍实时' if elapsed else '已复用缓存'
                        speed.set(f'{ratio}   ·   新合成 {secs:.1f} 秒音频   ·   推理 {elapsed:.1f} 秒   ·   复用 {hits} 段')
                    if kind=='audio':
                        i,x=x
                        try:tape.add(parts[i],x)
                        except OSError as exc:
                            release();status.set('音频存储失败：'+str(exc));break
                        if not exporting and i==0:mpbtn.config(state='normal')
                        draw();save()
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
                        lock_cast(False);mode.config(state='readonly')
                        if x:
                            last='预热完成，可开始朗读';speed.set('模型已就绪');detail.set('')
                        else:tape.complete=True
                        if record:restore_btn.config(state='normal')
                        save()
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
    w.protocol('WM_DELETE_WINDOW',quit_app)
    recall();tick_save()
    poll();w.mainloop()
if __name__=='__main__':
    mp.freeze_support()
    main()



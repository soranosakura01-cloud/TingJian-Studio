import cue_sheet as cue
import cast_memory as memory,voice_guard,cast_audit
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

def _mix_notice(issues,plan):
    warnings=list(dict.fromkeys(issues))
    estimate='按字数估算落点'
    hints=plan.get('breath_missing',[])
    # Keep the actual slot names when the issue is not a casting check.
    checks=[h for h in hints if '待核对声龄或音色' in h]
    if checks and len(checks)==len(hints):
        import breath_cache
        warnings=[x for x in warnings if not (x.startswith('SFX:') and breath_cache.kind(x[4:]))]
    notes=[x for x in warnings if x!=estimate]
    notes=list(dict.fromkeys([*hints,*notes]))
    summary=('混音提示 · '+'、'.join(notes[:3])[:80]) if notes else ''
    if estimate in warnings:summary+=(' · ' if summary else '')+'部分落点按字数估算'
    return summary

def _gpu_available():
    try:
        import subprocess
        out=subprocess.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=2)
        return int(out.splitlines()[0])>=27700
    except Exception:
        return False

def _continue_gpu(record,count):
    return (record.get('spoken') or record['parts'],record['target'],set(record['ends']),tuple(record['cast']) if record['engine']==5 else ROLES[record['role']][1],record['style'],count,record.get('mix'),record.get('mixstate'),False)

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
            if job[0] in ('replace_roles','chapter_fill'):
                try:
                    if job[0]=='chapter_fill':import chapter_fill as role_patch
                    else:import role_patch
                    result=role_patch.rebuild(*job[1:],model,pool,lambda msg:events.put(('swap_step',msg)))
                    events.put(('swap_ok',result))
                except Exception as exc:events.put(('swap_fail',str(exc)))
                continue
            parts,first,ends,voice,style=job[:5]
            # Keep the same independent reference path even in a two-person chapter.
            monitor_cpu=handoff=False
            turbo=kind==5 and isinstance(voice,tuple) and len(voice)==16 and bool(parts)
            if turbo:
                from turbo_cache import Takes
                takes=Takes(voice,style)
                cache.clear();used=0
                status_label=None
                events.put(('fish','Turbo Performance · 正在检查本机人声缓存'))
            if kind in (4,5) and not turbo:
                label=pool.submit(model.prepare,voice,style).result()
                monitor_cpu=len(job)>8 and job[8] and '纯 CPU' in label
                if monitor_cpu:label+=' · 启动时显存不足，空闲后自动切回全显卡'
                events.put(('fish',label))
                check_at=time.monotonic()+8
            offset=job[5] if len(job)>5 else 0
            if not parts:
                pool.submit(model.batch,['<|speaker:0|>你好。' if kind==5 else '你好。'],voice,style).result()
                events.put(('done',1))
                continue
            import studio_mix as sm
            spatial=bool(len(job)>7 and job[6] and job[6].get('stereo'))
            if spatial:from spatial import Director,speech
            mix=Director(job[6],job[7]) if spatial else sm.Mixer(job[6],job[7]) if len(job)>7 and job[6] else None
            flags=[cue.calm(line,kind!=5) for line in parts]
            parts=[pair[0] for pair in flags]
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

            # Exactly one future on the sole model thread. Never parallelize calls into a native session.
            def synth(line,voices):
                nonlocal status_label
                tk=takes.key(voices,line)
                pair=takes.read(tk)
                if pair is not None:return pair,0.,True
                if status_label is None:
                    status_label=model.prepare(voice,style)
                    events.put(('fish','Turbo Performance · '+status_label))
                begin=time.perf_counter()
                pair=model.batch([line],voices,style)[0]
                cost=time.perf_counter()-begin
                takes.write(tk,pair)
                return pair,cost,False
            def side(num,body):
                line='<|speaker:0|>'+body
                if turbo:return pool.submit(synth,line,(num,)*16).result()[0]
                return pool.submit(model.batch,[line],(num,)*16,style,123).result()[0]
            ahead=None;wall=time.perf_counter();duration=0
            for i,text in enumerate(parts[offset:],offset):
                if turbo:
                    if ahead is None:ahead=pool.submit(synth,text,voice)
                    (x,sr),cost,cached=ahead.result()
                    ahead=None
                    if status_label and '纯 CPU' in status_label and not monitor_cpu and len(job)>8 and job[8]:
                        monitor_cpu=True;check_at=time.monotonic()+8
                    if i+1<len(parts) and not monitor_cpu:
                        ahead=pool.submit(synth,parts[i+1],voice)
                    if cached:hits+=1
                    else:seconds+=len(x)/sr;elapsed+=cost
                    events.put(('speed',(seconds,elapsed,hits)))
                else:x,sr=render(text)
                if sr!=24000:
                    from scipy.signal import resample_poly
                    x=resample_poly(x,24000,sr)
                gap=0 if i==len(parts)-1 else (.19 if i in ends else (.065 if re.search(END+'$',parts[i]) else .012))
                raw=smooth(x,24000,gap).astype('float32',copy=False)
                clean=speech(raw) if spatial and not flags[i][1] else sm.voice(raw,flags[i][1],kind!=5 or text.startswith('<|speaker:0|>'))
                if mix:
                    if spatial:
                        if kind==5:
                            import chorus
                            t0=time.perf_counter()
                            import extras
                            for pair in extras.prepare(mix,i,side):
                                events.put(('extra',pair))
                                elapsed+=time.perf_counter()-t0;t0=time.perf_counter()
                            if turbo and status_label is None and chorus.active(mix.events.get(str(i),[])) and chorus.key(text) not in mix.choir:
                                status_label=pool.submit(model.prepare,voice,style).result()
                            stems=chorus.prepare(mix,i,text,clean,model,pool,style)
                            if stems:
                                elapsed+=time.perf_counter()-t0
                                events.put(('choir',stems));events.put(('speed',(seconds,elapsed,hits)))
                        y=mix.mix(i,clean,i+1==len(parts),text)
                        aligned=mix.clean
                        mix.report.clear()
                    else:y=mix.mix(i,clean,i+1==len(parts));aligned=clean
                    events.put(('audio',(i,y,aligned,mix.snapshot(),clean)))
                else:events.put(('audio',(i,clean)))
                if turbo:
                    duration+=len(y if mix else clean)/24000
                    if i%4==0 or i==len(parts)-1:
                        label=status_label or '人声缓存命中'
                        events.put(('fish',f'Turbo Performance · {label} · 成品 {duration/max(.001,time.perf_counter()-wall):.2f} 倍实时'))
                # Events are FIFO. The UI commits this segment and the mix snapshot
                # before replacing only the inference process, never the audio player.
                if monitor_cpu and i+2<len(parts) and time.monotonic()>=check_at:
                    check_at=time.monotonic()+12
                    if _gpu_available():
                        handoff=True
                        events.put(('gpu_resume',i+1))
                        break
            if handoff:
                continue
            if mix:
                missing=sorted({bus+':'+name for seq in mix.events.values() for bus,name,file,delay in seq if bus not in ('MIX','VOICE','EXTRA') and not file and name!='停'})
                events.put(('mixed',(round(mix.cost,3),missing+mix.log)))
            events.put(('done',0))
    except Exception as e:
        events.put(('error',type(e).__name__+'  '+str(e)[:600]))

def main():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from tkinter.scrolledtext import ScrolledText
    try:
        from tkinterdnd2 import TkinterDnD
        w=TkinterDnD.Tk();dnd=True
    except Exception:w=tk.Tk();dnd=False
    def report_gui_error(kind,err,tb):
        import traceback,datetime
        # pythonw has no console. Record call sites only, never chapter text or local variables.
        log=Path(__file__).with_name('界面错误.log')
        msg=f'{kind.__name__} · {str(err)[:180]}'
        try:
            frames=traceback.extract_tb(tb)
            if log.exists() and log.stat().st_size>524288:log.replace(log.with_suffix('.previous.log'))
            with log.open('a',encoding='utf8') as f:
                print(datetime.datetime.now().isoformat(timespec='seconds'),kind.__name__,file=f)
                for frame in frames:print(Path(frame.filename).name,frame.lineno,frame.name,file=f)
            msg+=f'\n\n调用记录已保存至 {log}'
        except OSError:pass
        try:status.set('操作中断 · '+kind.__name__)
        except Exception:pass
        try:messagebox.showerror('听笺 V3 · 操作未完成',msg,parent=w)
        except tk.TclError:pass
    w.report_callback_exception=report_gui_error
    w.title('听笺 V3  ·  Turbo Performance  |  作者 彼岸花未开')
    w.geometry(f'{min(1110,w.winfo_screenwidth()-50)}x{min(860,w.winfo_screenheight()-95)}');w.minsize(790,640)
    paper='#f3f6f5';ink='#183e40';sea='#12685f';dark='#103638'
    w.configure(bg=paper)
    font='Microsoft YaHei UI'
    w.option_add('*Font',(font,10))
    theme=ttk.Style(w)
    theme.configure('TJ.TCheckbutton',background=paper,foreground=ink,font=(font,10))
    theme.map('TJ.TCheckbutton',background=[('active',paper)])
    theme.configure('TJ.TButton',font=(font,9),padding=(2,2))
    def row(parent=None):
        f=tk.Frame(parent or settings,bg=paper);f.pack(fill='x',padx=24,pady=3);return f
    def label(f,s,**kw):
        a=tk.Label(f,text=s,bg=f['bg'],fg=ink,**kw);a.pack(side='left');return a
    def btn(f,title,cmd,primary=False):
        accent=title in ('开始朗读','继续上次','导出 MP3')
        ishead=f is h
        bg=('#265253' if ishead else sea if accent else '#dbeae6' if primary else '#e5eceb')
        fg='#ffffff' if accent or ishead else ink
        over='#36706e' if ishead else '#0d514e' if accent else '#cde0da'
        b=tk.Button(f,text=title,command=cmd,bg=bg,fg=fg,activebackground=over,activeforeground=fg,disabledforeground='#899e9a',relief='flat',bd=0,highlightthickness=0,font=(font,10,'bold' if accent else 'normal'),padx=12,pady=6,cursor='hand2')
        b.bind('<Enter>',lambda e:b.configure(bg=over) if str(b['state'])!='disabled' else None)
        b.bind('<Leave>',lambda e:b.configure(bg=bg))
        b.pack(side='left',padx=(0,7));return b
    topbar=tk.Frame(w,bg=dark);topbar.pack(fill='x',pady=(0,8))
    h=tk.Frame(topbar,bg=dark);h.pack(fill='x',padx=24,pady=10)
    mark=tk.Canvas(h,width=52,height=48,bg=dark,highlightthickness=0);mark.pack(side='left',padx=(0,9))
    import math
    for n in range(7):
        a=n*math.pi/3.5
        def point(r,offset=0):return 25+r*math.cos(a+offset),24+r*math.sin(a+offset)
        mark.create_line(*point(2),*point(12,-.62),*point(17,-.22),*point(12,.44),*point(6,.35),smooth=True,splinesteps=18,fill='#ff876d',width=2)
        mark.create_line(*point(3),*point(13,.26),*point(21,.05),smooth=True,fill='#ffc29e')
        x,y=point(21,.05);mark.create_oval(x-1.4,y-1.4,x+1.4,y+1.4,fill='#ffd6b0',outline='')
    icon=tk.PhotoImage(width=32,height=32)
    icon.put(dark,to=(0,0,32,32))
    for n in range(7):
        for a in range(150):
            u=a*math.pi/149
            ang=n*math.pi/3.5+u
            radius=13*math.sin(u)
            x=round(15+radius*math.cos(ang));y=round(15+radius*math.sin(ang))
            icon.put('#ffad8e',to=(x,y,x+2,y+2))
    w.iconphoto(True,icon)
    tk.Label(h,text='听笺',font=(font,19,'bold'),bg=dark,fg='#fffcf4').pack(side='left')
    tk.Label(h,text='V3',font=('Segoe UI',10,'bold'),bg=dark,fg='#83d4bc').pack(side='left',padx=(2,16))
    tk.Frame(h,width=1,height=26,bg='#466566').pack(side='left')
    tk.Label(h,text='作者',bg=dark,fg='#c1d6ce',font=(font,10)).pack(side='left',padx=(14,4))
    tk.Label(h,text='彼岸花未开',bg=dark,fg='#ffbd9f',font=(font,13,'bold')).pack(side='left',padx=(0,22))
    settings_btn=btn(h,'配音设置 ▾',lambda:layout(not expanded,False))
    focus_btn=btn(h,'专注阅读  F11',lambda:layout(expanded,not focus))
    expanded=focus=False
    f=toolbar=row(w);voice=ttk.Combobox(f,state='readonly',width=30,values=[name+'  /  '+speaker for name,speaker,_ in ROLES]);voice.current(0);voice.pack(side='left',padx=(0,14))
    mode=ttk.Combobox(h,state='readonly',width=24,values=['自动 · 双引擎','短文 · audio.cpp','长文 · Triton × 8','兼容 · 原版推理','Drama 3 · Fish Audio','Drama 3 · 多角色'])
    mode.current(0);mode.pack(side='right',ipady=3)
    wave=tk.Canvas(h,bg=dark,height=38,width=1,highlightthickness=0)
    wave.pack(side='left',fill='x',expand=True,padx=(8,18))
    def waveform(e):
        wave.delete('all')
        for x in range(1,e.width,5):
            u=x/max(e.width,1);z=1+math.sin(math.pi*u)**2*(2+12*abs(math.sin(x*.087)*math.cos(x*.29)))
            wave.create_line(x,19-z,x,19+z,width=2,fill='#43807a' if z<7 else '#74bba5',capstyle='round')
    wave.bind('<Configure>',waveform)
    import cast_plan as cp
    settings=tk.Frame(w,bg='#f3f6f5')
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
        cb=ttk.Combobox(castrow,state='readonly',width=12,values=[names[i] for i in choices])
        cb.bind('<<ComboboxSelected>>',lambda e,i=len(combos):quick_pick(i))
        cb.current(choices.index(default));cb.pack(side='left');combos.append(cb)
    castrow.pack_forget()
    def casting():return tuple(ids[c.current()] for c,ids in zip(combos,groups))+tuple(extra)
    def restore_cast(ns,vs,ages=None,locks=None):
        vs=[bank.ac.active_voice(n) for n in vs]
        age_tags[:]=ages or ['未定']*16
        locked[:]=locks or [False]*16
        role_names[:]=ns
        extra[:]=vs[3:] or bank.DEFAULT[3:]
        for c,g,n in zip(combos,groups,vs):c.current(g.index(n))
    book=tk.StringVar(value='默认')
    def remember():
        if not journal:return
        try:memory.remember(journal.root,book.get(),role_names,casting(),age_tags,locked)
        except Exception as e:detail.set('角色记忆未写入 · '+str(e)[:75])
    def persist_selection():
        remember()
        if record and spans and record.get('cast') and record.get('book','默认')==book.get():
            record['selection']=[role_names.copy(),casting(),age_tags.copy(),locked.copy()]
            save()
    def quick_pick(i):
        locked[i]=True;persist_selection()
    def select_book():
        from tkinter import simpledialog
        if active or playing or inflight:return
        try:known=list(memory.load(journal.root)) if journal else []
        except Exception as e:messagebox.showerror('角色记忆',str(e));return
        name=simpledialog.askstring('角色记忆 · 按小说区分同名人物','输入书名。相同书名共享角色音色和语速。切换后请导入对应章节。\n已有书库  '+ '、'.join(known)[:180],initialvalue=book.get(),parent=w)
        if not name or not name.strip() or name.strip()==book.get():return
        book.set(name.strip()[:60])
        restore_cast(['旁白']+['']*15,bank.DEFAULT)
        for entry in people:entry.delete(0,'end')
        nonlocal cached
        cached=None
        status.set('已切换角色记忆 · '+book.get()+' · 请导入章节')
    def set_roles(ns,vs,ages=None,locks=None):
        restore_cast(ns,vs,ages,locks or [True]*16)
        persist_selection()
        status.set('角色配音已更新 · 新音色在下次合成时生效')
    def edit_roles():
        rendered={}
        if record and record.get('cast') and spans and tape and tape.times:
            ids={bank.who(t) for t in record['spoken'][:len(tape.times)]}
            ids.update(role_patch.bound_roles(record))
            for i in ids:
                if i<len(record['cast']):rendered[i]=names[record['cast'][i]]
        bank.editor(w,role_names,casting(),names,set_roles,age_tags,locked,rendered,replace_roles if rendered else None,allow_breath=True)
    cast_btn=btn(castrow,'角色音色对照',edit_roles,True)
    def routed(rows):
        vs=list(casting())
        if journal:
            rows=memory.identities(journal.root,book.get(),rows,role_names)
        result,overflow=bank.resolve(rows,role_names,vs)
        import age_cast
        for i,n in enumerate(casting()):
            if locked[i]:vs[i]=n
        memory.choose(journal.root if journal else None,book.get(),role_names,vs,result,age_tags,locked)
        restore_cast(role_names,vs,age_tags,locked)
        if overflow:detail.set('角色超出 15 人，超出者共用男女默认声线')
        return result
    def lock_cast(lock):
        book_btn.config(state='disabled' if lock else 'normal')
        infer_btn.config(state='disabled' if lock else 'normal')
        cast_btn.config(state='disabled' if lock else 'normal')
        rich.config(state="disabled" if lock else "readonly")
        customize.config(state="disabled" if lock else "normal")
        crowd_toggle.config(state="disabled" if lock else "normal")
        auto_toggle.config(state="disabled" if lock else "normal")
        ai_toggle.config(state='disabled' if lock else 'normal')
        for c in people:c.config(state='disabled' if lock else 'normal')
        for c in combos:c.config(state='disabled' if lock else 'readonly')
    def show_cast():
        breath_row_state()
        multi=mode.current()==5
        if multi:
            castrow.pack(fill='x',before=buffer.master,padx=24,pady=5)
        else:castrow.pack_forget()
        if multi:
            voice.pack_forget()
            ai_toggle.pack(side='left',padx=8)
            auto_toggle.pack(side='left')
        else:ai_toggle.pack_forget();auto_toggle.pack_forget()
        if not multi and not voice.winfo_manager():voice.pack(side='left',before=voice.master.pack_slaves()[0],padx=(0,14))
        if multi:
            style.master.pack_forget()
            peoplerow.pack(fill='x',before=hintrow,padx=24,pady=6)
        else:
            peoplerow.pack_forget()
            style.master.pack(fill='x',before=hintrow,padx=24,pady=6)
        hint.config(text='AI 小说导入普通 TXT · 分角预览可另存配音稿' if multi else oldhint)
    def aliases():return [x.get().strip() for x in people]
    import novel_ai as nai,auto_director as director,line_pace
    auto_var=tk.BooleanVar(value=True)
    ai_var=tk.BooleanVar(value=True)
    crowd_var=tk.BooleanVar(value=True)
    nsfw_var=tk.BooleanVar(value=True)
    inflight=None;cached=None;want=None
    import cinema,foley_scene
    import sound_mode
    density_var=tk.DoubleVar(value=100)
    def amount():return round(density_var.get())
    def stage_foley(events,ps,lines,layout=None,offsets=None,decisions=()):
        mem=foley_scene.read(journal.root if journal else None,book.get())
        result,state=foley_scene.arrange(events,ps,lines,role_names,policy(),amount(),mem,layout,offsets,decisions)
        for seq in result.values():
            for b,k,o in seq:
                if b=='BGM' and isinstance(o,dict) and o.get('主题'):o['_book']=book.get()
        return result,mem,state
    custom=[tk.BooleanVar(value=True) for _ in cinema.LABELS]
    def policy():return (rich.current(),*(int(x.get()) for x in custom)) if rich.current()==4 else (rich.current(),)
    def group_enabled():return crowd_var.get() and (custom[2].get() if rich.current()==4 else rich.current() in (2,3))
    def ai_key():return (cue.mask(box.get('1.0','end-1c')),tuple(aliases()),auto_var.get() and not cue.CUE.search(box.get('1.0','end-1c')),True,group_enabled(),policy(),amount()>=45)
    def ai_cancel():
        nonlocal inflight,want
        if inflight:
            inflight.cancel()
            inflight=None;want=None
            status.set('已取消本地分角，可重新分析。')
    tagged_review=[None,[]]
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
                prog=lambda i,n:messages.put(('progress',(i,n)))
                if numbered:result=nai.tagged(task,*key[:2],prog)
                elif key[2]:
                    result=director.analyse(task,*key[:2],prog,lambda i,n:messages.put(('scene',(i,n))),nsfw=key[3],crowd=key[4],policy=key[5],design=key[6])
                else:result=nai.analyse(task,*key[:2],prog),None
                messages.put(('done',result))
            except Exception as ex:messages.put(('error',str(ex)))
        def monitor():
            nonlocal inflight,cached,want
            if inflight is not task:return
            while True:
                try:kind,value=messages.get_nowait()
                except queue.Empty:break
                if kind=='scene':
                    i,n=value
                    status.set('正在分析场景空间、配乐、环境、动作和人声特效…')
                    detail.set(f'本地 AI 导演 · {i} / {n} 个场景块 · 可停止')
                    continue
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
                    tagged_review[:]=[key,value]
                    import age_cast
                    vs=list(casting())
                    for row in value:
                        i=row[2];name=row[4]
                        if not role_names[i] and name not in ('她','他','我','未知','旁白','无') and name in key[0] and name not in role_names:role_names[i]=name
                    memory.choose(journal.root if journal else None,book.get(),role_names,vs,value,age_tags,locked)
                    restore_cast(role_names,vs,age_tags,locked)
                    status.set('性别与年龄复核完成 · 已保留原有编号、情绪和锁定音色')
                    detail.set(f'共 {len(value)} 位人物，年龄不明时保留已有音色')
                    if cb:cb()
                    return
                value,layout=value
                cached=(key,value,layout)
                count=sum(bool(row[3]) for row in value)
                uncertain=sum(row[5] for row in value)
                status.set('本地分角完成 · 点击「分角预览」核对，或开始朗读')
                detail.set(f'识别 {len(value)} 处候选对白 · {count} 处语气 · {uncertain} 处待确认按旁白读')
                routed(value)
                if layout:status.set(f'自动配音稿已就绪 · {layout["blocks"]} 个场景块 · {sum(map(len,layout["events"].values()))} 条混音标记 · 可分角预览或开始朗读')
                if cb:cb()
                return
            w.after(80,monitor)
        threading.Thread(target=worker_ai,daemon=True).start()
        w.after(80,monitor)
        return False
    def infer_tagged(text):
        if mode.current()!=5 or '<|speaker:' not in text:return
        import elder_tags
        vs=list(casting())
        before=(list(role_names),list(vs),list(age_tags),list(locked))
        if journal:memory.recall_named(memory.load(journal.root).get(book.get(),{}),role_names,vs,age_tags,locked,text)
        elder_tags.assign(text,role_names,vs,age_tags,locked)
        voice_guard.tagged(text,role_names,vs,age_tags,locked,journal.root if journal else None,book.get())
        ids=[i for i in range(1,16) if vs[i]!=before[1][i] or role_names[i]!=before[0][i] or age_tags[i]!=before[2][i] or locked[i]!=before[3][i]]
        if ids:
            restore_cast(role_names,vs,age_tags,locked)
            detail.set('按称谓和上下文匹配 · '+'、'.join(f'{i}号 {role_names[i]} {age_tags[i]}' for i in ids))
    def ai_import():
        ai_cancel()
        if mode.current()==5 and ai_var.get() and not active and not playing:
            key=ai_key()
            if key[0].strip() and nai.plain(key[0]):
                if ai_ready(key):status.set('已复用分角结果。')
            else:
                infer_tagged(key[0]);status.set('已保留原稿编号与标签，可在角色音色对照中核查。')
    def same_policy(d):return tuple(d.get('cinema',(2,)))==policy() and d.get('crowd_on',True)==crowd_var.get() and d.get('nsfw_on',cue.has_private(d.get('mix')))==True
    def blocked():return False
    def switch_crowd():
        nonlocal cached
        if active or exporting:
            crowd_var.set(not crowd_var.get());return
        ai_cancel();cached=None
        status.set('龙套声设置应用于新分析和新合成，旧录音保持原样')
        if mode.current()==5 and box.get('1.0','end-1c').strip():ai_import()
    switches=tk.Frame(f,bg=paper);switches.pack(side='right')
    crowd_toggle=ttk.Checkbutton(switches,style='TJ.TCheckbutton',text='AI 龙套',variable=crowd_var,command=switch_crowd)
    crowd_toggle.pack(side='right')
    ai_toggle=ttk.Checkbutton(f,style='TJ.TCheckbutton',text='本地 AI 分角',variable=ai_var,command=ai_import)
    auto_toggle=ttk.Checkbutton(f,style='TJ.TCheckbutton',text='自动混音与配乐',variable=auto_var,command=ai_import)
    def cue_errors(title,error):
        top=tk.Toplevel(w);top.title(title);top.geometry('740x440');top.transient(w)
        field=ScrolledText(top,wrap='word',font=(font,11));field.pack(fill='both',expand=True)
        field.insert('1.0',str(error));field.config(state='disabled')
        ttk.Button(top,text='返回修改',command=top.destroy).pack(pady=8)
    def check_cast():
        layout=None
        if inflight and want:status.set('已排队，分角完成后将继续。');return
        try:
            key=ai_key()
            infer_tagged(key[0])
            corrected=record and spans and (record.get('corrected') or record.get('fx_edited') or record.get('chapter_filled')) and record['text']==box.get('1.0','end-1c')
            if corrected:
                turns=record['spoken'];uncertain=0
            elif ai_var.get() and nai.plain(key[0]):
                if not ai_ready(key,check_cast):return
                layout=cached[2]
                raw,_,_,turns,uncertain=nai.make_plan(key[0],0,routed(cached[1]))
            else:_,_,_,turns,uncertain=cp.plan(key[0],0,'',aliases())

        except ValueError as e:messagebox.showerror('分角色检查',str(e));return
        try:marks=sentence_edit.events(record) if corrected else director.schedule(layout,key[0],0,raw) if layout else cue.schedule(box.get('1.0','end-1c'),[re.sub(r'^<\|speaker:\d+\|>(?:\[[a-z]+\])*','',t).strip() for t in turns])
        except ValueError as ex:cue_errors('混音标签',ex);return
        marks=cue.allowed(marks,True)
        if not layout and not corrected and (marks or '<|speaker:' in key[0]):marks=cinema.score(marks,[re.sub(r'^(?:\[[a-z]+\])*','',t.split('|>',1)[-1]).strip() for t in turns],turns,policy(),group_enabled())
        if not layout and not corrected and ai_var.get() and nai.plain(key[0]):
            marks=line_pace.attach(marks,raw,director.offsets(key[0],raw),cached[1])
        if not group_enabled():marks={k:[e for e in seq if e[0]!='EXTRA'] for k,seq in marks.items()}
        if not corrected:
            ps=raw if layout else [re.sub(r'^(?:\[[a-z]+\])*','',t.split('|>',1)[-1]).strip() for t in turns]
            marks,_,_=stage_foley(marks,ps,turns,layout,list(director.offsets(key[0],ps,0)) if layout else None,cached[1] if layout else ())
        import breath_cache
        breath_cache.mark(marks,turns,role_names,age_tags)
        counts={bank.who(t) for t in turns};shown=role_names.copy();voices=casting();types=age_tags.copy()
        report=f'{len(counts)} 个声部 · {len(turns)} 段 · 未确认对白 {uncertain} 处按旁白读'
        subwin=tk.Toplevel(w);subwin.title('分角色预览 · 不改动原文');subwin.geometry('720x520')
        preset_header=sound_mode.header(policy(),amount())
        def export():
            target=filedialog.asksaveasfilename(parent=subwin,title='另存带标签的副本',defaultextension='.txt',initialfile='小说-多角色.txt',filetypes=[('文本','*.txt')])
            if target:
                try:
                    Path(target).write_text(preset_header+'\n'+'\n'.join(cue.marked(turns,marks)),'utf8')
                    companion=Path(target).with_suffix('.cast.json')
                    if not companion.exists() or messagebox.askyesno('角色表','是否覆盖同名角色表？',parent=subwin):bank.save(companion,shown,voices,types,locked.copy())
                except OSError as e:messagebox.showerror('保存失败',str(e),parent=subwin)
        btnrow=tk.Frame(subwin);btnrow.pack(fill='x')
        btn(btnrow,'另存配音稿',export)
        def show_score():
            import music_guard
            try:
                only={i:[e for e in seq if e[0]=='BGM'] for i,seq in marks.items() if any(e[0]=='BGM' for e in seq)}
                draft=record['mix'] if corrected and record.get('mix') else cue.resolve(only,preview=True)[0]
                pop=tk.Toplevel(subwin);pop.title('配乐预览 · 不合成人声');pop.geometry('990x460')
                panel=ScrolledText(pop,wrap='word',padx=16,pady=14,spacing3=9)
                panel.pack(fill='both',expand=True);panel.insert('1.0',music_guard.preview(draft));panel.configure(state='disabled')
            except Exception as exc:messagebox.showerror('配乐预览',str(exc),parent=subwin)
        btn(btnrow,'配乐预览',show_score)
        tk.Label(btnrow,text=report,pady=12).pack()
        view=ScrolledText(subwin,wrap='char',padx=16,pady=12,spacing3=6)
        view.pack(fill='both',expand=True)
        for i,color in enumerate(['#4d4567','#135794','#9a3961']):view.tag_configure(str(i),foreground=color)
        view.tag_configure('mix',foreground='#785006')
        for t in cue.marked(turns,marks):
            if t.startswith('['):view.insert('end',t+'\n','mix');continue
            idx=bank.who(t);view.insert('end',f"{idx:02} {bank.title(shown,idx)} · {types[idx] if idx else '叙述'} · {names[voices[idx]]}　"+t.split('|>',1)[1]+'\n',str(0 if not idx else 1 if voices[idx] in bank.MEN else 2))
        view.config(state='disabled')
    def insert_file(novel=False,path=None):
        if active or playing:status.set('请先停止当前朗读再打开新文件。');return
        path=path or filedialog.askopenfilename(filetypes=[('文本','*.txt *.md'),('所有文件','*.*')])
        if not path:return
        try:
            b=Path(path).read_bytes()
            for enc in ('utf-8-sig','utf-16' if b[:2] in (b'\xff\xfe',b'\xfe\xff') else 'gb18030','gb18030'):
                try:s=b.decode(enc);break
                except UnicodeError:continue
            else:raise ValueError('请将文件保存为 UTF-8 文本')
            if not s.strip() or '\x00' in s:raise ValueError('文件为空或不是有效文本，已保留当前正文。')
            s,profile,detail=sound_mode.unpack(s)
            if '借声·' in s:
                import borrow_foley
                borrow_foley.prefetch(s)
            companion=Path(path).with_suffix('.cast.json')
            tagged='<|speaker:' in s or companion.is_file()
            cast_data=bank.read_all(companion) if companion.is_file() else None
            if tagged and not novel and mode.current()!=5:
                mode.current(5);show_cast();release();engine_label.set(mode.get())
            if novel:
                ai_var.set(True);auto_var.set(True)
                if mode.current()!=5:
                    mode.current(5);show_cast();release();engine_label.set(mode.get())
            if cast_data is not None and mode.current()==5:
                ns,vs,ages,locks=cast_data
                if journal:
                    prior=memory.load(journal.root).get(book.get(),{})
                    memory.recall_named(prior,ns,vs,ages,locks)
                restore_cast(ns,vs,ages,locks)
            elif mode.current()==5 and '<|speaker:' in s and s.strip()!=box.get('1.0','end-1c').strip():
                # New chapter, no cast file: slot numbers are local to the chapter.
                restore_cast(['旁白']+['']*15,bank.DEFAULT)
                for entry in people:entry.delete(0,'end')
            elif mode.current()==5 and any(role_names[1:]) and not any(n.strip() in s for g in role_names[1:] for n in re.split('[、,，/]',g) if n.strip()):
                if messagebox.askyesno('新稿件','正文中没有找到上一份角色表的人名。要为本稿重新分配角色和音色吗？',parent=w):
                    restore_cast(['旁白']+['']*15,bank.DEFAULT)
                    for entry in people:entry.delete(0,'end')
            ai_cancel()
            rich.current(profile[0])
            for var,val in zip(custom,profile[1:]):var.set(val)
            density_var.set(detail)
            box.edit_separator();box.delete('1.0','end');box.insert('1.0',s);box.edit_separator();box.mark_set('insert','1.0');box.yview_moveto(0)
            edited()
            if mode.current()==5 and '<|speaker:' in s:infer_tagged(cue.mask(s))
            ai_import()
        except Exception as e:messagebox.showerror('无法打开',str(e))
    open_txt=btn(f,'打开 TXT',insert_file);btn(f,'AI 小说',lambda:insert_file(True),True);btn(f,'试听',lambda:start('旁白：一阵风吹过河面，两个人停下脚步。\n男：你听，远处是不是有人在唱歌？\n女：[laughs] 那是我的手机铃声。' if mode.current()==5 else '猜猜看，今天我带了什么回来？是你最喜欢的草莓蛋糕！'),False)
    btn(f,'清空',lambda:box.delete('1.0','end'))
    if dnd:open_txt.configure(text='打开 TXT')
    f=row()
    label(f,'开播时机   ')
    buffer=ttk.Combobox(f,state='readonly',width=22,values=['合成约 1/3 后播放','合成约 1/2 后播放','首段完成即播放'])
    buffer.current(0);buffer.pack(side='left',padx=(0,14))
    preheat=btn(f,'提前预热',lambda:start(warm=True))
    def cache_dialog(event=None):
        if active or exporting:
            status.set('请等本次合成或导出完成再更改人声缓存。')
            return
        home=Path(__file__).resolve().parent/'resume'
        flag=home/'cache.off'
        win=tk.Toplevel(w);win.title('Turbo Performance · 人声缓存');win.transient(w)
        choice=tk.BooleanVar(win,value=not flag.exists())
        ttk.Checkbutton(win,text='跨章节复用 Drama 3 多角色原声',variable=choice).pack(anchor='w',padx=20,pady=12)
        ttk.Label(win,text='按角色、参考录音、模型和台词区分，保存在本机。关闭后下次开始朗读不读写此缓存。\n单句修正、角色重录和存档续听不受影响。',wraplength=455).pack(anchor='w',padx=20)
        def folder():
            p=home/'TurboCache';p.mkdir(parents=True,exist_ok=True);os.startfile(p)
        def apply():
            if choice.get():flag.unlink(missing_ok=True)
            else:flag.touch()
            win.destroy()
        row=tk.Frame(win);row.pack(pady=12)
        btn(row,'打开缓存目录',folder);btn(row,'确定',apply,True)
        return 'break'
    preheat.bind('<Button-3>',cache_dialog)
    w.bind('<Control-Shift-K>',cache_dialog)
    label(f,'   场景丰富度  ')
    rich=ttk.Combobox(f,state='readonly',width=11,values=cinema.MODES)
    rich.current(3);rich.pack(side='left')
    def changed_scene(event=None):
        nonlocal cached
        ai_cancel();cached=None
        status.set('新合成使用'+rich.get()+'，旧缓存保留原混音')
        if mode.current()==5 and box.get('1.0','end-1c').strip():ai_import()
    rich.bind('<<ComboboxSelected>>',changed_scene)
    def customize_scene():
        top=tk.Toplevel(w);top.title('自定义场景丰富度');top.transient(w);top.grab_set()
        vals=[tk.BooleanVar(value=x.get()) for x in custom]
        for name,var in zip(cinema.LABELS,vals):ttk.Checkbutton(top,text=name,variable=var).pack(anchor='w',padx=22,pady=5)
        def confirm():
            for x,y in zip(custom,vals):x.set(y.get())
            top.destroy();rich.current(4);changed_scene()
        ttk.Button(top,text='应用于新合成',command=confirm).pack(padx=22,pady=10)
    customize=ttk.Button(f,text='自定义',command=customize_scene)
    customize.pack(side='left',padx=5)
    density_group=tk.Frame(settings,bg='#f3f6f5')
    label(density_group,'  拟音细节 ')
    density_text=tk.StringVar(value='100%')
    density_slider=ttk.Scale(density_group,from_=0,to=100,length=120,variable=density_var)
    density_slider.pack(side='left')
    tk.Label(density_group,textvariable=density_text,width=5,bg='#f3f6f5',fg='#12685f').pack(side='left')
    density_timer=None
    def store_density():
        nonlocal density_timer
        density_timer=None
        if journal:
            try:foley_scene.atomic(journal.root/'foley-density.txt',str(amount()))
            except OSError:status.set('拟音密度未能保存')
    def density_changed(*_):
        nonlocal density_timer
        density_text.set(f'{amount()}%')
        if density_timer:w.after_cancel(density_timer)
        density_timer=w.after(350,store_density)
        status.set('拟音 2.0 · 细节 '+str(amount())+'% · 新合成自动应用，现有缓存请点「整章补声」')
    density_slider.bind('<Double-Button-1>',lambda e:density_var.set(100))

    f=row();label(f,'语气   ');style=tk.Entry(f,relief='flat',bg='white',fg='#453c60');style.insert(0,STYLE);style.pack(side='left',fill='x',expand=True,ipady=6)
    peoplerow=row();people=[]
    for title in ['男角名  ','   女角名  ']:
        label(peoplerow,title)
        entry=tk.Entry(peoplerow,width=10,relief='flat');entry.pack(side='left',ipady=5);people.append(entry)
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
    infer_btn=btn(peoplerow,'复核性别与年龄',infer_ages)
    btn(peoplerow,'分角预览',check_cast)
    book_btn=btn(peoplerow,'书库 · 默认',select_book)
    book.trace_add('write',lambda *_:book_btn.configure(text='书库 · '+book.get()[:6]))
    peoplerow.pack_forget()
    def select_role(event=None):
        style.delete(0,'end')
        style.insert(0,role_style(voice.current()))
        style.xview_moveto(0)
        status.set('已选择 '+voice.get()+'，下次播放生效。')
    voice.bind('<<ComboboxSelected>>',select_role)
    f=row();hintrow=f;density_group.pack(in_=hintrow,side='right');density_group.lift();oldhint='双击已合成文字即可重听　·　浅蓝底可播放　·　绿底已读　·　橙底正在读';hint=label(f,oldhint)
    status=tk.StringVar(value='就绪  ·  拖入 TXT 或粘贴正文，选择「开始朗读」。')
    bottom=tk.Frame(w,bg='#f3f6f5');bottom.pack(side='bottom',fill='x',padx=24,pady=5)
    tk.Label(bottom,textvariable=status,bg='#f3f6f5',fg='#425f60',anchor='w').pack(fill='x',pady=3)
    controls=tk.Frame(bottom,bg='#f3f6f5');controls.pack(fill='x')
    folio=tk.Frame(w,bg='#fffefa',padx=22,pady=7)
    folio.pack(fill='x',padx=24,pady=(6,0))
    heading=tk.StringVar()
    def refresh_title(*_):
        name=book.get()
        heading.set('阅读区' if name in ('','默认') else name[:22])
    book.trace_add('write',refresh_title);refresh_title()
    tk.Frame(folio,bg=sea,width=3,height=16).pack(side='left',padx=(0,8))
    tk.Label(folio,textvariable=heading,font=(font,11,'bold'),fg=ink,bg='#fffefa').pack(side='left')
    for shade,title in [('#bb5038','正在读'),('#479675','已读'),('#86a5b3','可回听')]:
        tk.Label(folio,text=title,font=(font,9),fg='#516a6a',bg='#fffefa').pack(side='right',padx=(0,8))
        dot=tk.Canvas(folio,width=11,height=12,bg='#fffefa',highlightthickness=0);dot.pack(side='right',padx=(4,1))
        dot.create_oval(2,3,9,10,fill=shade,outline='')
    tk.Label(folio,text='拖入 TXT  ·  双击已合成文字重听' if dnd else '双击已合成文字重听',font=(font,9),bg='#fffefa',fg='#65807c').pack(side='left',padx=18)
    tk.Frame(w,bg='#e1e9e6',height=1).pack(fill='x',padx=24)
    box=ScrolledText(w,bg='#fffefa',fg='#263c3b',insertbackground=sea,selectbackground='#a6dbcc',selectforeground='#153532',wrap='char',font=(font,13),relief='flat',padx=24,pady=13,spacing2=4,spacing3=9,undo=True,exportselection=False)
    box.pack(fill='both',expand=True,padx=24,pady=(0,2))
    def drop_txt(event):
        try:
            files=w.tk.splitlist(event.data)
            if len(files)!=1 or Path(files[0]).suffix.lower()!='.txt' or not Path(files[0]).is_file():
                status.set('请一次拖入一个 TXT 文件。同名角色表会自动读取。')
                return 'refuse_drop'
            if active or playing or exporting or w.grab_current():
                status.set('请先停止播放、等待导出结束或关闭弹窗，再拖入 TXT。')
                return 'refuse_drop'
            insert_file(path=files[0])
            return 'copy'
        except (tk.TclError,OSError,ValueError):
            status.set('无法读取拖入的路径，请使用「打开 TXT」。')
            return 'refuse_drop'
    if dnd:
        from tkinterdnd2 import DND_FILES
        for target_widget in (w,box.frame,box,open_txt):
            target_widget.drop_target_register(DND_FILES)
            target_widget.dnd_bind('<<Drop>>',drop_txt)
    speed=tk.StringVar(value='首次推理需要预热，同一窗口连续朗读可复用模型。')
    speed_view=tk.Label(bottom,textvariable=speed,bg='#f3f6f5',fg='#183e40',anchor='w')
    def change_engine(event):
        show_cast()
        release()
        if mode.current()==5 and not spans:ai_import()
        engine_label.set(mode.get() + (' · 用所选角色的样音引导，首次自定义风格需生成样音' if mode.current()==4 else ''))
        speed.set('已切换引擎，下次朗读时加载。')
    mode.bind('<<ComboboxSelected>>',change_engine)
    proc=events=go=jobs=early=None
    detail=tk.StringVar(value='默认约 1/3 自动开播。首段就绪后可点「立即开播」，其余段落继续合成。')
    tk.Label(bottom,textvariable=detail,bg='#f3f6f5',fg='#12685f',anchor='w').pack(fill='x')
    current=0
    engine_name=['自动','audio.cpp','Triton × 8','兼容','Drama 3','Drama 3 · 多角色']
    engine_label=tk.StringVar(value='自动选择 · 短文用 audio.cpp，长文用 Triton 八段并行')
    engine_label_view=tk.Label(bottom,textvariable=engine_label,bg='#f3f6f5',fg='#386557',anchor='w')
    parts=[];active=False;paused=False;last=''
    import bisect
    from studio_audio import Replay,RATE
    tape=None;spans=[];playing=False;started=False;position=0;origin=None;rendering=False
    target=1;drag=None;follow_until=0;seeking=False
    box.tag_configure('rendered',foreground='#293f46',background='#edf3f5',underline=False)
    box.tag_configure('heard',foreground='#115641',background='#d6f3e4',underline=False)
    box.tag_configure('saying',foreground='white',background='#bb5038',underline=False)
    box.tag_raise('sel')
    bar=tk.Frame(bottom,bg='#f3f6f5');bar.pack(fill='x',before=controls,pady=4)
    clock=tk.StringVar(value='00:00 / 00:00')
    btn(bar,'从头重听',lambda:seek(0))
    tk.Label(bar,textvariable=clock,fg='#1d514f',bg='#f3f6f5').pack(side='right')
    line=tk.Canvas(bar,bg='#f3f6f5',height=30,highlightthickness=0,cursor='hand2')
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
        line.create_line(8,15,width+8,15,width=6,fill='#c6d9d4',capstyle='round')
        line.create_line(8,15,x,15,width=6,fill='#146f65',capstyle='round')
        line.create_oval(x-6,9,x+6,21,fill='#146f65',outline='')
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
        if blocked():return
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
                if record and i<len(tape.speakers):
                    pace=line_pace.factor(record['mix'].get('events',{}).get(str(i),[]))
                    effective=tape.rates[0]*tape.rates[1+tape.speakers[i]]*pace
                    last+=f' · 本句 {pace:.2f}× · 实际 {effective:.2f}×'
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
    import mix_levels
    volume_vars={k:tk.DoubleVar(value=100) for k in mix_levels.LABELS}
    volume_labels={k:tk.StringVar(value='100%') for k in volume_vars}
    # Both the main transport and mixer operate the same saved post-fader gain.
    bgm_row=tk.Frame(bottom,bg='#e1ede9',padx=10,pady=4)
    bgm_row.pack(fill='x',before=controls,pady=(0,5))
    tk.Label(bgm_row,text='配乐  BGM',font=(font,11,'bold'),bg='#e1ede9',fg='#175e56').pack(side='left')
    bgm_value=volume_vars['BGM']
    bgm_slider=tk.Scale(bgm_row,from_=0,to=400,orient='horizontal',variable=bgm_value,showvalue=False,
        resolution=-1,bigincrement=10,length=310,width=11,sliderlength=18,relief='flat',sliderrelief='flat',
        borderwidth=0,highlightthickness=1,highlightbackground='#e1ede9',highlightcolor='#16776a',
        bg='#16776a',activebackground='#318a7c',troughcolor='#b6d5cd',cursor='hand2',takefocus=1)
    bgm_slider.pack(side='left',fill='x',expand=True,padx=12)
    def bind_fader(slider,value):
        def set_at(e):
            a=slider.coords(0)[0];b=slider.coords(400)[0]
            value.set(max(0,min(400,round((e.x-a)*400/max(1,b-a)))))
            return 'break'
        def bump(delta):
            value.set(max(0,min(400,round(value.get())+delta)))
            return 'break'
        slider.bind('<Button-1>',set_at)
        slider.bind('<B1-Motion>',set_at)
        slider.bind('<Left>',lambda e:bump(-1))
        slider.bind('<Right>',lambda e:bump(1))
    bind_fader(bgm_slider,bgm_value)
    tk.Label(bgm_row,textvariable=volume_labels['BGM'],width=6,anchor='e',bg='#e1ede9',fg='#175e56',font=(font,11,'bold')).pack(side='left',padx=(0,8))
    for label_bgm,percent in [('静音',0),('50%',50),('恢复 100%',100)]:
        ttk.Button(bgm_row,style='TJ.TButton',text=label_bgm,width=10 if percent==100 else 6,command=lambda x=percent:bgm_value.set(x)).pack(side='left',padx=2)
    sound_row=tk.Frame(bottom,bg=bottom.cget('bg'))
    sound_row.pack(fill='x',before=controls,pady=(0,4))
    def sound_fader(col,bus,tint,ink,track):
        sound_row.columnconfigure(col,weight=1,uniform='buses')
        panel=tk.Frame(sound_row,bg=tint,padx=7,pady=3)
        panel.grid(row=0,column=col,sticky='ew',padx=(5,0) if col else (0,5))
        value=volume_vars[bus]
        tk.Label(panel,text=mix_levels.LABELS[bus],font=(font,11,'bold'),bg=tint,fg=ink).pack(side='left')
        ttk.Button(panel,style='TJ.TButton',text='100%',width=6,command=lambda:value.set(100)).pack(side='right')
        tk.Label(panel,textvariable=volume_labels[bus],width=6,font=(font,10,'bold'),bg=tint,fg=ink).pack(side='right')
        slider=tk.Scale(panel,from_=0,to=400,orient='horizontal',variable=value,showvalue=False,
            resolution=-1,length=128,width=11,sliderlength=18,relief='flat',sliderrelief='flat',
            borderwidth=0,highlightthickness=1,highlightbackground=tint,highlightcolor=ink,
            bg=ink,activebackground=ink,troughcolor=track,cursor='hand2',takefocus=1)
        slider.pack(side='left',fill='x',expand=True,padx=6)
        bind_fader(slider,value)
        return slider
    amb_slider=sound_fader(0,'AMB','#e5eef3','#316880','#bed3de')
    sfx_slider=sound_fader(1,'SFX','#f6eae3','#975039','#e1c7bb')
    breath_value=volume_vars['BREATH'];breath_text=volume_labels['BREATH']
    volume_window=None;volume_timer=None
    def volume_values():
        return {k:mix_levels.level(val.get()) for k,val in volume_vars.items()}
    def bind_volume(source):
        if source is not None:source.mix_levels={k:x/100. for k,x in volume_values().items()}
    def save_volume():
        nonlocal volume_timer
        volume_timer=None
        if journal:
            try:mix_levels.store(journal.root,volume_values())
            except OSError as exc:saved_label.set('音量保存失败 · '+str(exc)[:60])
    def move_volume(*_):
        nonlocal volume_timer
        for k,n in volume_values().items():volume_labels[k].set(f'{n}%' if n else '静音')
        bind_volume(tape)
        if volume_timer:w.after_cancel(volume_timer)
        volume_timer=w.after(350,save_volume)
    def open_levels():
        nonlocal volume_window
        if volume_window is not None and volume_window.winfo_exists():
            volume_window.deiconify();volume_window.lift();return
        volume_window=mix_levels.panel(w,volume_vars,volume_labels,nsfw_var)
    def breath_row_state(*_):
        if mode.current()==5 and not focus and expanded:
            breath_row.pack(fill='x',before=export_row,pady=(2,1))
            quick.pack(side='left',padx=0)
        else:breath_row.pack_forget()
    breath_row=tk.Frame(bottom,bg='#f3f6f5')
    btn(controls,'实时音量',open_levels,True).pack(side='right',padx=0)
    quick=tk.Frame(breath_row,bg='#f3f6f5')
    tk.Label(quick,text='角色气声',bg='#f3f6f5',fg='#365654').pack(side='left')
    breath_slider=ttk.Scale(quick,from_=0,to=400,variable=breath_value,length=200)
    breath_slider.pack(side='left',padx=9)
    tk.Label(quick,textvariable=breath_text,width=6,anchor='w',bg='#f3f6f5',fg='#12685f').pack(side='left')
    for caption,value in [('静音',0),('原音量',100),('增强 2×',200)]:
        ttk.Button(quick,text=caption,width=9,command=lambda x=value:breath_value.set(x)).pack(side='left',padx=2)
    nsfw_var.trace_add('write',breath_row_state)
    export_row=tk.Frame(bottom,pady=3,bg='#f3f6f5')
    export_row.pack(fill='x')
    def layout(show,reading):
        nonlocal expanded,focus
        expanded,focus=show,reading
        settings_btn.config(text='收起设置 ▴' if show and not reading else '配音设置 ▾')
        focus_btn.config(text='退出专注  F11' if reading else '专注阅读  F11')
        for panel in (toolbar,settings,bgm_row,sound_row,breath_row,export_row,speed_view,engine_label_view):
            panel.pack_forget()
        if not reading:
            toolbar.pack(before=bottom,fill='x',padx=24,pady=3)
            if show:
                settings.pack(before=bottom,fill='x')
                speed_view.pack(fill='x')
                engine_label_view.pack(fill='x')
            if not (show and compact):
                bgm_row.pack(fill='x',before=controls,pady=(0,5))
                sound_row.pack(fill='x',before=controls,pady=(0,4))
            export_row.pack(fill='x')
            breath_row_state()
    compact=False
    def fit_height(event):
        nonlocal compact
        if event.widget is w:
            if getattr(w,'_narrow',None)!=(event.width<920):
                w._narrow=event.width<920
                for bar8 in (export_row,controls):
                    for b8 in bar8.winfo_children():
                        if isinstance(b8,tk.Button):b8.configure(padx=6 if w._narrow else 12)
                mode.configure(width=19 if w._narrow else 24)
        if event.widget is w and compact!=(event.height<770):
            compact=event.height<770
            if expanded and not focus:layout(True,False)
    w.bind('<Configure>',fit_height,add='+')
    w.bind('<F11>',lambda e:layout(expanded,not focus))
    w.bind('<Escape>',lambda e:layout(expanded,False) if focus else None)
    exporting=False;exit_after=False
    def export_mp3():
        if blocked():return
        nonlocal exporting
        if exporting:return
        source=tape
        if not source or source.closed or not source.bounds[-1]:
            messagebox.showinfo('导出 MP3','请先合成至少一段音频。',parent=w);return
        try:
            from auto_mp3 import capture
            auto_job=capture(source,record)
        except Exception as exc:
            messagebox.showerror('MP3 导出失败',str(exc),parent=w);return
        frames=source.bounds[-1]
        count=len(source.bounds)-1
        partial=count<source.total_parts
        desc=(f'已合成部分 {count}/{source.total_parts} 段' if partial else '全部已合成音频')
        if record and record.get('mix',{}).get('desk_version'):desc+=' · 多轨编辑版'
        prefix=desc
        applied=' · 已应用当前语速' if auto_job else ''
        if auto_job and auto_job['plan'].get('_export_levels'):
            applied+=' · '+'、'.join(mix_levels.LABELS[k]+' '+str(round(g*100))+'%' for k,g in auto_job['plan']['_export_levels'].items())
        desc+=applied if auto_job else ' · '+stamp(frames)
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
                if k=='progress':mpbtn.config(text=('混音导出 ' if auto_job else '导出中 ')+f'{x}%');continue
                reset()
                if k=='error':messagebox.showerror('MP3 导出失败',x,parent=w)
                elif not exit_after:messagebox.showinfo('MP3 已导出',prefix+' · '+stamp(x)+applied+'\n'+str(path),parent=w)
                return
            w.after(90,finish)
        try:
            path=filedialog.asksaveasfilename(parent=w,title='导出 MP3 · '+desc,defaultextension='.mp3',filetypes=[('MP3 音频','*.mp3')],initialfile=filename,confirmoverwrite=True)
            if not path:reset();return
            def run():
                try:
                    from mp3_export import encode
                    def progress(pct):events_mp.put(('progress',pct))
                    if auto_job:
                        from auto_mp3 import encode_adjusted
                        length=encode_adjusted(source,auto_job,RATE,path,progress)
                    else:
                        encode(source,frames,RATE,path,progress)
                        length=frames
                    events_mp.put(('done',length))
                except Exception as e:events_mp.put(('error',str(e)))
            threading.Thread(target=run,daemon=True).start()
            w.after(90,finish)
        except Exception as e:
            reset()
            messagebox.showerror('MP3 导出失败',str(e),parent=w)
    import role_patch,sentence_edit
    swap=None
    def edit_sentence(event=None):
        nonlocal paused
        if active or inflight or exporting or swap:
            status.set('请先停止合成或等待当前任务结束。');return 'break'
        if not spans or not journal or not record or not tape or mode.current()!=5:
            status.set('请先恢复多角色朗读，在已合成的正文中选一句。');return 'break'
        problem=role_patch.check(record,journal.current)
        if problem:status.set(problem);return 'break'
        try:where=sentence_edit.pick(box,record)
        except ValueError as ex:status.set(str(ex));return 'break'
        if playing and not paused:toggle()
        def submit(request):
            return replace_roles(record['names16'],record['cast'],record.get('ages') or age_tags,record.get('locks') or locked,request)
        sentence_edit.dialog(w,record,names,where,submit)
        return 'break'
    box.bind('<Control-Return>',edit_sentence)
    def right_sentence(event):
        if not box.tag_ranges('sel'):box.mark_set('insert',f'@{event.x},{event.y}')
        return edit_sentence()
    box.bind('<Button-3>',right_sentence)
    btn(controls,'单句修正',edit_sentence,True)

    def post_audio(rates=None):
        if blocked():return
        return replace_roles(role_names,casting(),age_tags,locked,post=True,rates=rates)
    import live_tempo
    speed_window=None
    def bind_rates(t,d):
        nonlocal speed_window
        if speed_window is not None and speed_window.winfo_exists():speed_window.destroy()
        speed_window=None
        bind_volume(t)
        if not journal:return
        try:live_tempo.configure(t,d,journal.root)
        except Exception as exc:messagebox.showwarning('读取语速失败',str(exc),parent=w)
    pending_speed_save=None
    def request_speed_save():
        nonlocal pending_speed_save
        if pending_speed_save:w.after_cancel(pending_speed_save)
        def flush():
            nonlocal pending_speed_save
            pending_speed_save=None
            if not playing or paused:save()
        pending_speed_save=w.after(900,flush)
    def speed_dialog():
        nonlocal speed_window
        if speed_window is not None and speed_window.winfo_exists():
            speed_window.deiconify();speed_window.lift();return
        if not record or not tape or not spans or not record.get('cast') or mode.current()!=5:
            messagebox.showinfo('语速','请先恢复多角色朗读缓存。',parent=w);return
        import chapter_fill
        source=tape;data=record
        def change(idx,vals):
            if source is not tape or data is not record or source.closed:return
            source.set_rates(vals)
            live_tempo.store(journal.root,data,idx,vals[idx])
            if idx and str(idx-1) in data.get('local_speeds',{}):request_speed_save()
        def identify(i,name):
            if source is not tape or data is not record or source.closed:return
            data.setdefault('speed_names',{})[str(i)]=name
            rates=live_tempo.load(journal.root,data)
            if not any(k in live_tempo.read(journal.root).get(data.get('book') or '默认',{}) for k in live_tempo.aliases(journal.root,data)[i]):
                rates[i+1]=source.rates[i+1]
            live_tempo.store(journal.root,data,i+1,rates[i+1])
            request_speed_save()
            return rates[i+1]
        speed_window=chapter_fill.dialog(w,data,post_audio,source,change,identify)
    def replace_roles(ns,vs,ages,locks,request=None,post=False,rates=None):
        nonlocal proc,jobs,events,go,early,current,swap,remix_win,playing,paused
        import uuid,copy
        problem=''
        if active or exporting or inflight or swap:problem='请先结束正在进行的合成、导出或分角。'
        elif not journal or not record or not tape or not spans or mode.current()!=5:problem='请先恢复多角色缓存。'
        elif book.get()!=record.get('book','默认') or list(ns)!=record.get('names16',ns):
            problem='角色表或书库已改变。局部换声只修改音色，请保留原角色名和编号。'
        else:
            problem=role_patch.check(record,journal.current)
            if post:
                if len(tape.times)!=len(record['parts']) or not record.get('mix',{}).get('stereo') or not record.get('dry_bounds'):problem='请先完成带立体声混音的多角色章节。未改动当前缓存。'
                elif box.get('1.0','end-1c')!=record['text'] or role_patch.changed(record,vs):problem='文字或音色有未应用的更改，请先完成单句修正或局部换声。'
                elif rates is None and policy()[0]==0:problem='纯净阅读不补声，请先选择沉浸模式。'
            elif not request and not problem and not role_patch.has_change(record,vs):problem='已缓存的段落中没有改过音色的角色。'
        if problem:
            messagebox.showinfo('缓存后期' if post else '局部换声',problem,parent=w);return False
        if not post:
            lines=record['spoken'];scope=set(role_patch.changed(record,vs))
            if request:scope.add(request[4])
            subset=list(lines)
            if request:subset[request[0]]=(f'<|speaker:{request[4]}|>'+request[3])
            if record.get('cast_checked')!=cast_audit.digest(lines,ns,vs,ages,locks) or request and request[4]!=bank.who(lines[request[0]]):
                result=audit_cast(subset,ns,vs,ages,locks,pinned=scope if request else (),scope=scope)
                if not result:return False
                vs,ages,locks=result
                if not request and not role_patch.has_change(record,vs):
                    status.set('复核后音色与缓存相同，无需重录');return False
        if proc is not None and current!=5:release()
        if playing:
            tape.command('pause');playing=paused=False;pausebtn.config(text='暂停')
        audio_poll();save()
        d=copy.deepcopy(record)
        d.update(times=tape.times.copy(),bounds=tape.bounds.copy(),pos=position,ages=list(ages),locks=list(locks))
        if request:d['_sentence']=request
        else:d.pop('selection',None)
        ids=[request[0]] if request else role_patch.affected(d,vs);dest=journal.current.with_name(uuid.uuid4().hex+'.pcm')
        changed=sorted(set(bank.who(d['spoken'][i]) for i in ids) | (role_patch.bound_roles(d)&role_patch.changed(d,vs)))
        current=5
        if proc is None or not proc.is_alive():
            jobs=mp.Queue();events=mp.Queue();go=mp.Event();early=mp.Event()
            proc=mp.Process(target=worker,args=(jobs,events,go,5,early),daemon=True);proc.start()
        go.set()
        top=remix_win=tk.Toplevel(w);top.title('单句重录并重混' if request else '局部换声并重混');top.transient(w)
        desc=bank.title(ns,request[4])+' · 单句修正' if request else '、'.join(bank.title(ns,i) for i in changed)
        if post:
            desc='整章补声' if rates is None else '调整语速'
            top.title(desc+' · 保留原始干声')
        ttk.Label(top,text=f'{desc} · 重录 {len(ids)} 段，复用 {len(d["times"])-len(ids)} 段',wraplength=440,padding=14).pack()
        msg=tk.StringVar(value='准备读取缓存…')
        ttk.Label(top,textvariable=msg,padding=10).pack()
        swap=(dest,msg,time.perf_counter(),top)
        def cancel():
            if swap:
                release()
                status.set('已取消重录 · 原朗读缓存保留')
        ttk.Button(top,text='取消并保留原音频',command=cancel).pack(pady=10)
        top.protocol('WM_DELETE_WINDOW',cancel)
        top.grab_set()
        if post and rates is None:d['foley_density']=amount()
        if post:jobs.put(('chapter_fill',journal.current,d,dest,policy(),group_enabled(),True,rates))
        else:jobs.put(('replace_roles',journal.current,d,dest,tuple(vs)))
        return True
    def clear_swap():
        nonlocal swap
        if not swap:return
        dest,_,_,top=swap;swap=None
        if journal.current!=dest:role_patch.discard(dest)
        top.destroy()
    def finish_swap(data):
        nonlocal tape,record,position,started,seeking,last,parts,spans,target,cached
        dest,_,begin,_=swap
        d,stats=data;old=tape;prev=journal.current
        if stats.get('noop'):
            clear_swap();status.set(stats['noop']);return
        fresh=Replay(dest,d,d['parts'])
        try:
            fresh.total_parts=len(d['parts']);fresh.complete=True
            if fresh.bounds!=d['bounds']:raise IOError('缓存长度校验失败')
            journal.save(d,fresh)
        except Exception:
            fresh.close();raise
        tape=fresh;record=d;journal.current=dest;position=d['pos'];started=seeking=False
        bind_rates(fresh,d)
        old.close();role_patch.discard(prev)
        if stats.get('post'):
            clear_swap();cached=None;box.tag_remove('saying','1.0','end')
            last=stats['title'];status.set(last)
            detail.set(f'复用 {len(fresh.times)} 段原人声 · 用时 {time.perf_counter()-begin:.1f} 秒 · 点「继续上次」续听')
            speed.set('补声前后 MP3 已保存 · '+stats['folder'] if stats['folder'] else '已同步播放进度和音效 · 可直接导出 MP3')
            draw();save()
            if stats['folder']:
                try:
                    import os as shell
                    shell.startfile(stats['folder'])
                except OSError:pass
            return
        if stats.get('sentence'):
            parts=d['parts'];spans=d['spans'];target=d['target'];cached=None
            box.delete('1.0','end');box.insert('1.0',d['text']);box.edit_reset();box.edit_modified(False)
            reset_tags()
            for a,b in spans[:len(fresh.times)]:box.tag_add('rendered',a,b)
            for a,b in zip(d['heard'][::2],d['heard'][1::2]):box.tag_add('heard',a,b)
            a,b=spans[stats['rendered'][0]]
            box.mark_set('insert',a);box.see(a)
        else:
            restore_cast(d['names16'],d['cast'],d['ages'],d['locks']);remember()
        clear_swap()
        box.tag_remove('saying','1.0','end')
        last=('单句修正完成' if stats.get('sentence') else '局部换声完成')+f' · 重录 {len(stats["rendered"])} 段 · 复用 {stats["reused"]} 段 · 用时 {time.perf_counter()-begin:.2f} 秒'
        status.set(last);engine_label.set(stats['label'])
        speed.set(f'人声推理 {stats["inference"]:.2f} 秒 · 混音 {stats["mix"]:.2f} 秒 · 点「继续上次」续听')
        summary='已更新第 '+ '、'.join(str(i+1) for i in stats['rendered'][:12])+' 段'+(' 等' if len(stats['rendered'])>12 else '') if stats['rendered'] else '已更新气声'
        info=d.get('mix') or {}
        if info.get('breath_hits'):summary+=f" · 复用角色气声 {info['breath_hits']} 处"
        if info.get('breath_missing'):summary+=' · 已跳过 '+info['breath_missing'][0]
        detail.set(summary)
        draw();save()
    remix_win=None
    def remix_audio(voice_mode=False,desk=False):
        if blocked():return
        nonlocal remix_win,playing,paused
        if active or exporting or inflight:
            status.set('请先等待合成或导出结束，也可停止合成后重混已完成部分。');return
        import remix
        if voice_mode:
            import voice_panel
            if not (journal and record and tape and tape.times and spans):
                if mode.current()!=5:
                    status.set('请切换至 Drama 3 · 多角色，或恢复已缓存的朗读。');return
                remix_win=voice_panel.panel(w,box,None,None,None,names,None);return
            try:voice_panel.source(journal,record)
            except ValueError as e:messagebox.showinfo('人声特效',str(e),parent=w);return
        problem='' if voice_mode else remix.reason(journal,record,tape)
        if problem or not spans:
            messagebox.showinfo('重新混音',problem or '正文已修改，请先恢复对应朗读。',parent=w);return
        if playing:
            tape.command('pause');playing=paused=False;pausebtn.config(text='暂停')
        save()
        def commit(dest,d,elapsed):
            nonlocal tape,record,started,last,seeking
            old=tape;prev=journal.current
            d['pos']=position;d['times']=old.times.copy()
            fresh=Replay(dest,d,d['parts'])
            fresh.total_parts=len(d['parts']);fresh.complete=True
            try:
                if fresh.bounds!=old.bounds:raise IOError('新音轨长度不匹配')
                journal.save(d,fresh)
            except Exception:
                fresh.close();raise
            journal.current=dest;tape=fresh;record=d;started=seeking=False
            bind_rates(fresh,d)
            old.close()
            for p in (prev,prev.with_suffix('.dry')):
                try:p.unlink(missing_ok=True)
                except OSError:pass
            last=f'重混完成 · 复用 {len(fresh.times)} 段人声 · {elapsed:.2f} 秒 · '+(d.get('material_notice') or '点继续上次或导出 MP3')
            status.set(last);speed.set('人声未重新合成 · '+str({k:d['mix']['config'][k] for k in ('BGM','AMB','SFX')}));draw()
        if desk:
            if not record['mix'].get('stereo') or record['mix'].get('voice_only'):
                messagebox.showinfo('多轨编辑','请先载入带分轨的立体声朗读。',parent=w);return
            try:
                import desk_ui
                remix_win=desk_ui.open_editor(w,journal.current,record,tape,position,commit,export_mp3,True)
            except Exception as exc:messagebox.showerror('多轨编辑',str(exc),parent=w)
        elif voice_mode:
            remix_win=voice_panel.panel(w,box,journal,record,tape,names,commit)
        else:remix_win=remix.dialog(w,journal,record,tape,commit)
    btn(export_row,'多轨编辑',lambda:remix_audio(desk=True),True).pack(side='right',padx=3)
    btn(export_row,'整章补声',post_audio,True).pack(side='right',padx=3)
    btn(export_row,'语速',speed_dialog,True).pack(side='right',padx=3)
    btn(export_row,'人声特效',lambda:remix_audio(True),True).pack(side='right',padx=3)
    btn(export_row,'重新混音',remix_audio,True).pack(side='right',padx=4)
    library=None
    def open_library():
        nonlocal library
        if library is not None and library.winfo_exists():
            library.deiconify();library.lift();return
        try:
            import sound_library
            library=sound_library.show(w,box)
        except Exception as ex:messagebox.showerror('声音库',str(ex))
    libbtn=btn(export_row,'声音库 / 混音',open_library)
    libbtn.pack(side='right',padx=5)
    mpbtn=btn(export_row,'导出 MP3',export_mp3,True)
    mpbtn.pack(side='right',padx=0)
    mpbtn.config(state='disabled')
    tk.Label(export_row,textvariable=saved_label,bg='#f3f6f5',fg='#526477',anchor='w').pack(side='left',fill='x',expand=True)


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
            density_var.set(foley_scene.density(journal.root));density_text.set(f'{amount()}%')
            density_var.trace_add('write',density_changed)
            for k,n in mix_levels.load(journal.root).items():
                volume_vars[k].set(n)
                volume_labels[k].set(f'{n}%' if n else '静音')
                volume_vars[k].trace_add('write',move_volume)
            d=journal.load()
            if not d:return
            if not d.get("nsfw_on",True):d["scene_revision"]=0
            d["nsfw_on"]=True
            parts=d['parts'];target=d['target'];current=d['engine']
            box.insert('1.0',d['text']);box.edit_reset();box.edit_modified(False)
            spans=d['spans']
            voice.current(d['role']);mode.current(d['mode']);buffer.current(d['buffer'])
            style.delete(0,'end');style.insert(0,d['style']);style.xview_moveto(0)
            names_file=journal.root/(d['id']+'.names.json')
            if names_file.is_file() and d.get('cast') and not d.get('selection'):
                import json as _names_json
                entry=_names_json.loads(names_file.read_text('utf8'))
                if entry['book']==d.get('book') and entry['cast']==d['cast']:
                    for slot_key,name in entry['roles'].items():
                        if not d['names16'][int(slot_key)]:d['names16'][int(slot_key)]=name
            restore_cast(d.get('names16') or ['旁白']+['']*15,d.get('cast') or cp.DEFAULT,d.get('ages'),d.get('locks') or ([bool(n) for n in d.get('names16') or ['旁白']+['']*15] if d.get('cast') else None))
            for e,val in zip(people,d.get('people',['',''])):e.insert(0,val)
            book.set(d.get('book','默认'))
            if d.get('selection'):restore_cast(*d['selection'])
            if d.get('cast') and (d.get('voice_repaired') or not (journal.root/'voices.json').exists()):remember()
            saved_mode=d.get('cinema',[3])
            rich.current(saved_mode[0])
            for var,val in zip(custom,saved_mode[1:]):var.set(val)
            crowd_var.set(d.get('crowd_on',True))
            ai_var.set(d.get('use_ai',True))
            auto_var.set(d.get('director_on',d.get('decisions') is None))
            if d.get('decisions') is not None and same_policy(d) and d.get('scene_revision')==9:cached=(ai_key(),d['decisions'],d.get('layout'))
            show_cast()
            tape=Replay(journal.current,d,parts)
            bind_rates(tape,d)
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
            last=('已修正角色音色 · ' if d.pop('voice_repaired',False) else '')+'已恢复上次朗读 · 点击「继续上次」续听'
            status.set(last);speed.set('已缓存的音频可直接播放，不重新合成')
            detail.set(f'已恢复 {len(tape.times)} / {len(parts)} 段 · 可回听 {stamp(tape.bounds[-1])}')
            engine_label.set('上次使用 · '+engine_name[current])
            saved_label.set('本机自动保存 · 上次听到 '+stamp(position))
        except Exception as exc:
            saved_label.set('无法恢复或保存，请检查是否已打开另一窗口：'+str(exc)[:72])
    def audit_cast(lines,ns,voices,ages,locks,rows=(),unknown=0,pinned=(),scope=None):
        import review_panel
        vs=list(voices);ages=list(ages);locks=list(locks)
        report=cast_audit.inspect(lines,ns,vs,ages,locks,rows,unknown)
        if journal:
            known=memory.load(journal.root).get(book.get(),{})
            hits=memory.links('\n'.join(lines),known)
            for item in report:
                i=item['i']
                if not i:continue
                records=[known[n] for n in memory.keys(ns[i]) if n in known]
                people_seen={p[3] for p in records}|hits.get(i,set())
                issue=''
                if len(people_seen)>1:issue='同一编号出现多个书库人物，请核对原稿'
                elif hits.get(i) and not records:issue='原文提示为 '+next(iter(hits[i]))+'，请核对角色名'
                elif records and records[0][0]!=item['voice'] and not locks[i]:
                    issue='与书库音色不同，原声为 '+names[records[0][0]]
                if issue:item['why']='、'.join(filter(None,[issue,item['why']]))
        if scope is not None:report=[r for r in report if r['i'] in scope]
        for item in report:
            i=item['i']
            if i in pinned and item['voice']!=vs[i]:
                item.update(why='已缓存相同角色，请先局部换声或确认保留当前音色',voice=vs[i])
        if not review_panel.confirm(w,report,names):
            status.set('已取消渲染 · 原缓存未替换');return
        for item in report:
            i=item['i']
            if not i:continue
            if i in pinned and item['voice']!=vs[i]:
                messagebox.showinfo('已有缓存','此角色已有录音，请先在角色音色对照中局部换声。',parent=w);return
            if item['why'] and (item['voice']!=vs[i] or item['kind']!=ages[i]):locks[i]=True
            vs[i]=item['voice'];ages[i]=item['kind']
        changed=[str(r['i']) for r in report if r['changed'] and not r['why']]
        detail.set(f'角色复核完成 · {len(report)} 项'+(' · 已修正 '+ '、'.join(changed)+' 号' if changed else ''))
        return vs,ages,locks
    def resume():
        if blocked():return
        ai_cancel()
        nonlocal parts,active,proc,jobs,events,go,early,current,paused,started,last
        if not record or not tape or active:return
        if not spans:
            status.set('正文已编辑，原音频仍可用进度条回听。请重新打开听笺恢复原文。');return
        parts=record['parts'];count=len(tape.times)
        if count<len(parts):
            if record['engine']==5:
                lines=record['spoken'];ns=record.get('names16') or ['旁白']+['']*15
                vs=record['cast'];ages=record.get('ages') or ['未定']*16;locks=record.get('locks') or [True]*16
                if record.get('cast_checked')!=cast_audit.digest(lines,ns,vs,ages,locks):
                    result=audit_cast(lines,ns,vs,ages,locks,pinned={bank.who(t) for t in lines[:count]})
                    if not result:return
                    vs,ages,locks=result
                    record.update(cast=vs,ages=ages,locks=locks,cast_checked=cast_audit.digest(lines,ns,vs,ages,locks))
                    import breath_cache
                    breath_cache.refresh(record)
                    save()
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
            jobs.put((record.get('spoken') or parts,target,set(record['ends']),tuple(record['cast']) if current==5 else ROLES[record['role']][1],record['style'],count,record.get('mix'),record.get('mixstate'),True))
            engine_label.set('断点续听 · '+engine_name[current])
            speed.set(f'已跳过 {count} 段缓存，从第 {count+1} 段继续合成')
            last='正在续接后续段落…';status.set(last)
            if not count:started=False;return
        if count and position>=tape.bounds[-1] and count<len(parts):
            seek(max(0,position-RATE//4))
        else:seek(0 if position>=tape.bounds[-1] else position)
    def quit_app():
        nonlocal exit_after
        if remix_win is not None and remix_win.winfo_exists():remix_win.lift();return
        if exporting:
            exit_after=True;mpbtn.config(text='导出后退出');status.set('正在保存 MP3，完成后将自动退出。');return
        if active and proc and proc.is_alive():
            poll()
        else:audio_poll()
        save()
        release()
        if tape:tape.close()
        if density_timer:w.after_cancel(density_timer);store_density()
        if volume_timer:
            w.after_cancel(volume_timer);save_volume()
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
        clear_swap()
        nowbtn.config(state="disabled")
        engine_label.set('已释放 · '+mode.get())
        active=paused=False;buffer.config(state='readonly');lock_cast(False);mode.config(state='readonly');pausebtn.config(text='暂停');detail.set('');status.set('已停止并释放显存，已合成部分仍可重听')
    def start(txt=None,warm=False,base=None):
        nonlocal proc,events,go,jobs,parts,active,paused,last,current,early
        nonlocal tape,position,started,playing,target,drag,seeking,record
        if exporting:status.set('正在保存 MP3，请稍后再开始新任务。');return
        if active or playing:status.set('请先停止当前朗读，再启动新任务。');return
        if not warm and mode.current()==5 and (txt is None or base):infer_tagged(ai_key()[0])
        if (txt is None and not warm and record and spans and not box.tag_ranges('sel')
            and mode.current()==5 and record.get('engine')==5 and record.get('cast') and tape and tape.times
            and role_names==record.get('names16') and book.get()==record.get('book','默认')
            and aliases()==record.get('people',['','']) and record.get('use_ai',ai_var.get())==ai_var.get()
            and record.get('director_on',auto_var.get())==auto_var.get() and same_policy(record) and record.get('spoken')
            and role_patch.has_change(record,casting())):
            if journal and not role_patch.check(record,journal.current):
                replace_roles(role_names,casting(),age_tags,locked);return
            if not messagebox.askyesno('原缓存无法局部换声','缺少独立人声。要重新合成全文并替换原缓存吗？',parent=w):return
        if txt is None and not warm and record and spans and not box.tag_ranges('sel') and voice.current()==record['role'] and mode.current()==record['mode'] and same_policy(record) and (mode.current()!=5 or (casting()[:len(record['cast'])]==tuple(record['cast']) and role_names==record.get('names16',role_names) and aliases()==record.get('people',['','']) and record.get('use_ai',ai_var.get())==ai_var.get() and record.get('director_on',auto_var.get())==auto_var.get() and same_policy(record))) and (style.get().strip() or role_style(voice.current()))==record['style']:
            resume();return
        if txt is None:
            base='sel.first' if box.tag_ranges('sel') else '1.0'
            txt=box.get(base,'sel.last' if base=='sel.first' else 'end-1c')
        fseed={};fstate={};fpool=[];spoken=None;unknown=0;decisions=None;layout=None;mixplan={};missing=[];audit_rows=[];checked=None
        original=txt
        prior=box.get('1.0',base) if base and not warm else ''
        if not warm:
            try:
                if mode.current()!=5 or cue.RESERVED.search(cue.mask(txt)):cue.parse(txt)
            except ValueError as ex:cue_errors('混音标签',ex);return
            txt=cue.mask(txt)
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
                    if not ai_ready(key,lambda:start(original,base=index)):return
                    decisions,layout=cached[1:]
                    left=len(box.get('1.0',index))
                    resolved=routed(decisions)
                    audit_rows=[row for row in resolved if row[1]>left and row[0]<left+len(txt)]
                    newparts,first,ends,spoken,unknown=nai.make_plan(key[0],buffer.current(),resolved,left,left+len(txt))
                else:
                    if base and ai_var.get() and '<|speaker:' in key[0]:
                        if tagged_review[0]!=key:
                            index=box.index(base)
                            if not ai_ready(key,lambda:start(original,base=index)):return
                        audit_rows=tagged_review[1]
                    newparts,first,ends,spoken,unknown=cp.plan(txt,buffer.current(),prefix,aliases())
            except ValueError as ex:messagebox.showerror('多角色稿件',str(ex));return
        else:
            if not warm and '<|speaker:' in txt:
                status.set('检测到分角色稿，请在右上角选择 Drama 3 · 多角色。');return
            newparts,first,ends=plan(txt,buffer.current())
        if not newparts and not warm:status.set('请先输入文章或打开 TXT 文件');return
        if not warm:
            try:
                cues=director.schedule(layout,key[0],left,newparts) if layout else cue.schedule(original,newparts,prior)
                if mode.current()==5 and not layout and (cues or "<|speaker:" in original):cues=cinema.score(cues,newparts,spoken,policy(),group_enabled())
                if decisions and not layout:
                    cues=line_pace.attach(cues,newparts,director.offsets(key[0],newparts,left),decisions)
                if mode.current()!=5 or not group_enabled():cues={k:[e for e in seq if e[0]!='EXTRA'] for k,seq in cues.items()}
                if mode.current()==5 and base:
                    fpool=[[ix,[b,k,'',o]] for ix,seq in cues.items() for b,k,o in seq if b=='SFX' and isinstance(o,dict) and o.get('_detail')=='life']
                    cues,fseed,fstate=stage_foley(cues,newparts,spoken,layout,list(director.offsets(key[0],newparts,left)) if layout else None,decisions or ())
                mixplan,missing=cue.resolve(cues,nsfw=True)
            except ValueError as ex:cue_errors('混音标签',ex);return
        import engines
        chosen=engines.select(newparts,mode.current())
        if warm:newparts,first,ends=[],0,set()
        elif not newparts:status.set('请先输入文章或打开 TXT 文件');return
        if not warm and chosen==5 and base:
            result=audit_cast(spoken,role_names,casting(),age_tags,locked,audit_rows,unknown)
            if not result:return
            restore_cast(role_names.copy(),*result)
            remember()
            checked=cast_audit.digest(spoken,role_names,casting(),age_tags,locked)
            import breath_cache
            missing.extend(breath_cache.bind(mixplan,spoken,role_names,casting(),age_tags))
        parts=newparts
        if not warm and chosen==5 and mixplan.get('stereo'):
            try:
                mixplan['rates']=live_tempo.load(journal.root,dict(book=book.get(),names16=role_names)) if journal else [1.10]+[1.]*16
            except Exception as exc:
                messagebox.showerror('读取语速失败',str(exc),parent=w);return
        if proc is not None and (current!=chosen or (chosen==4 and getattr(proc,'role_key',None)!=(voice.current(),style.get().strip()))):release()
        if not warm:
            save()
            if tape:tape.close()
            record=None;started=playing=seeking=False;position=0;drag=None;target=first
            locate(txt,base,chosen==5)
            restore_btn.config(state='disabled')
            if spans and journal:
                try:
                    data=dict(foley_optional=fpool,foley_density=amount(),foley_seed=fseed,foley_state=fstate,cast_checked=checked,book=book.get(),dry_bounds=[0] if mixplan else None,channels=2 if mixplan.get("stereo") else 1,mix=mixplan,mixstate=None,ages=age_tags.copy(),locks=locked.copy(),names16=role_names.copy(),director_on=auto_var.get(),cinema=policy(),crowd_on=crowd_var.get(),nsfw_on=True,scene_revision=9,layout=layout,use_ai=ai_var.get(),decisions=decisions,people=aliases() if chosen==5 else ['',''],cast=casting() if chosen==5 else None,spoken=spoken,parts=parts,target=target,ends=list(ends),engine=chosen,mode=mode.current(),role=voice.current(),buffer=buffer.current(),style=style.get().strip() or role_style(voice.current()),text=box.get('1.0','end-1c'),spans=spans,heard=[])
                    tape=Replay(journal.new(data),channels=data["channels"]);record=data;bind_rates(tape,data);save()
                except Exception as e:
                    saved_label.set('自动保存不可用：'+str(e)[:80]);tape=Replay(channels=2 if mixplan.get("stereo") else 1)
            else:
                tape=Replay(channels=2 if mixplan.get("stereo") else 1)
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
        if missing:saved_label.set('未匹配声音，已跳过：'+'、'.join(missing[:3]))
        jobs.put((spoken or parts,first,ends,casting() if current==5 else ROLES[voice.current()][1],style.get().strip() or role_style(voice.current()),0,mixplan,None,bool(record and not warm)))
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
        nonlocal active,last,paused,proc,events,jobs,go,early
        if proc is not None:
            try:
                while True:
                    kind,x=events.get_nowait()
                    if kind=='swap_step':
                        if swap:swap[1].set(x)
                        continue
                    if kind in ('swap_ok','swap_fail'):
                        try:
                            if kind=='swap_fail':raise RuntimeError(x)
                            finish_swap(x)
                        except Exception as exc:
                            clear_swap();messagebox.showerror('缓存更新未完成',str(exc),parent=w)
                        continue
                    if kind=='error':
                        release()
                        if current not in (3,5):
                            mode.current(3)
                            x+='\n已切至兼容模式，请重新点击朗读。'
                        status.set('朗读失败，请查看提示');messagebox.showerror('朗读失败',x);break
                    if kind=='ready' and parts:last='准备合成开播所需段落…'
                    if kind=='gpu_resume':
                        try:
                            if not active or not record or not tape or len(tape.times)!=x or current!=record['engine']:
                                raise RuntimeError('缓存段数与合成进度不一致')
                            save()
                            continuation=_continue_gpu(record,x)
                            child_jobs=mp.Queue();child_events=mp.Queue()
                            child_go=mp.Event();child_early=mp.Event();child_go.set()
                            newproc=mp.Process(target=worker,args=(child_jobs,child_events,child_go,current,child_early),daemon=True)
                            if current==4:newproc.role_key=getattr(proc,'role_key',None)
                            proc.terminate();proc.join(2)
                            if proc.is_alive():proc.kill();proc.join(2)
                            newproc.start()
                            proc,jobs,events,go,early=newproc,child_jobs,child_events,child_go,child_early
                            jobs.put(continuation)
                            engine_label.set(f'显存已恢复 · 保留 {x} 段，从第 {x+1} 段重新加载显卡引擎')
                        except Exception as exc:
                            release();status.set('切换显卡未完成，请点继续上次 · '+str(exc)[:80])
                        break
                    if kind=='fish':engine_label.set(x)
                    if kind=='speed':
                        secs,elapsed,hits=x
                        ratio=f'新合成 {secs/elapsed:.2f} 倍实时' if elapsed else '已复用缓存'
                        speed.set(f'{ratio}   ·   新合成 {secs:.1f} 秒音频   ·   推理 {elapsed:.1f} 秒   ·   复用 {hits} 段')
                    if kind=='mixed':
                        cost,issues=x
                        speed.set(speed.get()+('  ·  立体声' if tape and tape.channels==2 else '')+f'  ·  混音 {cost:.2f} 秒')
                        if issues:
                            note=_mix_notice(issues,(record or {}).get('mix') or {})
                            if note:engine_label.set(note)
                    if kind=='extra' and record:record['mix'].setdefault('extras',{})[x[0]]=x[1]
                    if kind=='choir' and record:record['mix'].setdefault('choir',{})[x[0]]=x[1]
                    if kind=='audio':
                        i,y=x[:2]
                        try:
                            if record and len(x)>4 and record.get('dry_bounds'):
                                import remix
                                remix.append(journal.current,record,i,x[4])
                            tape.add(parts[i],y,x[2] if len(x)>2 else None)
                        except OSError as exc:
                            release();status.set('音频存储失败：'+str(exc));break
                        if record and len(x)>3:record['mixstate']=x[3]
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
                        else:
                            tape.complete=True
                            if journal and record:
                                try:foley_scene.save(journal.root,record.get('book'),record.get('foley_state'))
                                except OSError:detail.set('拟音人物状态未能保存')
                        if record:restore_btn.config(state='normal')
                        save()
                    if not paused:status.set(last)
            except queue.Empty:pass
            if proc is not None and not proc.is_alive():release();status.set('推理进程退出，请检查显存和驱动。')
        audio_poll()
        w.after(45,poll)
    btn(controls,'开始朗读',start,True).pack(side='left',before=controls.pack_slaves()[0],padx=(0,7))
    btn(controls,'从光标读',lambda:start(box.get('insert','end-1c'),base='insert'))
    nowbtn=btn(controls,'立即开播',listen_now,True)
    nowbtn.config(state='disabled')
    pausebtn=btn(controls,'暂停',toggle)
    btn(controls,'停止并释放显存',release)
    w.protocol('WM_DELETE_WINDOW',quit_app)
    recall();layout(False,False);tick_save()
    def cache_music():
        try:
            import score_cache
            score_cache.scan(cue.LIB,1)
        except OSError:pass
    w.after(4500,lambda:threading.Thread(target=cache_music,daemon=True).start())
    poll();w.mainloop()
if __name__=='__main__':
    mp.freeze_support()
    main()



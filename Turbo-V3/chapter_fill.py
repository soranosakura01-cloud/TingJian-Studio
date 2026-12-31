"""Non-destructive chapter postproduction. All speaker tempo settings are absolute."""
import os,json,hashlib,subprocess as sp,time,shutil,re
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import cue_sheet as cue,extras,cinema,role_patch,remix,voice_bank as bank
import shutil
exe=Path(__file__).with_name('tj_tempo.exe')
if not exe.exists() and shutil.which('ffmpeg'):exe=Path(shutil.which('ffmpeg'))
def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def recipe(source,d):
    return source.parent/'补声方案'/(digest([d['spoken'],d['cast'],d['dry_bounds']])+'.json')
def tempo(x,text,rates):
    if not rates:return x
    rate=round(rates[0]*rates[1+bank.who(text)],5)
    if rate==1:return x
    p=sp.run([str(exe),'-v','error','-f','f32le','-ar','24000','-ac','1','-i','pipe:0','-af',f'atempo={rate}','-f','f32le','pipe:1'],input=np.asarray(x,'f').tobytes(),capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=60,check=True)
    y=np.frombuffer(p.stdout,'f').copy()
    if not len(y) or abs(len(y)-len(x)/rate)>2500:raise ValueError('变速输出长度异常')
    return y
def paced_voice(x,text,rates,seq):
    import line_pace
    pace=line_pace.factor(seq)
    if not rates or abs(rates[0]*rates[1+bank.who(text)]-1)<1e-6:
        return line_pace.adjust(x,seq)
    return tempo(x,text,(rates[0]*pace,*rates[1:]))
def enrich(source,d,policy,crowd,nsfw):
    import scene_sfx,breath_cache,foley_scene
    ids=breath_cache.named(d.get('names16') or ['']*16)
    ages=d.get('ages') or ['未定']*16
    plan=d['mix'];events=plan['events'];parts=d['parts']
    old_steps={};old_auto={(ix,e[1]):e for ix,e in d.get('foley_optional',[])}
    for ix,q in list(events.items()):
        for e in q[:]:
            b,k,f,o=e
            if b=='SFX' and (o.get('_f6') or o.get('_detail')=='life'):
                if k.startswith('赤足·'):old_steps[ix,k,o.get('锚')]=e
                else:old_auto[ix,k]=e
                q.remove(e)
            if b=='MIX' and o.pop('_f6pan',False):o.pop('声像',None)
            if b=='MIX' and o.pop('_f6dist',False):o.pop('距离',None)
    d['foley_optional']=[[ix,e] for (ix,k),e in old_auto.items() if e[-1].get('_detail')=='life']
    raw={i:[[b,k,o] for b,k,f,o in q] for i,q in events.items()}

    for (ix,k),e in old_auto.items():
        q=raw.setdefault(ix,[])
        if e[-1].get('_detail')=='life' and not any(b=='SFX' and n==k for b,n,o in q):q.append(['SFX',k,e[-1]])
    if policy[0] in (2,3) and d.get('foley_density',100)>=45:
        import borrow_foley
        layout5=d.get('layout')
        if not layout5 or 'borrow_requests' not in layout5:
            layout5=dict(events=raw,borrow_requests=[[i,k,a,'轻'] for i,k,a,c in borrow_foley.candidates(parts,d['spoken'])])
        borrow_foley.prepare(layout5,parts)
    result=cinema.score(raw,parts,d['spoken'],policy,crowd)
    layout=d.get('layout')
    starts=layout.get('starts') if layout and len(layout.get('starts',[]))==len(parts) else None
    result,d['foley_state']=foley_scene.arrange(result,parts,d['spoken'],d.get('names16'),policy,d.get('foley_density',100),d.get('foley_seed'),layout,starts,d.get('decisions') or ())
    for ix,seq in result.items():
        scene=next((o for b,k,o in seq if b=='MIX' and (o.get('现场') or o.get('焦点'))),None)
        if scene:
            original=next((e[-1] for e in events.get(ix,[]) if e[0]=='MIX'),None)
            if original is None:
                original={};events.setdefault(ix,[]).insert(0,['MIX','立体声','',original])

            for field in ('现场','节点','焦点','张力','_arc','听点','听锚','_listen_pos','走位','响应'):
                if field in scene:original.setdefault(field,scene[field])
    for ix,q in events.items():
        if any(b=='SFX' and k.startswith('赤足·') for b,k,o in result.get(ix,[])):
            q[:]=[e for e in q if not (e[0]=='SFX' and e[1] in foley_scene.STEP|{'奔跑'} and (e[-1].get('_model') or e[-1].get('_detail')) and not any(b=='SFX' and k==e[1] for b,k,o in result.get(ix,[])))]
    for ix,old in events.items():
        keep={(b,k):o for b,k,o in result.get(ix,[]) if b=='SFX' and not o.get('_f6')}
        for b,k,filename,o in old:
            if b=='SFX' and (o.get('_model') or o.get('_detail')) and (b,k) in keep:
                for field in ('听感','增益','_base_db','轨道','移动'):
                    if field in keep[b,k]:o[field]=keep[b,k][field]
        old[:]=[e for e in old if e[0]!='SFX' or not (e[-1].get('_model') or e[-1].get('_detail')) or (e[0],e[1]) in keep]
    cache=recipe(source,d);preset={};lib={}
    if cache.exists() and tuple(policy)==(2,):
        data=json.loads(cache.read_text('utf8'))
        preset=data['events'];lib=data['extras']
    additions={};chosen={};seen=set();last=-10;context=""
    for i,p in enumerate(parts):
        ix=str(i);old=events.get(ix,[])
        if nsfw and not bank.who(d['spoken'][i]):context=scene_sfx.scene_context(context,p)
        opts=next((o for b,k,f,o in old if b=='MIX'),{})
        if opts.get('动作')=='关闭' or opts.get('静默'):continue
        busy=any(b=='EXTRA' for j in range(i-1,i+2) for b,*_ in events.get(str(j),[])) or i-last<3
        used={k for b,k,f,o in old if b=='SFX'}|{o.get('交替') for b,k,f,o in old if b=='SFX'}
        hits=sum(o.get('连击',1) for b,k,f,o in old if b=='SFX')
        rows=result.get(ix,[])[:]
        if preset:rows=[[b,k,o] for b,k,f,o in preset.get(ix,[]) if not o.get('_f6') and o.get('_detail')!='life' and (b!='SFX' or not(o.get('_model') or o.get('_detail')) or any(e[1]==k for e in rows))]+[e for e in rows if e[0]!='EXTRA']
        for b,k,o in rows:
            if b=='MIX' and o.get('_f6pan'):
                mix=next((t[-1] for t in old if t[0]=='MIX'),None)
                if mix is None:events.setdefault(ix,[]).insert(0,['MIX','立体声','',o])
                else:mix.update(o)
        if not preset and crowd and opts.get('情势')!='警觉' and len(p)>=18 and bank.who(d['spoken'][i])==0 and not busy and not re.search('安静|冷清|寂|空荡|无人|离开|血|杀|战斗|回忆|深夜|仿佛|躲|潜|危险',p):
            for pattern,pair in [('酒馆|客栈大堂|酒楼|茶楼',('这桌还添茶吗？','再来一壶吧。')),('灶房|后厨|厨房',('这就出锅了。','我来端。')),('操练场|校场',('后排跟上！','来了！'))]:
                if re.search(pattern,p) and re.search('喧|热闹|忙|来往|众人|客人|人声|伙计|士兵|几人',p) and pattern not in seen and not any(b=='EXTRA' for b,*_ in rows):
                    seen.add(pattern)
                    for j,t in enumerate(pair):rows.append(['EXTRA',('70','66')[j],dict(台词=t,距离='远',声像=str(39+j*15),间隔=.2)])
                    break
        if nsfw and bank.who(d['spoken'][i])==0 and not any(cue.sensitive(e) for e in old):
            for phrase in re.findall(r'[\w\u3400-\u9fff]+',p):
                if re.search(scene_sfx.NEG,phrase):continue
                who=[n for n in ids if phrase.startswith(n) and len(ids[n])==1]
                slot=next(iter(ids[who[0]])) if len(who)==1 else 0
                if slot and ages[slot] in ('成年女','老年女','成年男','老年男'):
                    phrase=('她' if '女' in ages[slot] else '他')+phrase[len(who[0]):]
                hit=scene_sfx.special(phrase,context)
                if hit and p.count(hit[1][0])==1:
                    opt={'锚':hit[1][0],'增益':-9}
                    if slot and breath_cache.kind(hit[0]):opt['角色']=str(slot)
                    rows.append(['SFX',hit[0],opt])
        import foley_v2
        rows.sort(key=lambda e:foley_v2.rank(e[1],e[2]) if e[0]=='SFX' else -1)
        for b,k,o in rows:
            if b=='SFX' and k in foley_scene.STEP|{'奔跑'} and any(x[0]=='SFX' and x[1].startswith('赤足·') for x in rows) and not any(x[0]=='SFX' and x[1]==k for x in result.get(ix,[])):continue
            if b=='EXTRA':
                if not crowd or (any(e[0]=='EXTRA' for e in old) if preset else busy):continue
                last=i
            elif b=='SFX':
                if k.startswith('赤足·'):
                    if any(e[0]=='SFX' and e[1]==k and e[-1].get('锚')==o.get('锚') for e in old):continue
                    if hits+o.get('连击',1)>16:continue
                elif (k in used and o.get('_f6')!='材质拟音') or hits+o.get('连击',1)>16 or (hits>=6 and o.get('_tier',3)>1 and o.get('_f6')!='材质拟音') or (k=='震袖' and '[whisper]' in d['spoken'][i]):continue
                if o.get('锚') and p.count(o['锚'])!=1:continue
                used.add(k);hits+=o.get('连击',1)
            else:continue
            match=old_steps.get((ix,k,o.get('锚'))) if k.startswith('赤足·') else old_auto.get((ix,k))
            if match and match[2] and {key:val for key,val in match[-1].items() if key not in ('_steps','_puddle')}==o:
                events.setdefault(ix,[]).append(match);continue
            fixed=next((e for e in preset.get(ix,[]) if e[0]==b and e[1]==k and e[-1]==o),None)
            if fixed and (nsfw or not cue.sensitive(fixed)) and (b=='EXTRA' or any(f.name==fixed[2] for f in cue.files(b,k))):
                chosen.setdefault(ix,[]).append(fixed)
            else:additions.setdefault(ix,[]).append([b,k,o])
    more,missing=cue.resolve(additions,prefs=plan['config'],nsfw=nsfw)
    for i,q in more.get('events',{}).items():
        for e in q:
            if e[0]=='EXTRA' or e[0]=='SFX' and e[2]:chosen.setdefault(i,[]).append(e)
    counts={'SFX':0,'EXTRA':0}
    for i,q in chosen.items():
        for e in q:
            events.setdefault(i,[]).append(e);counts[e[0]]+=1
            if e[0]=='EXTRA':
                k=extras.key(e[1],e[-1])
                if k in lib:plan.setdefault('extras',{}).setdefault(k,lib[k])
    return counts,missing
def archive(source,d,dest,notify):
    import soundfile as sf
    root=source.parent/'补声对比'
    tmp=root/(dest.stem+'.partial');tmp.mkdir(parents=True)
    try:
        for file,name in [(source,'01-补声前'),(dest,'02-补声后')]:
            notify('保存对比 MP3 · '+name)
            path=tmp/(name+'.mp3')
            sp.run([str(exe),'-v','error','-f','f32le','-ar','24000','-ac','2','-i',str(file),'-c:a','libmp3lame','-b:a','160k','-reservoir','0','-write_xing','1',str(path)],capture_output=True,creationflags=sp.CREATE_NO_WINDOW,check=True)
            if sf.info(path).frames!=file.stat().st_size//8:raise IOError('对比音频长度校验失败')
        folder=root/(time.strftime('%Y%m%d-%H%M%S')+'-'+dest.stem[:6])
        tmp.rename(folder);return str(folder)
    except Exception:
        shutil.rmtree(tmp,ignore_errors=True);raise
def rebuild(source,d,dest,policy,crowd,nsfw,rates,model,pool,notify):
    plan=d['mix'];count=len(d['parts']);stats=dict(post=True,folder='',new=0)
    if len(d['times'])!=count or not plan.get('stereo') or source.stat().st_size!=8*d['bounds'][-1] or source.with_suffix('.dry').stat().st_size!=4*d['dry_bounds'][-1]:raise ValueError('请先完成全章立体声多角色朗读，原缓存保留。')
    if rates is None:
        notify('按当前沉浸规则检查全章动作和龙套…')
        def signature():return digest([d.get('foley_density',100),policy,crowd,nsfw,d['spoken'],plan['events'],plan.get('extras',{}),[Path(__file__).with_name(n+'.py').stat().st_mtime_ns for n in ('chapter_fill','grand_cast','music_guard','open_foley','borrow_foley','contact4','battle_arc','sound_mode','cinema','action_detail','scene_sfx','foley_scene','footstage','perspective','foley_v2','foley_contacts','film_direction','take_index','cine_plan','score_cache','immersive','stage_dsp')]])
        if d.get('chapter_filled')==signature():return d,dict(noop='全章已补声，无需重复混音。')
        import breath_cache
        before=digest(plan['events'])
        if not nsfw:plan['events']=cue.allowed(plan['events'],False)
        counts,missing=enrich(source,d,policy,crowd,nsfw)
        missing=list(missing)+breath_cache.refresh(d)
        rebound=digest(plan['events'])!=before
        obj=SimpleNamespace(events=plan['events'],extras=plan.setdefault('extras',{}))
        def render(n,t):
            notify('只合成缺失龙套 · 第 %d 句'%(stats['new']+1))
            if not stats['new']:pool.submit(model.prepare,tuple(d['cast']),d['style']).result()
            stats['new']+=1
            return pool.submit(model.batch,['<|speaker:0|>'+t],(n,)*16,d['style'],123).result()[0]
        for i in range(count):list(extras.prepare(obj,i,render))
        if not rebound and not any(counts.values()) and not stats['new']:return d,dict(noop='未发现可补充的音效或龙套。'+('缺素材 '+','.join(missing) if missing else ''))
        d['chapter_filled']=signature() if not missing else ''
        d.update(nsfw_on=nsfw)
        stats['title']='新增音效 %d 处 · 龙套 %d 句 · 新合成 %d 句'%(counts['SFX'],counts['EXTRA'],stats['new'])
        if plan.get('breath_hits'):stats['title']+=' · 角色气声 %d 处'%plan['breath_hits']
        if missing:stats['title']+=' · 缺素材 '+','.join(missing)
    else:
        if rates==plan.get('rates',[1.]*17):return d,dict(noop='语速没有变化。')
        plan['rates']=rates
        stats['title']='语速已应用 · 总语速 %.2f×'%rates[0]
    remix.build(source,d,{},dest,lambda i,n:notify(f'复用原人声混音 {i}/{n}'),retime=rates is not None,allow_tail=rates is None)
    if rates is None:stats['folder']=archive(source,d,dest,notify)
    d['id']=dest.stem
    return d,stats


def dialog(parent,d,apply,tape,change,identify):
    import tkinter as tk
    from tkinter import ttk
    top=tk.Toplevel(parent);top.title('实时语速 · '+d.get('book','默认'));top.transient(parent)
    body=ttk.Frame(top,padding=14);body.pack(fill='both')
    values=[tk.DoubleVar(top,value=v) for v in tape.rates]
    slots=sorted({bank.who(t) for t in d['spoken']})
    ttk.Label(body,text='实时分轨 · 仅人声变速，配乐和环境音保持原速，动作音效跟随对白' if tape.stems else '未启用分轨 · 实时调整当前段整体语速').pack(anchor='w')
    def scale(frame,n):
        return tk.Scale(frame,from_=.75,to=1.35,resolution=.05,orient='horizontal',length=165,variable=values[n],highlightthickness=0)
    line=ttk.Frame(body);line.pack(fill='x',pady=8)
    ttk.Label(line,text='总语速').pack(side='left')
    scale(line,0).pack(side='left',fill='x',expand=True,padx=8)
    grid=ttk.Frame(body);grid.pack(fill='x')
    import live_tempo,cast_memory
    from tkinter import simpledialog
    names=live_tempo.labels(d)
    labels={}
    def identify_slot(i,button):
        if tape.closed:return
        name=simpledialog.askstring('登记语速角色','输入角色名，可用 / 分隔别名。仅用于语速记忆，不改动音色。',parent=top)
        if not name or tape.closed:return
        name=name.strip()[:60]
        keys=set(cast_memory.keys(name))
        if not keys:msg.set('请填具体姓名或专属称呼。');return
        if any(keys.intersection(cast_memory.keys(other)) for j,other in enumerate(names) if i!=j):
            msg.set('本章已有这个角色名，请检查编号。');return
        try:
            rate=identify(i,name)
            if rate is None:return
            names[i]=name
            button.configure(text=f'{i} · {name[:7]}')
            values[i+1].set(rate)
        except Exception as exc:msg.set('登记失败 · '+str(exc)[:60])
    for j,i in enumerate(slots):
        frame=ttk.Frame(grid,padding=3)
        frame.grid(row=j%8,column=j//8,sticky='ew',padx=4)
        if i and not list(cast_memory.keys(d['names16'][i])) and not (d.get('selection') and list(cast_memory.keys(d['selection'][0][i]))):
            button=ttk.Button(frame,width=14,text=f'{i} · '+(names[i][:7] or '登记姓名'))
            button.configure(command=lambda j=i,b=button:identify_slot(j,b))
            button.pack(side='left')
        else:ttk.Label(frame,text=str(i)+' · '+bank.title(names,i),width=14,wraplength=105).pack(side='left')
        scale(frame,i+1).pack(side='left')
        labels[i]=ttk.Label(frame,width=7,foreground='#5942b0');labels[i].pack(side='left')
    def refresh(*_):
        for i,l in labels.items():l.configure(text=f'{values[0].get()*values[i+1].get():.2f}×')
    msg=tk.StringVar(value='按书名自动保存总语速、旁白和具名角色。未命名角色仅本章有效。')
    def move(idx):
        refresh()
        if tape.closed:top.destroy();return
        try:
            change(idx,[v.get() for v in values])
            msg.set('已保存 · '+('总语速' if not idx else bank.title(names,idx-1))+'  %.2f×'%values[idx].get())
        except Exception as exc:msg.set('保存失败 · '+str(exc)[:60])
    for i,v in enumerate(values):v.trace_add('write',lambda *a,j=i:move(j))
    def guard():
        if tape.closed:top.destroy();return
        top.after(150,guard)
    guard()
    refresh()
    ttk.Label(body,textvariable=msg).pack(anchor='w',pady=6)
    ttk.Label(body,text='右侧为基础倍率。实际语速 = 总语速 × 角色语速 × 本句倍率，导出 MP3 自动应用。').pack(anchor='w',pady=4)
    bar=ttk.Frame(body);bar.pack(fill='x')
    def commit():
        if tape.closed:top.destroy();return
        vals=[v.get() for v in values];top.destroy();apply(vals)
    ttk.Button(bar,text='全部恢复 1×',command=lambda:[values[j].set(1.) for j in [0]+[i+1 for i in slots] if values[j].get()!=1.]).pack(side='left')
    ttk.Button(bar,text='更新播放缓存',command=commit).pack(side='right')
    ttk.Button(bar,text='完成',command=top.destroy).pack(side='right',padx=6)
    return top


"""Incremental voice replacement. Only call the synthesizer for changed slots."""
import bisect,os,time
from contextlib import ExitStack
import numpy as np
from pathlib import Path
import cue_sheet as cue
import voice_bank as bank

def bound_roles(d):
    import breath_cache as bc
    return {int(o['角色']) for key,q in (d.get('mix') or {}).get('events',{}).items() if int(key)<len(d['times']) for b,k,f,o in q if b=='SFX' and bc.kind(k) and isinstance(o,dict) and str(o.get('角色','')).isdecimal() and 0<int(o['角色'])<=15}
def has_change(d,voices):
    return bool(affected(d,voices) or changed(d,voices)&bound_roles(d))
def changed(d,voices):
    return {i for i,(a,b) in enumerate(zip(d['cast'],voices)) if a!=b}

def affected(d,voices):
    slots=changed(d,voices)
    return [i for i,s in enumerate(d['spoken'][:len(d['times'])]) if bank.who(s) in slots]

def check(d,source):
    if not d or d.get('engine')!=5 or not d.get('spoken') or not d.get('cast') or not d.get('times'):
        return '请先合成多角色稿件。'
    if len(d['spoken'])!=len(d['parts']) or len(d['times'])+1!=len(d['bounds']):
        return '缓存段落不完整。'
    if d.get('mix'):
        if len(d.get('dry_bounds') or [])!=len(d['bounds']) or not source.with_suffix('.dry').is_file():
            return '旧混音缺少独立人声，无法局部换声。原音频仍可回听。'
    elif d.get('channels',1)!=1:return '无法直接使用多声道成品作为人声。'
    return ''

def relocate(pos,old,new):
    if pos>=old[-1]:return new[-1]
    i=max(0,bisect.bisect_right(old,pos)-1)
    return new[i]+min(new[i+1]-new[i]-1,round((pos-old[i])*(new[i+1]-new[i])/(old[i+1]-old[i])))

def rebuild(source,d,dest,voices,model,pool,notify):
    from studio_reader import smooth,END,re
    import studio_mix as sm
    from studio_audio import marks
    source=Path(source);dest=Path(dest)
    error=check(d,source)
    if error:raise ValueError(error)
    request=d.pop('_sentence',None);seed=123
    if request:
        import sentence_edit
        index,seed=sentence_edit.edit(d,source,request)
        ids=[index]
    else:ids=affected(d,voices)
    if not ids and not (changed(d,voices)&bound_roles(d)):raise ValueError('已缓存的段落中没有需要更换的角色。')
    selected=set(ids);count=len(d['times'])
    plan=d.get('mix') or {};stereo=plan.get('stereo',False)
    if stereo:
        import breath_cache
        warnings=breath_cache.refresh(d,voices)
        if warnings:notify('气声跳过 · '+'、'.join(warnings[:3]))
        from spatial import Director,speech
        mix=Director(plan)
    else:mix=sm.Mixer(plan) if plan else None
    cuts=d['dry_bounds'] if plan else d['bounds']
    source=source.with_suffix('.dry') if plan else source
    if cuts[0] or cuts[-1]*4>source.stat().st_size:raise IOError('人声文件不完整')
    parts=d['spoken'];ends=set(d['ends']);bounds=[0];dry=[0];times=[]
    voices=tuple(voices)
    now=time.perf_counter
    label='复用角色气声'
    if ids:
        notify('换声准备中 · 加载 Drama 3')
        label=pool.submit(model.prepare,voices,d['style']).result()
    inference=0.;rendered=[]
    with ExitStack() as stack:
        src=stack.enter_context(source.open('rb'))
        out=stack.enter_context(dest.open('xb'))
        stem=stack.enter_context(dest.with_suffix('.dry').open('xb')) if plan else None
        prev=0
        for i in range(count):
            last=i==len(parts)-1
            line,hit=cue.calm(parts[i],False)
            if i in selected:
                notify(f'重录 {len(rendered)+1}/{len(ids)} · 第 {i+1} 段')
                start=now()
                (x,sr),=pool.submit(model.batch,[line],voices,d['style'],seed).result()
                inference+=now()-start;rendered.append(i)
                if sr<=0 or len(x)<sr*.04 or not np.isfinite(x).all() or abs(x).max()<.0001:raise IOError('新对白无效')
                if sr!=24000:
                    from scipy.signal import resample_poly
                    x=resample_poly(x,24000,sr)
                gap=0 if last else (.19 if i in ends else (.065 if re.search(END+'$',line) else .012))
                raw=smooth(x,24000,gap).astype('f',copy=False)
                clean=speech(raw) if stereo and not hit else sm.voice(raw,hit,line.startswith('<|speaker:0|>'))
            else:
                n=cuts[i+1]-cuts[i]
                if n<=0:raise IOError('缓存时间轴无效')
                src.seek(cuts[i]*4)
                clean=np.fromfile(src,'f',count=n)
                if len(clean)!=n:raise IOError('无法读取人声')
            if stem:
                clean.tofile(stem);dry.append(dry[-1]+len(clean))
            if stereo and i in selected:
                import chorus
                chorus.prepare(mix,i,line,clean,model,pool,d['style'])
            y=mix.mix(i,clean,last,line) if stereo else mix.mix(i,clean,last) if mix else clean
            if mix:
                errors=[err for err in mix.log if err!='按字数估算落点']
                if errors:raise IOError(errors[0])
                if stereo:mix.report.clear()
            if not np.isfinite(y).all():raise IOError('混音数据无效')
            if i not in selected and not (last and plan.get('breath_hits')) and len(y)!=d['bounds'][i+1]-d['bounds'][i]:raise IOError('未换声片段长度异常')
            y.astype('f',copy=False).tofile(out)
            bounds.append(bounds[-1]+len(y))
            # Replay re-aligns just the new segments from these provisional marks.
            times.append(marks(None,d['parts'][i],y) if i in selected else d['times'][i])
            if now()-prev>.18 or i==count-1:
                notify(f'已重录 {len(rendered)}/{len(ids)} · 更新音轨 {i+1}/{count}');prev=now()
        for fp in (out,stem):
            if fp:fp.flush();os.fsync(fp.fileno())
    d.update(id=dest.stem,cast=list(voices),times=times,pos=relocate(d['pos'],d['bounds'],bounds),
             bounds=bounds,dry_bounds=dry if plan else None,mixstate=mix.snapshot() if mix else None)
    return d,dict(sentence=bool(request),rendered=rendered,reused=count-len(rendered),inference=inference,mix=mix.cost if mix else 0.,label=label)

def discard(dest):
    for p in (dest,dest.with_suffix('.dry')):
        try:p.unlink(missing_ok=True)
        except OSError:pass


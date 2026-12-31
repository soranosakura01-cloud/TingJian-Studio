"""Capture the current sliders and render only the completed prefix, without committing a new take."""
from pathlib import Path
import os,copy,subprocess as sp,tempfile
import numpy as np
import soundfile as sf

def capture(tape,d):
    count=len(tape.times)
    used=set(tape.speakers[:count])
    import mix_levels
    snapshot=dict(mix_levels.current(tape))
    buses=mix_levels.available(d.get('mix'),count) if d and tape.speakers and any(v!=1. for v in snapshot.values()) else set()
    change={k:g for k,g in snapshot.items() if g!=1. and k in buses}
    if not change and not any(tape.factors[i]!=1 for i in used):return None
    if not d or len(tape.speakers)<count:raise ValueError('角色记录不完整，未改动播放缓存。')
    bounds=tape.bounds[:count+1]
    plan=copy.deepcopy(d.get('mix') or {})
    rates=tuple(tape.rates)
    dry=None
    if plan:
        dry=Path(tape.file.name).with_suffix('.dry')
        bounds=(d.get('dry_bounds') or [])[:count+1]
        if len(bounds)!=count+1 or not dry.is_file() or dry.stat().st_size<bounds[-1]*4:
            raise IOError('缺少完整干声，无法按语速或分轨音量导出。播放缓存已保留。')
        plan['events']={i:q for i,q in plan.get('events',{}).items() if int(i)<count}
        plan['rates']=rates
        # Use the exact cached take, including the selected variation. Only role changes rebind.
        if change:plan['_export_levels']=change
    return dict(plan=plan,dry=dry,bounds=bounds,lines=d['spoken'][:count],rates=rates,
                slots=tape.speakers[:count],factors=tape.factors)

def blocks(tape,job):
    from chapter_fill import tempo
    from contextlib import nullcontext
    from spatial import Director
    from studio_mix import Mixer
    import cue_sheet as cue
    plan=job['plan'];rates=job['rates'];lines=job['lines']
    stereo=plan.get('stereo')
    mix=Director(plan) if stereo else Mixer(plan) if plan else None
    with (job['dry'].open('rb') if job['dry'] else nullcontext()) as reader:
        for i,(lo,hi) in enumerate(zip(job['bounds'],job['bounds'][1:])):
            raw=np.fromfile(reader,'f',hi-lo) if reader else tape.read(lo,hi-lo)
            if len(raw)!=hi-lo or not len(raw):raise IOError(f'第 {i+1} 段缓存不完整')
            line=cue.calm(lines[i],False)[0];last=i+1==len(lines)
            speed=round(rates[0]*rates[1+job['slots'][i]],5)
            if mix and not stereo:
                for event in mix.events.get(str(i),[]):
                    if event[0]!='SFX':continue
                    opt=event[-1]
                    if isinstance(opt,dict):
                        for key in ('偏移','间隔'):
                            if key in opt:opt[key]/=speed
                    elif opt:event[-1]=opt/speed
            if stereo:
                y=mix.mix(i,raw,last,line)
                mix.report.clear()
            elif mix:y=mix.mix(i,tempo(raw,line,rates),last)
            else:
                factor=job['factors'][job['slots'][i]]
                y=tempo(raw,line,(factor,)+(1.,)*16)
            if mix:
                errors=[e for e in mix.log if e!='按字数估算落点']
                if errors:raise IOError(f'第 {i+1} 段混音失败 · '+errors[0])
            yield y

def encode_adjusted(tape,job,rate,target,progress):
    from chapter_fill import exe
    path=Path(target)
    if path.suffix.lower()!='.mp3':raise ValueError('请选择 .mp3 文件名')
    fd,tmp=tempfile.mkstemp(prefix='.tingjian-',suffix='.mp3',dir=path.parent)
    os.close(fd)
    channels=tape.channels;total=0
    try:
        with tempfile.TemporaryFile() as log:
            cmd=[str(exe),'-y','-v','error','-f','f32le','-ar',str(rate),'-ac',str(channels),'-i','pipe:0',
                 '-c:a','libmp3lame','-b:a','160k','-reservoir','0','-write_xing','1',tmp]
            with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=log,creationflags=sp.CREATE_NO_WINDOW) as proc:
                try:
                    for i,x in enumerate(blocks(tape,job)):
                        if not len(x) or x.size!=len(x)*channels or not np.isfinite(x).all():
                            raise IOError(f'第 {i+1} 段混音无效')
                        proc.stdin.write(np.asarray(x,'<f').tobytes());total+=len(x)
                        progress((i+1)*98//len(job['lines']))
                    proc.stdin.close()
                    if proc.wait(timeout=90):
                        log.seek(0);raise IOError(log.read(400).decode('utf8','replace'))
                except BaseException:
                    if proc.poll() is None:proc.kill()
                    raise
        progress(99)
        with sf.SoundFile(tmp) as f:
            if f.format!='MP3' or f.frames!=total or f.samplerate!=rate or f.channels!=channels or not total:
                raise IOError('导出音频长度或格式校验失败')
        os.replace(tmp,path)
        return total
    finally:Path(tmp).unlink(missing_ok=True)


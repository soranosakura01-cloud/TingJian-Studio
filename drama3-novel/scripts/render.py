import sys,pathlib
sys.path.append(str(pathlib.Path(__file__).resolve().parents[2]/'Turbo-V3'))
"""Check a UTF-8 Drama 3 script. Optional Windows audio.cpp rendering."""
import cue_sheet as cue,os,new_voices
import argparse,json,re,sys,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def portable_refs(refs,folder):
 import shutil
 payload=[dict(x) for x in refs[:3]]
 for i,item in enumerate(payload):
    if not item['audio_path'].isascii():
        ref=folder/f'ref_{i}.wav'
        shutil.copyfile(item['audio_path'],ref)
        item['audio_path']=ref.as_posix()
 return payload
def main():
 p=argparse.ArgumentParser()
 p.add_argument('script',type=Path)
 p.add_argument('--refs',type=Path,default=None)
 p.add_argument('--out',type=Path)
 p.add_argument('--speed',type=float,default=1.10,help='总语速 0.75 至 1.35，默认 1.10')
 p.add_argument('--engine',type=Path,default=(Path(__file__).resolve().parents[2]/'FishDrama3'))
 p.add_argument('--book',default='',help='跨章角色主题所属书名')
 p.add_argument('--seed',type=int,default=123)
 p.add_argument('--library',type=Path,default=Path(__file__).resolve().parents[2]/'Turbo-V3/声音素材库')
 p.add_argument('--nsfw',action=argparse.BooleanOptionalAction,default=True,help='NSFW 音效默认开启，--no-nsfw 可临时关闭')
 p.add_argument('--confirm-roles',default='',help='用户逐项确认的例外编号，以英文逗号分隔')
 p.add_argument('--foley-density',type=int,default=None,help='拟音细节密度 0 至 100')
 p.add_argument('--mode',choices=['广播剧','影视沉浸','纯净阅读','自然沉浸'])
 a=p.parse_args()
 import sound_mode
 try:raw,policy,detail=sound_mode.unpack(a.script.read_text('utf-8-sig'))
 except ValueError as exc:p.error(str(exc))
 if a.mode:policy=(sound_mode.MODES.index(a.mode),)
 if a.foley_density is None:a.foley_density=detail
 print(sound_mode.header(policy,a.foley_density))
 if not 0<=a.foley_density<=100:p.error('拟音密度超出范围')
 data={}
 ns=['旁白']+['']*15
 if not .75<=a.speed<=1.35:p.error('总语速超出范围')
 vs=[]
 custom=a.refs is not None
 if not custom:a.refs=ROOT/'assets/refs.json'
 refs=json.loads(a.refs.read_text('utf-8-sig'))
 table=a.script.with_suffix('.cast.json')
 if not custom and table.is_file():
    data=json.loads(table.read_text('utf-8-sig'))
    ns=data['names'];vs=data.get('voices',[6,12,0,14,7,18,5,17,10,23,29,22,28,20,3,24])
    if not isinstance(ns,list) or len(ns)!=16 or not all(isinstance(n,str) and len(n)<=50 for n in ns):sys.exit('角色表 names 应为 16 个名字或空串')
    if not isinstance(vs,list) or len(vs)!=16 or not all(type(v)==int and 0<=v<102 for v in vs):sys.exit('检查角色表 voices')
    import age_cast
    vs=[age_cast.active_voice(n) for n in vs]
    for i,num in enumerate(vs):
        refs[i]['audio_path']=f'voices/{num}.wav'
        if num in new_voices.TEXT:refs[i]['text']=f'<|speaker:{i}|> '+new_voices.TEXT[num]
        if num in (38,39):refs[i]['text']=f'<|speaker:{i}|> 孩子啊，奶奶年纪大了，眼睛也花了。来，坐到奶奶身边。'
        if num in (36,37):refs[i]['text']=f'<|speaker:{i}|> 哎，孩子啊，爷爷年纪大了，眼睛也花了。你慢点儿，扶我一把。'
 if not isinstance(refs,list) or not 1<=len(refs)<=16:sys.exit('参考音频应为 1 至 16 项数组')
 for i,r in enumerate(refs):
    path=(a.refs.parent/r['audio_path']).resolve()
    if (a.out and not path.is_file()) or not re.fullmatch(fr'<\|speaker:{i}\|>\s*\S.+',r['text']):sys.exit(f'检查参考音频或转写 {i}')
    r['audio_path']=path.as_posix()
 try:cue.parse(raw)
 except ValueError as exc:sys.exit(str(exc))
 lines=[]
 for n,t in enumerate(cue.mask(raw).splitlines(),1):
    if not t.strip():continue
    m=re.fullmatch(r'<\|speaker:([0-9]|1[0-5])\|>\s*(.+)',t.strip())
    if not m or int(m[1])>=len(refs):sys.exit(f'第 {n} 行编号或声音映射错误')
    body=re.sub(r'\[(?:whisper|angry|laughing|sighs|laughs)\]','',m[2])
    if re.search(r'<\||\|>|\[|\]|【|】',body) or not re.search(r'\w',body):sys.exit(f'第 {n} 行含未知标签、多个说话人或缺少正文')

    lines.append(t.strip())
 if not lines:sys.exit('空稿')
 try:
    import cast_plan,cinema
    parts,_,_,lines,_=cast_plan.plan(cue.mask(raw),0)
    marks=cinema.score(cue.schedule(raw,parts),parts,lines,policy)
    if not a.nsfw and cue.has_private({'events':marks}):print('NSFW 已关闭，已跳过该分类标签')
    import foley_scene
    marks,_=foley_scene.arrange(marks,parts,lines,ns,policy=policy,amount=a.foley_density,library=a.library)
    title=re.search('《([^》\\n]{1,60})》',raw)
    for q in marks.values():
        for b,k,o in q:
            if b=='BGM' and isinstance(o,dict) and o.get('主题'):o['_book']=a.book or data.get('book') or (title[1] if title else '默认')
    plan,missing=cue.resolve(marks,a.library,nsfw=a.nsfw,preview=not a.out)
    import music_guard
    print(music_guard.preview(plan))
 except ValueError as exc:sys.exit(str(exc))
 import cast_audit
 ages=data.get('ages',['未定']*16)
 locks=data.get('locks',[False]*16)
 if not isinstance(ages,list) or len(ages)!=16 or any(not isinstance(t,str) or t not in ['未定',*cast_audit.POOLS] for t in ages):sys.exit('检查角色表 ages')
 if not isinstance(locks,list) or len(locks)!=16 or any(type(t)!=bool for t in locks):sys.exit('检查角色表 locks')
 vs=vs or [6,12,0,14,7,18,5,17,10,23,29,22,28,20,3,24]
 pending=[]
 approved=set(a.confirm_roles.split(','))
 for item in cast_audit.inspect(lines,ns,vs,ages,locks):
    i=item['i']
    if not item['why']:ages[i]=item['kind']
    why='外部参考音需检查性别与声龄' if custom else item['why']
    if why:
        print('请确认',i,item['label'],why,item['example'])
        if str(i) not in approved:pending.append(i)
    elif item['changed']:
        num=item['voice']
        print('自动修正',i,item['kind'],vs[i],'→',num)
        vs[i]=num
        path=ROOT/'assets'/'voices'/f'{num}.wav'
        if a.out and not path.is_file():sys.exit('缺少校正后的音色 '+str(num))
        refs[i]['audio_path']=path.resolve().as_posix()
        text=json.loads(a.refs.read_text('utf-8-sig'))[i]['text']
        if num in (38,39):text=f'<|speaker:{i}|> 孩子啊，奶奶年纪大了，眼睛也花了。来，坐到奶奶身边。'
        if num in (36,37):text=f'<|speaker:{i}|> 哎，孩子啊，爷爷年纪大了，眼睛也花了。你慢点儿，扶我一把。'
        refs[i]['text']=f'<|speaker:{i}|> '+new_voices.TEXT[num] if num in new_voices.TEXT else text
 if custom:vs=[]
 if pending and a.out:sys.exit('渲染已暂停，先修正角色表或逐项确认 '+str(pending))
 import breath_cache
 missing.extend(breath_cache.bind(plan,lines,ns,vs,ages,a.library,custom))
 if plan.get('breath_hits'):print('复用角色气声',plan['breath_hits'])
 if missing:print('未匹配声音，跳过',missing)
 flags=[cue.calm(t) for t in lines]
 lines=[t for t,_ in flags]
 print('已校验',len(lines),'行',flush=True)
 if not a.out:return
 if plan:plan['base_speed']=a.speed
 import soundfile as sf,numpy as np,studio_mix as sm
 stereo=plan.get('stereo',False)
 if stereo:from spatial import Director,speech
 mix=Director(plan,root=a.library) if stereo else sm.Mixer(plan,root=a.library) if plan else None
 sys.path.insert(0,str(a.engine.resolve()))
 import engine as e
 layers=e.placement(e.free())
 key='gpu' if not layers else 'cpu' if layers<0 else 'mixed'
 profile,threads=json.loads((e.ROOT/'settings.json').read_text('utf-8-sig'))[key]
 cmd=e.build(profile,layers,threads,seed=a.seed,reference=False,limit=1200)
 if a.out.exists():sys.exit('输出已存在，请另取文件名')
 tmpbase=e.ROOT if str(e.ROOT).isascii() else Path(tempfile.gettempdir())
 if not str(tmpbase).isascii():
    tmpbase=Path(os.environ.get('SystemRoot','C:/Windows'))/'Temp'
 with tempfile.TemporaryDirectory(dir=tmpbase) as d:
    folder=Path(d)
    txt=folder/'lines.txt'
    txt.write_text('\n'.join(lines),encoding='utf8')
    used=max(int(t.split('|>')[0].split(':')[1]) for t in lines)+1
    if stereo:import chorus
    ensemble=stereo and any(chorus.active(q) for q in mix.events.values())
    if used>3 or ensemble or (stereo and any(e[0]=="EXTRA" for seq in mix.events.values() for e in seq)) or any(n in new_voices.TEXT or n in (36,37,38,39,76,77,78,79) for n in vs[:used]):
        import elder_voice
        from native_cast import Drama
        model=Drama(profile,layers,threads,False)
        for i,t in enumerate(lines):
            head,body=t.split('|>',1)
            model.ref=refs[int(head.split(':')[1])]
            x,sr=model.say(body.strip(),a.seed)
            if vs:x,sr=elder_voice.finish(vs[int(head.split(':')[1])],x,sr)
            sf.write(folder/f'line_{i+1}.wav',x,sr,subtype='FLOAT')
    else:
        cmd+=['--request-option','multi_reference_cond='+json.dumps(portable_refs(refs,folder),ensure_ascii=False),'--batch-text-file',str(txt),'--out-dir',d]
        subprocess.run(cmd,check=True,cwd=e.ROOT,creationflags=e.FLAGS)
    with sf.SoundFile(folder/'mix.wav','w',24000 if mix else 44100,2 if stereo else 1,subtype='PCM_24') as dest:
        for i in range(len(lines)):
            x,sr=sf.read(folder/f'line_{i+1}.wav',dtype='float32')
            if sr!=44100 or x.ndim!=1 or not np.isfinite(x).all() or abs(x).max()<.001:sys.exit(f'音频异常 {i+1}')
            print(i+1,round(len(x)/sr,2))
            if mix:x=sm.resample_poly(x,80,147).astype('f');sr=24000
            x=speech(x) if stereo and not flags[i][1] else sm.voice(x,flags[i][1],lines[i].startswith('<|speaker:0|>'))
            if not stereo and a.speed!=1:
                from voice_fx import fit
                x=fit(x,round(len(x)/a.speed))
            if i+1<len(lines):x=np.pad(x,(0,int(sr*.18)))
            if stereo and chorus.active(mix.events.get(str(i),[])):
                def render(num):
                    model.ref=dict(text='<|speaker:0|> '+new_voices.TEXT.get(num,'晚风轻轻吹过窗边，街角的咖啡店亮起了灯。'),audio_path=str(ROOT/'assets'/'voices'/f'{num}.wav'))
                    return model.say(re.sub(r'^\s*(?:\[[a-z]+\]\s*)*','',lines[i].split('|>',1)[1]),a.seed)
                mix.choir[chorus.key(lines[i])]=chorus.build(x,render)
            if stereo:
                import extras
                def extra_render(num,body):
                    ref=elder_voice.TEXT if num in (36,37) else elder_voice.GRANDMA if num in (38,39) else '晚风轻轻吹过窗边，街角的咖啡店亮起了灯。'
                    model.ref=dict(text='<|speaker:0|> '+new_voices.TEXT.get(num,ref),audio_path=str(ROOT/'assets'/'voices'/f'{num}.wav'))
                    return elder_voice.finish(num,*model.say(body,a.seed))
                list(extras.prepare(mix,i,extra_render))
            if stereo:x=mix.mix(i,x,i+1==len(lines),lines[i])
            elif mix:x=mix.mix(i,x,i+1==len(lines))
            dest.write(x)
    if mix and mix.log:print('素材异常',mix.log)
    import shutil
    with a.out.open('xb') as dst,(folder/'mix.wav').open('rb') as src:shutil.copyfileobj(src,dst)
if __name__=='__main__':main()

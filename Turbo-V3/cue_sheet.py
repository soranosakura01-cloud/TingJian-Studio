"""TingJian audio cue vocabulary. The tag is a library key, never a path."""
import re,json,os,random
from spaces import ROOMS,ALIASES,AMBIENCE,DISTANCES
from pathlib import Path
HERE=Path(__file__).resolve().parent
LIB=HERE/'声音素材库'
SETTINGS=HERE/'mix_settings.json'
SLOTS={}
for row in (HERE/'slots.txt').read_text('utf-8-sig').splitlines():
    if not row.strip():continue
    bus,group,keys=row.split('|')
    for name in keys.split():SLOTS[bus,name]=group
EXT={'.mp3','.wav','.ogg','.flac'}
DEFAULT=dict(enabled=True,BGM=-19,AMB=-18,SFX=-13,fade=2.5,duck=8,scene_lead=1.5)
def settings():
    try:r=json.loads(SETTINGS.read_text('utf8'))
    except Exception:r={}
    return {k:r.get(k,v) for k,v in DEFAULT.items()}
def folder(bus,name,root=LIB):return root/bus/SLOTS[bus,name]/name.split("/")[-1]
def init(root=LIB):
    for bus,name in SLOTS:folder(bus,name,root).mkdir(exist_ok=True,parents=True)
def files(bus,name,root=LIB):
    try:return sorted(x for x in folder(bus,name,root).iterdir() if x.suffix.lower() in EXT and x.is_file() and not x.is_symlink())
    except OSError:return []
CUE=re.compile(r'\[(BGM|AMB|SFX|MIX|VOICE|EXTRA)[:：]([^]\n]+)\]',re.I)
RESERVED=re.compile(r'\[(?:BGM|AMB|SFX|MIX|VOICE|EXTRA)\b',re.I)
def mask(text):
    return CUE.sub(lambda m:' '*len(m[0]),text)
def params(bus,name,values):
    if bus=='VOICE':
        if not values:return {'强度':65}
        if len(values)!=1 or not re.fullmatch('强度=(?:[0-9]{1,2}|100)',values[0]):raise ValueError('人声强度请用 0 至 100 的整数')
        return {'强度':int(values[0].split('=')[1])}
    valid={'EXTRA':'台词 距离 偏移 声像 增益 间隔 轨迹','MIX':'听点 听锚 走位 响应 焦点 张力 现场 节点 语速 动作 情势 转场 布景 留白 静默 声像 尾音 空间 距离 混响','SFX':'质感 景别 轨道 移动 湿度 听感 遮挡 印记 落点 切片 锚 偏移 声像 连击 间隔 交替 增益 时长 取样 规模','AMB':'增益 淡化 起点','BGM':'空拍 主题 选段 增益 淡化 起点 终点 段'}[bus].split()
    if bus=='SFX':
        import breath_cache
        if breath_cache.kind(name):valid.append('角色')
        if name=='智能拟音':valid.extend(['配方','音型'])
    if name=='停':valid=['淡化','强制'] if bus=='BGM' else ['淡化']
    limits={'空拍':(2.5,8),'湿度':(0,100),'语速':(.85,1.16),'混响':(0,150),'留白':(0,5),'静默':(0,2),'尾音':(0,5),'偏移':(-5,30),'间隔':(.12,3),'增益':(-24,8),'时长':(.08,12),'起点':(0,7200),'终点':(.5,7200),'淡化':(.1,10),'连击':(1,10),'取样':(1,99)}
    out={}
    for token in values:
        k,eq,v=token.partition('=')
        err='混音参数无效：'+token
        if k not in valid or not eq or k in out:raise ValueError(err)
        if k in limits:
            if not re.fullmatch(r'-?\d{1,4}(?:\.\d{1,3})?',v):raise ValueError(err)
            lo,hi=limits[k];v=float(v)
            if not lo<=v<=hi:raise ValueError(err)
            if k in ('连击','取样'):
                if not v.is_integer():raise ValueError(err)
                v=int(v)
        elif k in ('配方','音型'):
            import open_foley as of
            if not re.fullmatch(of.SPEC if k=='配方' else of.KEY,v):raise ValueError(err)
        elif k=='质感':
            if v not in ('清脆','沉重','短促','轻柔','绵长','掠过'):raise ValueError(err)
        elif k=='强制' and v!='是':raise ValueError(err)
        elif k=='景别' and v not in ('前景','中景','后景'):raise ValueError(err)
        elif k=='现场':
            if v not in ('静场','余静','回暖','交谈','私语','揭晓'):raise ValueError(err)
        elif k=='焦点':
            if v not in ('对白','旁白','动作','环境','音乐'):raise ValueError(err)
        elif k=='张力':
            if not re.fullmatch('[0-9]{1,3}',v) or int(v)>100:raise ValueError(err)
            v=int(v)
        elif k=='节点':
            if not re.fullmatch(r'\w{1,24}',v):raise ValueError(err)
        elif k=='角色':
            if not (re.fullmatch(r'(?:[1-9]|1[0-5])',v) or re.fullmatch(r'[一-龥A-Za-z][一-龥A-Za-z0-9·_-]{0,29}',v)):raise ValueError('气声角色请填 1 至 15 的编号或角色名')
        elif k=='规模':
            if v not in ('大','小','原样'):raise ValueError(err)
        elif k=='空间':
            v=ALIASES.get(v,v)
            if v not in ROOMS and v!='自动':raise ValueError(err)
        elif k in ('转场','情势','布景'):
            if v not in {'转场':('进门','出门','隔门'),'情势':('警觉','舒缓','温情'),'布景':('完成',)}[k]:raise ValueError(err)
        elif k=='动作':
            if v not in ('自动','关闭'):raise ValueError(err)
        elif k in ('走位','轨道'):
            from immersive import MOVES
            if v not in MOVES:raise ValueError(err)
        elif k=='听点':
            from immersive import PERSPECTIVES
            if v not in PERSPECTIVES:raise ValueError(err)
        elif k=='响应':
            if v not in ('实测','模拟'):raise ValueError(err)
        elif k in ('主题','听锚'):
            if not re.fullmatch(r'[\w·]{1,24}',v):raise ValueError(err)
        elif k=='移动':
            if v not in ('走近','远离','经过'):raise ValueError(err)
        elif k=='选段':
            if v not in ('叙事','铺垫','推进','高潮'):raise ValueError(err)
        elif k=='听感':
            if v not in ('自然','聚焦','内听','抽离','水下','震后','失焦','肃静'):raise ValueError(err)
        elif k=='遮挡':
            if v not in ('隔墙','楼上','远景'):raise ValueError(err)
        elif k=='印记':
            if not re.fullmatch(r'[\w·-]{1,30}',v):raise ValueError(err)
        elif k=='落点':
            if v not in ('词首','词尾'):raise ValueError(err)
        elif k=='切片':
            if v not in ('单次','原样'):raise ValueError(err)
        elif k=='轨迹':
            if v not in ('经过','停留','走近','远离'):raise ValueError(err)
        elif k=='距离':
            if v not in (('近','中','远') if bus=='EXTRA' else DISTANCES):raise ValueError(err)
        elif k=='声像':
            if not re.fullmatch(r'-?\d{1,3}(?:>-?\d{1,3})?',v) or any(abs(int(x))>100 for x in v.split('>')):raise ValueError(err)
        elif k=='段' and v not in ('开头','铺垫','高潮','中段','尾段'):raise ValueError(err)
        elif k=='锚' and not re.fullmatch(r'[\w\u3400-\u9fff]{1,24}',v):raise ValueError(err)
        elif k=='交替' and ('SFX',v) not in SLOTS:raise ValueError(err)
        out[k]=v
    if '听锚' in out and '听点' not in out:raise ValueError('听锚需要指定听点')
    if '节点' in out and not out.get('现场') and out.get('焦点') not in ('动作','音乐'):raise ValueError('节点需要现场类型或动作、音乐焦点')
    if '湿度' in out and not name.startswith('赤足·'):raise ValueError('湿度仅用于赤足脚步')
    if '落点' in out and not out.get('锚'):raise ValueError('落点需要锚')
    if bus=='SFX' and '交替' in out and (breath_cache.kind(name) or breath_cache.kind(out['交替'])):raise ValueError('角色气声请单独打标，不可用交替')
    if bus=='EXTRA' and (not re.fullmatch('[一-龥，。？！、…]{2,18}',out.get('台词','')) or not re.search('[一-龥]',out['台词']) or out.get('偏移',0)<0 or out.get('增益',0)>0):raise ValueError('龙套台词限2到18字中文，偏移非负，增益不超过0')
    if '选段' in out and any(k in out for k in ('起点','终点','段')):raise ValueError('智能选段与手动段落不可同时设置')
    if '终点' in out and out['终点']-out.get('起点',0)<.5 or '段' in out and ('起点' in out or '终点' in out):raise ValueError('配乐请指定段落或至少半秒的起止范围')
    if '静默' in out and out['静默']>0 and out.get('留白',0)<out['静默']+.09:raise ValueError('留白须比静默至少多 0.1 秒')
    if name=='智能拟音' and (len({'配方','音型'} & out.keys())!=1 or {'取样','交替','印记'} & out.keys()):raise ValueError('智能拟音须指定唯一配方或音型，不可随机取样')
    return out
def _one(text,m):
    cues=[]
    if m:
        bus=m[1].upper();raw,*options=m[2].strip().split('|');name,sep,offset=raw.partition('@')
        if name in ('停止','off','OFF'):name='停'
        if bus=='EXTRA':
            if not re.fullmatch('[0-9]|[1-9][0-9]|10[01]',name):raise ValueError('龙套音色编号为0到101')
        elif bus=='VOICE':
            from voice_fx import NAMES
            if name not in NAMES:raise ValueError('未知人声特效 '+name)
        elif (bus,name) not in SLOTS and not (bus in ('BGM','AMB') and name=='停') and (bus,name)!=('MIX','立体声'):
            raise ValueError(f'找不到声音槽 {m[0]}，请从声音库复制标签')
        if sep and (bus!='SFX' or not re.fullmatch(r'\d{1,2}(?:\.\d{1,3})?',offset) or float(offset)>30 or options):raise ValueError('短音效可用 @秒，组合参数请用偏移')
        if mask(text[text.rfind('\n',0,m.start())+1:m.start()]).strip():raise ValueError('声音标签请单独放在朗读行之前：'+m[0])
        value=params(bus,name,options) if options or name=='智能拟音' or bus in ('MIX','VOICE','EXTRA') else float(offset or 0)
        cues.append((m.start(),bus,name,value))

    return cues

def parse(text,issues=None):
    errors=[] if issues is None else issues
    cues=[]
    for m in CUE.finditer(text):
        try:cues.extend(_one(text,m))
        except ValueError as ex:errors.append('第%d行 %s %s'%(text.count(chr(10),0,m.start())+1,m[0],ex))
    for m in RESERVED.finditer(mask(text)):
        errors.append('第%d行 声音标签格式错误，请检查方括号和冒号'%(text.count(chr(10),0,m.start())+1))
    if errors and issues is None:raise ValueError(chr(10).join(errors))
    return cues

def schedule(text,parts,prior=''):
    errors=[];cues=parse(text,errors)
    inherited={}
    if prior:
        for _,bus,name,val in parse(prior):
            if bus in ('AMB','BGM'):inherited[bus]=(name,val)
            elif bus=='MIX':
                if bus not in inherited or '空间' in val:inherited[bus]=('立体声',{'空间':val['空间']} if '空间' in val else {})
    cues=[(-1,k,*v) for k,v in inherited.items() if k!='MIX']+cues
    if 'MIX' in inherited and parts:
        initial=next((q[3] for q in cues if q[1]=='MIX' and not re.search(r'\w',re.sub(r'<\|speaker:\d+\|>','',mask(text[:q[0]])))),None)
        if initial is None:cues.insert(0,(-1,'MIX',*inherited['MIX']))
        elif '空间' in inherited['MIX'][1]:initial.setdefault('空间',inherited['MIX'][1]['空间'])
    if not cues and not errors:return {}
    clean=mask(text)
    clean=re.sub(r'<\|speaker:\d+\|>|\[(?:whisper|laughing|angry|laughs|sighs)\]',lambda m:' '*len(m[0]),clean)
    import bisect
    starts=[];pos=0;events={}
    for part in parts:
        at=clean.find(part,pos)
        if at<0:raise ValueError('声音标记无法对应正文，请检查角色标签和分段')
        starts.append(at);pos=at+len(part)
    for at,bus,name,value in cues:
        i=bisect.bisect_left(starts,at)
        line=prior.count('\n')+text.count('\n',0,max(0,at))+1
        label=f'第{line}行 {bus}:{name}'
        if i==len(parts):
            if name!='停':errors.append(label+' 后没有朗读段，匹配 0 次')
            continue
        anchor=value.get('锚',value.get('节点')) if isinstance(value,dict) else None
        if anchor:
            start=starts[i];end=start+len(parts[i]);stop=i+1
            while stop<len(parts) and not text[end:starts[stop]].strip() and '\n' not in text[end:starts[stop]]:
                end=starts[stop]+len(parts[stop]);stop+=1
            offsets=[m.start()+start for m in re.finditer('(?='+re.escape(anchor)+')',clean[start:end])]
            j=bisect.bisect_right(starts,offsets[0])-1 if offsets else i
            cross=len(offsets)==1 and offsets[0]+len(anchor)>starts[j]+len(parts[j])
            if len(offsets)!=1 or cross:
                errors.append(f'{label} 锚「{anchor}」同一台词匹配 {len(offsets)} 次'+('，跨越切分点，请缩短锚点' if cross else '，请改用唯一连续原文')+f'\n下一实际段 {i+1}（{parts[i].count(anchor)} 次） {parts[i]}')
                continue
            i=j
        if bus=='MIX' and value.get('听锚'):
            import immersive
            immersive.listen(value,parts[i])
        if bus=='SFX':
            import fracture_rules as fr
            opts=value if isinstance(value,dict) else {}
            target=fr.route(name,parts[i],opts)
            if target!=name and files(bus,target):name=target
        events.setdefault(str(i),[]).append((bus,name,value))
        if bus=='MIX' and '语速' in value:
            j=i+1
            while j<len(starts) and not text[starts[j-1]+len(parts[j-1]):starts[j]].strip() and '\n' not in text[starts[j-1]+len(parts[j-1]):starts[j]]:
                events.setdefault(str(j),[]).append(('MIX',name,{'语速':value['语速']}))
                j+=1
    for key,seq in events.items():
        for b,limit in [('MIX',1),('VOICE',1),('EXTRA',4)]:
            if sum(e[0]==b for e in seq)>limit:errors.append(f'第{int(key)+1}段 {b} 超出{limit}条')
    if errors:raise ValueError(f'发现 {len(errors)} 个问题，尚未启动合成。\n\n'+'\n\n'.join(errors))
    if any(e[0]=='MIX' and '焦点' in e[2] for q in events.values() for e in q):
        import cine_plan
        cine_plan.prepare(events,parts)
    from score_continuity import protect
    return protect(dict(sorted(events.items(),key=lambda item:int(item[0]))),parts)

def sensitive(event):
    return event[0]=='SFX' and (SLOTS.get(('SFX',event[1]))=='NSFW' or
        isinstance(event[-1],dict) and SLOTS.get(('SFX',event[-1].get('交替')))=='NSFW')
# Keep the original slots and takes for old projects. Only suppress the added SFX.
MODEL_ONLY_BREATH = True
def muted_breath(name):
    return MODEL_ONLY_BREATH and name.startswith('NSFW/') and name[5:].split('·')[-1] in ('轻喘','急喘','极速短喘','短促气声','低吟','娇喘')
def without_overdub(events):
    if not MODEL_ONLY_BREATH:return events
    return {i:rows for i,seq in events.items() if (rows:=[e for e in seq if e[0]!='SFX' or not muted_breath(e[1])])}
def allowed(events,nsfw=False):
    events=without_overdub(events)
    if nsfw:return events
    return {i:rows for i,seq in events.items() if (rows:=[e for e in seq if not sensitive(e)])}
def has_private(plan):
    return any(sensitive(e) for seq in (plan or {}).get('events',{}).values() for e in seq)
def scene_leads(plan,cfg):
    """Freeze new lead times into resolved events, never stretch an existing cache."""
    seconds=max(0.,min(3.,float(cfg.get('scene_lead',1.5))))
    if not seconds:return
    current={};space=None
    for key,seq in sorted(plan.items(),key=lambda item:int(item[0])):
        opt=next((o for b,k,f,o in seq if b=='MIX'),None)
        room=(opt or {}).get('空间',space)
        moved=room is not None and room!=space
        space=room
        changed=set()
        for bus,name,file,params in seq:
            if bus not in ('BGM','AMB'):continue
            if name=='停' or not file or cfg[bus]<=-60:
                current.pop(bus,None);continue
            if current.get(bus)!=name:changed.add(bus)
            current[bus]=name
        if not current or not (moved or 'AMB' in changed or (str(key)=='0' and changed)):continue
        if opt is not None and ('留白' in opt or opt.get('静默')):continue
        if opt is None:
            opt={};seq.insert(0,['MIX','立体声','',opt])
        opt['留白']=seconds

def resolve(events,root=LIB,prefs=None,*,nsfw=False,preview=False):
    events=allowed(events,nsfw)
    cfg=prefs or settings()
    if not cfg['enabled']:
        events={i:[['MIX','立体声',{'语速':o['语速']}]] for i,q in events.items() for b,k,o in q if b=='MIX' and '语速' in o}
    if not events:return {},[]
    import borrow_foley
    events=borrow_foley.resolve_missing({i:list(seq) for i,seq in events.items()},root)
    advanced=any(isinstance(x[2],dict) for seq in events.values() for x in seq)
    stereo=advanced or any(b=="SFX" for q in events.values() for b,k,o in q) or any(b=='AMB' for seq in events.values() for b,_,_ in seq) or any(b=="SFX" and name in ("结界破碎","建筑坍塌","玻璃破碎","岩石崩裂","冰裂","金属断裂","木头断裂") for seq in events.values() for b,name,_ in seq) or any(b=='BGM' or b=='AMB' and name in AMBIENCE for seq in events.values() for b,name,_ in seq)
    rand=random.SystemRandom();choices={};prior={};theme_memory={};active={};missing=set();plan={}
    try:profiles=json.loads((HERE/'sound_profiles.json').read_text('utf8'))
    except Exception:profiles={}
    from take_index import Selection
    selector=Selection(root)
    signatures={};history={}
    def choose(bus,name,opt):
        if bus=='SFX' and name=='智能拟音':
            import open_foley as of
            key=opt.get('音型') or of.ensure(root,opt.get('配方',''))
            p=of.lookup(root,key)
            if p and selector.allowed(p):return p.name
            missing.add('SFX:智能拟音 '+str(key or opt.get('配方','')))
            return ''
        slot=(bus,name)
        if slot not in choices:choices[slot]=files(bus,name,root)
        pool=choices[slot]
        if bus=='BGM':
            import music_guard
            valid=[p for p in pool if not music_guard.reason(name,p.name)]
            if len(valid)<len(pool):opt['_blocked']=len(pool)-len(valid)
            pool=valid
            if not pool:missing.add(bus+':'+name+'（无合适曲目）');return ''
            ok=[p for p in pool if selector.allowed(p)]
            if not ok:missing.add(bus+':'+name+'（全部禁用或无效）');return ''
            # A preference is a bonus. A saved motif can recover any still-valid take in this slot.
            pref=profiles.get('BGM:'+name,[])
            ranked=music_guard.ranked(ok,root,name,opt,pref,prior.get(slot))
            quality=set(selector.rank(ok))
            ranked.sort(key=lambda p:p not in quality)
            if opt.get('主题'):
                import immersive
                opt['_theme_slot']=name
                if preview:opt['_preview']=True
                mid=(opt.get('_book','默认'),opt['主题'],name)
                if mid in theme_memory:
                    opt['_motif']=True
                    return theme_memory[mid]
                theme_memory[mid]=immersive.motif(ranked,root,opt)
                return theme_memory[mid]
            prior[slot]=ranked[0]
            return ranked[0].name
        if not pool:missing.add(bus+':'+name);return ''
        if '取样' in opt:
            exact=pool[(opt['取样']-1)%len(pool)]
            if selector.allowed(exact):return exact.name
            opt.pop('取样',None)
        pool=selector.rank(pool)
        if not pool:missing.add(bus+':'+name+'（无可用素材）');return ''
        if slot==('SFX','铃铛') and '取样' not in opt:
            pool=[p for p in pool if not re.search('宝物|粒子|鼓|节奏|敲一铃铛|弹跳',p.name)] or pool
        if slot==('AMB','人群') and '取样' not in opt:
            pool=[p for p in pool if not re.search('篮球|欢呼|体育|焰火|烟花|爆炸',p.name)] or pool
        if advanced:
            if '取样' in opt:return pool[(opt['取样']-1)%len(pool)].name
            ranks=profiles.get(bus+':'+name,[])
            match=[p for key in ranks for p in pool if p.name.endswith(key)]
            if match:pool=match
        if bus=='SFX':
            import timbre
            pool=timbre.rank(pool,root,opt)
        if bus=='SFX' and opt.get('印记'):
            import hashlib
            mark=hashlib.blake2s((name+str(opt['印记'])).encode(),digest_size=4).digest()
            return pool[int.from_bytes(mark,'little')%len(pool)].name
        if bus=='SFX' and len(pool)>1:
            recent=history.setdefault(slot,[])
            pick=rand.choice([x for x in pool if x not in recent] or pool)
            recent.append(pick);del recent[:-min(len(pool)-1,3)]
            return pick.name
        p=rand.choice([p for p in pool if p!=prior.get(slot)] or pool)
        prior[slot]=p;return p.name
    for key,seq in events.items():
        if sum(t[0]=='EXTRA' for t in seq)>4:raise ValueError('每段最多四句龙套')
        hits=0;controls=0
        for bus,name,offset in seq:
            opt=dict(offset) if isinstance(offset,dict) else dict(偏移=offset) if offset else {}
            file=''
            if bus in ('VOICE','EXTRA'):pass
            elif bus=='MIX':
                controls+=1
                if controls>1:raise ValueError('每句只放一条 MIX')
            elif bus in ('BGM','AMB'):
                if active.get(bus)==name and not opt:continue
                if bus=='BGM' and name!='停' and active.get(bus) not in (None,'停',name) and not any(z in opt for z in ('_region','_manual_edit','_desk')):
                    opt.setdefault('空拍',2.8)
                active[bus]=name
                if bus=='BGM' and name!='停' and '/' not in name and not files(bus,name,root):
                    for g in ('现代','古代','西方幻想'):
                        if files(bus,g+'/'+name,root):name=g+'/'+name;break
            else:
                hits+=opt.get('连击',1)
                if hits>(16 if advanced else 4):raise ValueError('同一句音效太多，请分行')
                if '交替' in opt:opt['_alt']=choose('SFX',opt['交替'],{})
            if bus=='BGM' and name!='停':opt.setdefault('_score',opt.get('选段','叙事'))
            if bus=='SFX':
                import fracture_rules as fr
                target=fr.route(name,'',opt)
                if target!=name and files(bus,target,root):name=target
                if name=='灵壁细裂':opt.setdefault('增益',-6)
            if bus not in ('MIX','VOICE','EXTRA') and name!='停':file=choose(bus,name,opt)
            if file and bus=='BGM':
                if opt.get('选段'):opt['_score']=opt['选段']
                selector.score(folder(bus,name,root)/file,opt)
                if '起点' in opt:opt.pop('选段',None)
            if bus=='SFX' and opt.get('印记') and file:
                sid=(name,opt['印记'])
                if '取样' in opt:signatures[sid]=file
                file=signatures.setdefault(sid,file)
            if bus=='SFX' and opt.get('湿度') and name.startswith('赤足·'):
                pool=choices.setdefault(('SFX','赤足·浅水'),files('SFX','赤足·浅水',root))
                pool=selector.rank(pool)
                if pool:opt['_puddle']=[p.name for p in pool[:5]]
            if bus=='SFX' and (name.startswith('赤足·') or name.endswith('冲步') or name in ('单枚钱币','出拳破风','拳掌闷击','轻剑快切','并刃架招') or SLOTS.get((bus,name))=='鞋履脚步' or name.startswith(('NSFW/体液滴落·','NSFW/排尿·短溅'))) and file and opt.get('连击',1)>1 and '交替' not in opt and '取样' not in opt:
                variants=[x.name for x in choices[bus,name] if x.name!=file and selector.allowed(x)]
                rand.shuffle(variants)
                opt['_steps']=[file]+variants[:opt['连击']-1]
            plan.setdefault(key,[]).append([bus,name,file,opt if stereo else offset])
    if stereo:
        scene_leads(plan,cfg)
        # A sentence-opening finisher needs room for the wind-up. Never change an authored pause.
        for seq in plan.values():
            if not any(b=='SFX' and f and o.get('_windup') for b,k,f,o in seq):continue
            opt=next((o for b,k,f,o in seq if b=='MIX'),None)
            if opt is None:opt={};seq.insert(0,['MIX','立体声','',opt])
            opt.setdefault('留白',2.38 if any(b=='SFX' and k.endswith('·蓄势') for b,k,f,o in seq) else 1.46)
    return {'config':cfg,'events':plan,'stereo':stereo},sorted(missing)
def marked(turns,events):
    result=[]
    for i,t in enumerate(turns):
        for bus,name,v in events.get(str(i),[]):
            opts=''.join(f'|{k}={x}' for k,x in v.items() if not k.startswith("_")) if isinstance(v,dict) else (f'@{v:g}' if v else '')
            result.append(f'[{bus}:{name}'+opts+']')
        result.append(t)
    return result

HIT=re.compile(r'(?:咔[嚓哒嗒咔]|咯吱|咣当|哐当|轰隆|砰|嘭|啪|哗啦|轰|铛|嗖|咚|噼啪|叮当|唰|哐|嘶啦|噗通|喀嚓|砰砰|嘎吱|锵|噼里啪啦|滴答|咻|嚓|噗|咔|嘣|刺啦|呼啦|叮咚)')
def calm(line,narrator=False):
    m=re.match(r'<\|speaker:(\d+)\|>',line)
    head=m[0] if m else ''
    body=line[len(head):]
    voice0=m[1]=='0' if m else narrator
    simple=re.sub(r'\[[a-z]+\]|[\s，。！!？?、…—~～“”「」"：:,.]','',body)
    only=bool(simple and not HIT.sub('',simple))
    if only or voice0:
        body=re.sub(r'\[angry\]','',body)
        body=re.sub('[！!]+','。',body)
        body=re.sub(r'[？?]{2,}','？',body)
    if only:body=re.sub(r'\[(laughs|laughing|sighs)\]','',body)
    return head+body,only


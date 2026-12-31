"""Cheap continuity pass after the final role mapping. No synthesis or model calls."""
import re,copy,json,hashlib,os,uuid,bisect
from pathlib import Path
import cue_sheet as cue
from functools import lru_cache
CLOTH={'衣料摩擦','衣料轻动','震袖','转身','甲片轻响'}
STEP={'脚步','木地板脚步','草地脚步','石板脚步','雪地脚步'}
ECO={'鸟鸣','猫叫','狗叫','翅膀拍动','乌鸦','马嘶'}
NEG=r'没能|没有|不曾|未曾|还没|未及|并未|不要|打算|准备|差点|尚未|如果|仿佛|好像|犹如|想起|回忆|梦见|原本|曾经|要是|似的|想象|听说|正要|没再|不敢|并不|不许'
SILENT=r'潜行|屏息|屏住呼吸|一动不动|纹丝不动|僵住|悄无声息|死寂|沉默|寂静|无声无息|静默|不敢动'
def density(root):
    try:return max(0,min(100,int((root/'foley-density.txt').read_text())))
    except (ValueError,OSError):return 100
def atomic(file,text):
    tmp=file.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:tmp.write_text(text,'utf8');os.replace(tmp,file)
    finally:tmp.unlink(missing_ok=True)
def bookfile(root,book):
    return root/('foley-'+hashlib.sha256(book.encode()).hexdigest()[:24]+'.json')
def read(root,book):
    if not root or not book or book=='默认':return {}
    try:return json.loads(bookfile(root,book).read_text('utf8'))
    except (OSError,ValueError):return {}
def save(root,book,state):
    if root and state and book and book!='默认':atomic(bookfile(root,book),json.dumps(state,ensure_ascii=False))
def role(t):
    m=re.match(r'<\|speaker:(\d+)\|>',t)
    return int(m[1]) if m else 0
def position(i):
    return [-10,12,23,-22,6,-28,28][(i-1)%7] if i else 0
def update(st,p):
    for a in re.split('[，。？！；]',p):
        if re.search(NEG,a):continue
        if re.search('卸甲|卸下.{0,4}甲|脱下.{0,4}甲|解下.{0,4}甲|未穿甲',a):st['wear']='布'
        elif re.search('皮甲|皮衣|皮袄',a):st['wear']='皮'
        elif re.search('身披.{0,4}甲|铁甲|铠甲|重甲|甲胄|披甲|盔甲|甲片|锁子甲|板甲',a):st['wear']='甲'
        elif re.search('斗篷|长袍|法袍|长裙|丝绸|衣裙|道袍|宽袖|披风|布衣|外套|长衫',a):st['wear']='袍' if '布衣' not in a else '布'
        if re.search('卸下|交出|放下|摘下|丢掉|递给|挂上|解下',a) and re.search('铃|剑|钥匙|钱袋|拐杖|玉佩',a):st.pop('item',None)
        elif re.search('腰间|挂着|手持|佩着|带着|握着|提着|戴着|挑了|拿起|拄着|背着|随身|佩剑',a):
            m=re.search('铜铃|铃铛|风铃|钥匙|钱袋|玉佩|佩剑|长剑|拐杖',a)
            if m:st['item']=m[0]
        if re.search('换上|穿着|脚蹬|足踏|赤脚|光脚',a):
            m=re.search('高跟鞋|皮靴|长靴|战靴|布鞋|赤脚|光脚',a)
            if m:st['shoes']=m[0]
        for rx,pose in [('坐下|落座|坐在|靠在椅','坐'),('躺下|躺在|床上翻','躺'),('上马|骑着马|马背','骑'),('悬浮|御剑|腾空','空'),('起身|站起|走进|下马|落地|站在|离座','站')]:
            if re.search(rx,a):st['pose']=pose
        if re.search('左侧|左边|移到左|向左走',a):st['pan']=-32
        if re.search('右侧|右边|移到右|向右走',a):st['pan']=32
        if re.search('靠近|凑近|走近|走到面前',a):st['near']=True;st['pan']=int(st.get('pan',0)*.38)
        elif re.search('退远|远去|走远|渐远|退到',a):st['near']=False
def motion(st,strong=False):
    if st.get('wear')=='甲':return '甲片轻响'
    if st.get('wear')=='皮':return '衣料摩擦'
    if st.get('wear')=='袍' and not strong and st.get('pose') not in ('坐','躺','骑'):return '衣料摩擦'
    if strong:return '震袖'
    if st.get('pose')=='坐':return '椅子移动'
    if st.get('pose')=='躺':return '衣料摩擦'
    if st.get('pose')=='骑':return '马蹄'
    return '衣料轻动'
def sample(k,st,root):
    rx={'铃铛':'敲一铃铛|单声|单次','木地板脚步':'ShoesWalk|BootWalk','石板脚步':'Boots|靴子','脚步':'装备|Gear','衣料摩擦':'皮革|Leather'}.get(k)
    if k in STEP and st.get('shoes')=='高跟鞋':rx='高跟鞋|Heels'
    if k=='衣料摩擦' and st.get('wear')!='皮':rx='布料|斗篷|Cloak|Cloth|布衣'
    if not rx:return None
    return next((i for i,f in enumerate(cue.files('SFX',k,root),1) if i<=99 and re.search(rx,f.name,re.I)),None)
def floor(p,ground):
    for rx,k in [('木板|木地板|木楼梯|木质地板|木桥','木地板脚步'),('石板|石阶|石砖|大理石','石板脚步'),('雪地|积雪|雪原','雪地脚步'),('草地|草丛|麦田|草坪','草地脚步')]:
        if re.search(rx,p):return k
    return ground
EVIDENCE={'马嘶':'马|坐骑|驹|骏|嘶鸣','火球':'火球|火团|火弹|火焰弹|烈焰|火光炸开','爆炸':'爆|炸|轰|崩塌|巨响','拔剑':'剑|刃|出鞘','甲片轻响':'甲|铠|盔|护腕|金属','雷声':'雷|闪电|霹雳','水滴':'滴|滴答|水珠|雨珠'}
def unsupported(k,p,anchor,st):
    if not anchor:return False
    at=p.find(anchor)
    if at<0:return True
    left=re.split('[，。！？；]',p[:at])[-1]
    clause=left+re.split('[，。！？；]',p[at:])[0]
    if re.search(NEG+'|(?:^|就|好|酷|恰)像|宛如|如同|好似|有如|若是',left+anchor):return True
    if k=='甲片轻响' and st.get('wear')=='甲':return False
    return k in EVIDENCE and not re.search(EVIDENCE[k],clause)
def arrange(events,parts,spoken,names,policy=(3,),amount=100,memory=None,layout=None,starts=None,decisions=(),library=cue.LIB):
    import cinema
    out=copy.deepcopy(events);mode=policy[0]
    import music_guard
    if mode==0:
        music_guard.direct(out,parts,library)
        return out,{}
    for ix,row in out.items():
        out[ix]=[[b,k,o if isinstance(o,dict) else ({'偏移':o} if o else {})] for b,k,o in row]
    animals,life,groups,space,drama=policy[1:] if mode==4 else cinema.PRESETS[mode]
    amount=max(0,min(100,int(amount)))
    names=list(names or [])+['']*16
    aliases={a.strip():i for i,n in enumerate(names[:16]) if i for a in re.split('[/、，,]',n) if a.strip() and a not in ('未知','他','她','我','你','男','女','旁白')}
    ids=[role(t) for t in spoken]
    traits={r[4]:r[7] for r in (decisions or []) if len(r)>7}
    state=copy.deepcopy(memory or {})
    people={i:dict(next((state[a] for a,j in aliases.items() if i==j and a in state),{}),pan=position(i)) for i in range(16)}
    energy=sorted((int(k),v) for k,v in ((layout or {}).get('energy') or {}).items())
    import footstage
    walker=footstage.Walker(people,aliases)
    import foley_v2
    actors=[]
    last_accent=-999
    detail_recent={}
    available=lru_cache(None)(lambda k:bool(cue.files('SFX',k,library)))
    import foley_contacts
    contacts3=foley_contacts.Track(amount,available,space)
    detail2=foley_v2.Scene(amount,(animals,life,groups,space,drama),available)
    point=0;strength='自然';scene='';ground='脚步';who=0;previous=0;tick=0;last={};last_move=-999
    pick=lru_cache(None)(lambda k,shoes,wear:sample(k,{'shoes':shoes,'wear':wear},library))
    for i,(p,t,speaker) in enumerate(zip(parts,spoken,ids)):
        index=str(i);q=out.setdefault(index,[]);tick+=len(p)
        if starts is not None:
            while point<len(energy) and energy[point][0]<=starts[i]:strength=energy[point][1];point+=1
        opt=next((o for b,k,o in q if b=='MIX'),{})
        room=opt.get('空间',scene)
        if room!=scene or opt.get('转场') in ('进门','出门') or not speaker and re.search('次日|翌日|与此同时|另一边|多年后',p):
            walker.cut()
            scene=room;previous=who=0;ground='脚步'
            for j,st in people.items():
                st.pop('pose',None);st.pop('near',None);st['pan']=position(j)
        before=parts[i-1][-48:] if i and not ids[i-1] else ''
        oldposes={j:st.get('pose') for j,st in people.items()}
        if speaker:who=speaker
        else:
            ground=floor(p,ground)
            nextid=ids[i+1] if i+1<len(ids) else 0
            mentions=sorted([(p.index(a),j) for a,j in aliases.items() if a in p])
            if mentions:
                for u,(pos,j) in enumerate(mentions):
                    start=max(p.rfind(c,0,pos) for c in '，。！？；')+1 if not u else pos
                    end=mentions[u+1][0] if u+1<len(mentions) else len(p)
                    update(people[j],p[start:end])
                who=mentions[0][1]
            elif nextid and re.search('说|问|答|道|喊|：',p[-12:]):who=nextid;update(people[who],p)
            elif who and re.match('他|她|随即|随后|转身|接着',p):update(people[who],p)
            else:who=0;people[0]={};update(people[0],p)
        st=people[who];pan=str(st.get('pan',position(who)))
        actors.append((st.get("wear"),pan))
        locked=opt.get('动作')=='关闭' or opt.get('静默') or re.search(SILENT,p) or opt.get('距离') in ('心声','隔门') or any(e[0]=='VOICE' for e in q)
        if space and speaker and amount and not locked and ('声像' not in opt) and (st.get('pan')!=position(who) or speaker>2 or 'near' in st):
            if not any(b=='MIX' for b,k,o in q):q.insert(0,['MIX','立体声',opt])
            opt['声像']=pan;opt['_f6pan']=True
            if 'near' in st and '距离' not in opt:opt.update(距离='近' if st['near'] else '远',_f6dist=True)
        busy=any(e[0]=='EXTRA' for e in q)
        # Preserve explicit manual cues. Suppress or thin optional decoration first.
        for e in q[:]:
            b,k,o=e
            if b!='SFX' or not isinstance(o,dict):continue
            if o.get('_detail')=='life':
                if locked or not (animals if k in ECO else life) or amount<(42 if k in ECO else 28) or (strength=='克制' and k in ECO):
                    q.remove(e);continue
            if not (o.get('_detail') or o.get('_model')):continue
            if o.get('_model') and k=='翅膀拍动' and '猫' in p and not re.search('翅|翼|鸟|雀|鸽|蝙蝠|飞禽|蝴蝶',p):
                if not animals or amount<42 or locked or re.search('没有猫|猫叫声已停|猫头鹰|猫耳|野猫般|像猫',p) or any(x[1]=='猫叫' for x in q):q.remove(e);continue
                e[1]=k='猫叫';o.clear();o.update(_detail='life',偏移=.2,增益=-10,声像='-52',时长=1.7)
            if o.get('_model') and unsupported(k,p,o.get('锚'),st):q.remove(e);continue
            if k=='椅子移动' and o.get('_detail')=='life' and busy and '椅' not in p and re.search('走进|步入|踏进',p):q.remove(e);continue
            if k in CLOTH and re.search('甩.{0,3}尾巴|摇尾巴|摇尾|甩尾',p) and not re.search('衣袖|甩袖|长袖',p):q.remove(e);continue
            if k in STEP:
                if st.get('pose')=='空' and '脚步声' not in p:q.remove(e);continue
                if re.search('屋里|门内|隔门|门后',p) and '脚步' in p:
                    k='木地板脚步' if re.search('木屋|木板|木地板',p) else '脚步'
                    o.update(增益=-10,声像='36>18',时长=1.3)
                    if '急促' in p:o.update(连击=2,间隔=.24)
                elif k=='脚步':k=ground
                elif k=='石板脚步' and ground!='脚步':k=ground
            if k in CLOTH and st.get('wear')=='袍' and k in ('衣料轻动','转身'):k='衣料摩擦'
            if k=='甲片轻响' and st.get('wear') in ('袍','布','皮') and not re.search('甲片|铁甲|盔甲',p):k=motion(st)
            if k in CLOTH and o.get('锚') and st.get('wear')=='甲':k='甲片轻响';o['声像']=pan
            if k in CLOTH and o.get('锚'):o['声像']=pan
            if k=='猫叫' and '猫' in p and p.count('猫')==1:o.update(锚='猫',偏移=.12,增益=-10)
            num=pick(k,st.get('shoes'),st.get('wear'))
            if num:o.setdefault('取样',num)
            if k!=e[1]:q[q.index(e)]=[b,k,o]
        if locked:
            if drama and not speaker and amount>=40 and not opt.get('静默') and opt.get('动作')!='关闭' and not any(e[0]=='VOICE' for e in q) and re.search('屏住呼吸|屏息凝神|凝神细听',p) and not re.search('没有|并未|假如|如果|不敢|仿佛',p):
                if not any(b=='SFX' and k=='心跳' for b,k,o in q) and sum(o.get('连击',1) for b,k,o in q if b=='SFX')<16 and available('心跳'):
                    m=re.search('屏住呼吸|屏息凝神|凝神细听',p)
                    if p.count(m[0])==1:q.append(['SFX','心跳',{'锚':m[0],'增益':-15,'听感':'聚焦' if space else '自然','时长':1.7,'_f6':'拟音2'}])
            if not speaker:walker.apply(q,p,people,False,amount,available)
            continue
        hits={k for b,k,o in q if b=='SFX'}
        busy=any(e[0]=='EXTRA' for e in q)
        quiet=bool(re.search(r'\[whisper\]|传音|心声|耳语',t) or opt.get('情势')=='警觉' or strength=='克制' or speaker and re.search(SILENT,before))
        slots=(2 if speaker and amount>=52 else 1 if len(p)<18 else 2+int(amount>=55)+int(amount>=85))
        if len(p)>=40 and amount>=55:slots=max(slots,4)
        if busy and len(p)<42:slots=max(1,slots-1)
        def add(k,threshold,db,anchor='',delay=.06,side=None,why='动作',actor=None):
            nonlocal last_move
            if (threshold>1 and amount<threshold) or k in hits or len(hits)>=slots and threshold>5 or len(hits)>=6:return
            if k in BELL_SLOTS and BELL_SLOTS&hits:return
            if k in CLOTH and (CLOTH|CLOTH_FX)&hits or k in STEP and STEP&hits:return
            if threshold>5 and (quiet or tick-last.get(k,-999)<(9 if why=='听者反应' else max(14,88-amount))):return
            if anchor and (p.count(anchor)!=1 or not re.fullmatch(r'\w{1,24}',anchor)):return
            if anchor and re.search(NEG,re.split('[，。！？；]',p.partition(anchor)[0])[-1][-10:]):return
            if anchor and any(b=='SFX' and isinstance(o,dict) and o.get('锚') and abs(p.find(o['锚'])-p.find(anchor))<3 for b,n,o in q):return
            if not anchor and (delay>len(p)*.21 or any(b=='SFX' and isinstance(o,dict) and not o.get('锚') and abs(o.get('偏移',0)-delay)<.38 for b,n,o in q)):return
            o={'偏移':round(delay,2),'增益':db-(2 if busy else 0),'声像':str(side if side is not None else pan),'_f6':why}
            if anchor:o['锚']=anchor
            if k in CLOTH or k in STEP or k in ('铃铛','钥匙','椅子移动','水滴','吞咽','钱币落桌','翅膀拍动'):o['切片']='单次'
            if k=='铃铛':o['时长']=1.25
            num=pick(k,(actor or st).get('shoes'),(actor or st).get('wear'))
            if num:o['取样']=num
            q.append(['SFX',k,o]);hits.add(k);last[k]=tick
            if k in CLOTH or k=='椅子移动':last_move=tick
        if not speaker:
            if life:
                for pat,k in [('银币|铜币|金币','钱币落桌'),('铜铃|铃铛|风铃','铃铛'),('杯底|瓷杯|茶杯','杯子落桌')]:
                    m=re.search(pat,p)
                    if not m:continue
                    clause=next((a for a in re.split('[，。！？]',p) if m[0] in a),'')
                    if re.search('落在|放在|放下|搁在|叮当|摇了|摇响|拨动|碰响|响起|敲响|轻响|叮铃',clause) or k=='铃铛' and re.search('挑了|拿起',clause) and re.search('声音|响|清脆',p[m.end():m.end()+15]):
                        add(k,1,-6 if k!='铃铛' else -9,m[0],.18,why='物件接触')
                m=re.search('挤了|挤过|挤进|侧身|俯首|点了点头|摇了摇头|转过头|探身|靠过来|挺身|抱臂|攥紧|欠身|猛然回头',p)
                if m:add(motion(st,'猛' in m[0]),26,-7 if '挤' in m[0] else -11,m[0],why='穿戴')
                if oldposes.get(who)=='坐' and re.search('起身|后仰|身子前倾|往后一靠',p):add('椅子移动',45,-11,why='坐姿')
                m=re.search('走进|(?:步入|迈入)(?!百倍|[一二三四五六七八九十0-9]+阶|境界|新阶段|人生|成年|青春|中年|老年|时代|巅峰)|踏进|走出|走近|走远|走到|来到|穿过|跟上',p)
                if m and st.get('pose')!='空':
                    if '脚步' in hits and '脚步声' in p and ground!='脚步' and not re.search(NEG,p[:m.start()]):
                        hits.remove('脚步')

                    add('马蹄' if st.get('pose')=='骑' else ground,34,-9,m[0],.08,'-38>'+pan,why='落脚')
                    if '脚步声' in p:hits.add('脚步')
                    if st.get('item') in ('铜铃','铃铛','风铃','钥匙') and not re.search('放下|摘下|捂住',p):
                        add('钥匙' if st['item']=='钥匙' else '铃铛',59,-14,delay=min(1.55,len(p)*.12),why='随身物品')
                if st.get('item')=='拐杖' and m:add('敲击',51,-12,delay=.75,why='杖尖触地')
                if re.search('衣袖|衣摆|裙角|斗篷|披风',p) and re.search('风吹|拂过|掀起|翻飞|飘动|猎猎',p):
                    add(motion(st,'猎猎' in p),30,-10,delay=.24,why='风与衣料')
            if animals and not re.search('暴雨|暴雪|死寂|战场|没有鸟|无鸟|潜伏',p) and not hits&ECO:
                if re.search('麦田|树梢|屋檐|林间|牧场|果园|庭院|草地',p):add('翅膀拍动' if '鸟鸣' in last else '鸟鸣',43,-13,delay=.56,side='-38>-72',why='生态')
                elif re.search('村庄|巷口|乡间',p) and re.search('黄昏|入夜|夜色',p):add('狗叫',58,-15,delay=1.,side='62',why='生态')
            if life and re.search('闹市|集市|市集|叫卖|拥挤',p) and not re.search('空荡|散去|冷清|无人',p):
                add('马车驶过' if scene=='街巷' and re.search('王国|马车|骑士|古城',p) else '脚步',78,-15,delay=4.8,side='70>-56',why='街景')
        elif life and not quiet:
            trigger=bool(re.search(r'^什么[？！!]+|岂有此理|放肆|怎么可能|住手|大胆|[？！!]{2,}|\[angry\]',t))
            lead=re.search('躬身|点头|欠身|拍桌|行礼|起身|摇头|抱拳|挥袖|转身',before[-15:])
            prevhits={e[1] for e in out.get(str(i-1),[]) if e[0]=='SFX'}
            if not (drama and re.search('死了|去世|牺牲了|没能回来|真相是|背叛了|再也见不到|你被捕了',p)) and not lead and not prevhits&CLOTH and (trigger or tick-last_move>max(12,98-amount)):
                intro=bool(re.search('笑着|招呼|打量|问|迟疑|犹豫|叹息|轻声|小心|靠近',before[-16:]) or '？' in p)
                trait=traits.get(names[speaker].split('/')[0],'')
                threshold=18 if trigger else 38 if intro or strength in ('活跃','惊动') else 53 if previous!=speaker else 76
                if trait in ('沉稳','清冷','威严') and not trigger:threshold+=10
                add(motion(st,trigger),threshold,-6 if trigger else -12,delay=.02 if trigger else .11,why='对白动作')
            if drama and re.search('死了|去世|牺牲了|没能回来|真相是|背叛了|再也见不到|你被捕了',p):
                def cut(j):
                    return any(b=='MIX' and ('转场' in o or '空间' in o) for b,k,o in out.get(str(j),[])) or re.match('次日|翌日|与此同时|另一边|多年后',parts[j])
                first=max([max(0,i-4)]+[j for j in range(max(0,i-4),i+1) if cut(j)])
                end=next((j for j in range(i+1,min(len(ids),i+5)) if cut(j)),i+5)
                near={j for j in ids[first:end] if j and j!=speaker}
                if re.search('没死|没去世|没有|要是|如果|假如|听说|难道',p):near=set()
                if len(near)==1:
                    other=near.pop();listener=people[other]
                    add(motion(listener),52,-12,delay=min(1.75,.135*len(p)),side=listener['pan'],why='听者反应',actor=listener)
        if not speaker and life:contacts(q,p,pan,available)
        if not speaker and not quiet and amount>=72:
            detail_layer(q,p,st,scene,amount,animals,life,busy,tick,detail_recent,available,ground)
        props(q,p,st,available)
        if not speaker:walker.apply(q,p,people,life,amount,available)
        if any(b=='SFX' and k.startswith('心理·') for b,k,o in q):last_accent=tick
        elif drama and not quiet and tick-last_accent>=max(90,350-amount*2.5) and footstage.accent(q,p,amount,available):last_accent=tick
        if not speaker:
            import perspective
            perspective.tie(q,p,st,people,aliases,state,library,amount,life,space,drama,before)
        if life or drama:
            detail2.line(q,p,speaker,st,names[who].split('、')[0] if who else '',pan,room,quiet)
        if life and not speaker:contacts3.apply(q,p,st,pan,quiet,animals)
        if speaker:previous=speaker
        for k in hits:
            if k in ECO or k in CLOTH:last[k]=tick
    for a,j in aliases.items():
        state.setdefault(a,{}).update({k:x for k,x in people[j].items() if k in ('item','wear','shoes','gear')})
        for prop in ('item','wear','shoes','gear'):
            if prop not in people[j]:state[a].pop(prop,None)
    if amount:
        import film_direction
        film_direction.direct(out,parts,spoken,ids,aliases,amount,(animals,life,groups,space,drama),available,layout)
    if space or drama:
        import immersive
        immersive.plan(out,parts,ids,names,layout,starts,amount,space,drama,available,library)
    if drama:
        import cine_plan
        cine_plan.direct(out,parts,ids,amount,available,layout,starts,life)
    if amount and (life or drama):
        import combat_scene
        combat_scene.decorate(out,parts,ids,amount,space,available)
    if mode==3 and amount>=40:
        import sound_mode
        sound_mode.layer(out,parts,spoken,ids,actors,amount,available,SILENT)
    if life or drama:
        import contact4,battle_arc
        contact4.apply(out,parts,ids,actors,amount,available,aliases)
        if drama:battle_arc.score(out,parts,layout,library)
    if mode in (2,3) and amount>=45:
        import borrow_foley
        borrow_foley.attach(out,parts,spoken,layout,starts,library,amount)
        import open_foley
        open_foley.attach(out,parts,spoken,layout,starts,library,amount)
    if mode in (2,3) or (mode==4 and drama):
        import grand_cast
        grand_cast.route(out,parts,ids,amount,available)
        import element_scene
        element_scene.route(out,parts,ids,amount,available)
    if amount and (life or drama):
        import life_scene
        life_scene.enrich(out,parts,spoken,ids,aliases,actors,state,memory,amount,(animals,life,groups,space,drama),available)
    music_guard.direct(out,parts,library)
    return {k:q for k,q in sorted(out.items(),key=lambda z:int(z[0])) if q},state



# At high density reserve distinct instants, not a fixed number of effects per line.
def detail_layer(q,p,st,scene,amount,animals,life,busy,tick,history,available,ground):
    if amount<72 or len(p)<4:return
    cold=bool(re.search('冰封|严冬|雪|寒冬|寒霜|暴雨|大风|狂风|雷雨|暴风|凛冬',p))
    market=re.search('集市|闹市|摊贩|摊位|街市|摊前|市集',p)
    crowd=re.search('人群|人声|忙碌|热闹|顾客|排起|长队|叫卖|拥挤|谈笑|喧哗|喧闹',p)
    blocked='空荡|空无|散尽|散去|无人|安静|潜伏|埋伏|冷清|废弃|荒废|空无一人|战火|撤离|血泊|厮杀'
    live=crowd and not re.search(blocked,p)
    current={k for b,k,o in q if b=='SFX'}
    beds={k for b,k,o in q if b=='AMB'}
    budget=min(6,1+len(p)//13+(amount>=92))
    left=min(1+int(amount>=88)+int(amount>=98),budget-len(current))
    if left<=0:return
    occupied=[]
    for b,k,o in q:
        if b=='SFX' and isinstance(o,dict):
            occupied.append(.22*max(0,p.find(o.get('锚','')))+o.get('偏移',0))
    candidates=[]
    for a in re.finditer('[^，。！？；：、…]+',p):
        c=a[0]
        if re.search(NEG+'|未曾|未能|未把|不把|没把|不曾|未曾|并没有|刚想|想要|打算|未等|想把|不准|没敢|停止|未伸|没伸|没拿|没递|没有|未见|还未|没有|并非|未响|不再|没了|没响|没动|似乎|宛如|有如|仿若|如同|好似|像|假如|难道|不见|未开|未燃|熄灭|熄了|冷却|冷透|没点|早已灭|无火|无声|说起|想象|说到|别去|将要|若是|不想|不要|不肯|不愿|不能|不许|拒绝|不曾|没去|没走|没进|没开|尚无',c):continue
        def offer(limit,key,rx,gain,side,reason,offset=0,length=.85,priority=1):
            if key in BELL_SLOTS and current&BELL_SLOTS:return
            if amount<limit or key in current or tick-history.get(key,-999)<(170 if key in ('炉火微响','暮虫短鸣','木轴吱呀') else 55):return
            m=re.search(rx,c)
            if not m or p.count(m[0])!=1:return
            pos=a.start()+m.start()
            candidates.append((-priority,pos,key,m[0],gain,side,reason,offset,length))
        if life:
            if not beds&{'壁炉'} and re.search('正旺|烧得|燃着|燃烧|燃起|烧着|噼啪|劈啪|跳动|摇曳|爆响|熊熊|旺盛|烧旺|添柴|火苗',c):
                offer(74,'炉火微响','壁炉|炉火|柴火|篝火|火塘|炭火|火堆',-7,'-40','燃柴',.38,2.65,4)
            if live and market and re.search('排|买|卖|忙|顾客|打包|装袋',c) and '塑料' not in p:
                offer(91,'打开纸袋','面包摊|面包店|烘焙摊|糕点摊|纸袋',-10,'-55>-30','摊位包装',.12,.95,2)
            if live and re.search('酒馆|茶馆|酒楼|客栈|餐厅|饭馆|酒客|食客|茶楼',p) and re.search('坐|落座|围着|围坐|挤在|围在|起身',c):
                offer(87,'椅子移动','长桌|桌边|桌前|落座|围坐|椅子',-10,'53','邻桌挪座',.12,.75,2)
            if re.search('夹菜|动筷|扒饭|端起饭碗|放下筷子|碰着碗',c):
                offer(76,'碗筷','夹菜|动筷|扒饭|饭碗|碰着碗|放下筷子',-8,'22','餐具接触',.1,.7,4)
            if re.search('开锁|插进锁|插入锁|扭动钥匙|拧动钥匙',c):
                offer(78,'锁扣','开锁|插进锁|插入锁|扭动钥匙|拧动钥匙',-8,'15','锁芯转动',.35,.45,3)
            if re.search('走|提|挤|经过|卖|摇|吹|拂',c) and (market or re.search('吹|拂|摇',c)) and not re.search('捂住|坏了|无风|停了|收起|摘下',c):
                offer(94,'铃铛','风铃|铃铛摊',-11,'62>29','悬铃轻摆',.14,1.15,2)
            if not current&CLOTH and st.get('pose')!='空' and not re.search('隔空|远程|法术|念力|魔法|凭空|自动|机械臂|机器人|无人机',c):
                if re.search('把.{0,8}(?:放在|递给|放到|放下|搁在)|伸手|探手|抬手|弯腰|俯身|探身|掏出|接过|递过|拿起|拾起|举起|抱起|扶起|抽出|拔出|撑伞|合上书|端起|拉开抽屉|按住|低头看|摊开手|转过身',c):
                    key='甲片轻响' if st.get('wear')=='甲' else '衣料轻动'
                    offer(80,key,'伸手|探手|抬手|弯腰|俯身|探身|掏出|接过|递过|拿起|拾起|举起|抱起|扶起|抽出|拔出|撑伞|合上书|端起|拉开抽屉|按住|低头看|摊开手|转过身|把.{1,2}',-9,str(st.get('pan',0)),'伸手牵动衣料',-.14,.58,3)
            if re.search('赶着马车|马车|牛车|驴车',c) and re.search('驶|走动|经过|碾过|赶着|颠簸|穿过',c):
                offer(92,'木轴吱呀','马车|牛车|驴车',-12,'42>-25','轮轴受力',.4,.85,1)
        if animals and not cold and '夜虫' not in beds and not re.search(blocked+'|虫鸣停|虫声停|寂静|没有虫|无虫|室内|屋内|城中|穿过隧道',p) and re.search('黄昏|入夜|傍晚|暮色|夜幕|夏夜|夜色|薄暮',p) and scene not in ('酒馆','卧室','室内','山洞'):
            offer(90,'暮虫短鸣','麦田|稻田|草丛|田埂|田野|林间|草地|池塘|稻田|田边|草甸',-11,'-54','暮色田野',.35,2.75,2)
    for _,pos,k,anchor,db,side,why,delay,dur in sorted(candidates):
        at=.22*pos+delay
        if left<=0:break
        if k in current or any(abs(at-x)<(.42 if why=='伸手牵动衣料' else .73) for x in occupied):continue
        if not available(k):continue
        opt={'锚':anchor,'偏移':delay,'声像':side,'增益':db-int(busy),'时长':dur,'_f6':why}
        if k=='铃铛':opt['取样']=1
        if k not in ('炉火微响','暮虫短鸣'):opt['切片']='单次'
        q.append(['SFX',k,opt]);current.add(k);occupied.append(at);history[k]=tick;left-=1



# Do not replace an authored cue, including when its source is a legacy file.
BELL_SLOTS={'铃铛','小铜铃','黄铜手铃','铜风铃','陶瓷风铃','铝风铃'}
CLOTH_FX={'衣料摩擦','衣料轻动','衣袍摆动','袖口轻擦','布衣摩擦'}
def props(q,p,st,available):
    for e in q:
        bus,k,o=e
        if bus!='SFX' or not isinstance(o,dict) or not (o.get('_detail') or o.get('_model') or o.get('_f6')):continue
        key=k
        if k=='铃铛':
            text=st.get('item','') if o.get('_f6')=='随身物品' else p
            if '风铃' in text:key='陶瓷风铃' if re.search('瓷|陶',text) else '铝风铃' if '铝' in text else '铜风铃'
            elif re.search('手铃|大铜铃|大铃铛',text):key='黄铜手铃'
            else:key='小铜铃'
        elif k=='衣料摩擦' and st.get('wear')=='袍' and re.search('挤|转身|迈|甩|冲|挥|抖',p):key='衣袍摆动'
        elif k=='衣料摩擦' and st.get('wear') in ('布','袍'):key='布衣摩擦'
        elif k=='衣料轻动' and (o.get('_f6')=='伸手牵动衣料' or re.search('袖|抬手|伸手|递过',p)):key='袖口轻擦'
        elif k=='杯子落桌' and re.search('茶杯|茶盏',p):key='茶杯轻放'
        elif k=='钥匙' and '钥匙串' in p:key='钥匙串'
        elif k=='锁扣' and re.search('门闩|插销',p):key='门闩滑动'
        elif k=='椅子移动' and '沙发' in p:key='沙发落座'
        elif k=='钱币落桌' and re.search('一枚.{0,3}币',p):key='单枚钱币'
        if key!=k and available(key):
            e[1]=key;o.pop('取样',None)
            if key in BELL_SLOTS:
                o.pop('切片',None)
                if key=='小铜铃':
                    o['取样']=2
                    carry=o.get('_f6')=='随身物品'
                    o.update(时长=1.05 if carry else 2.1,增益=-16 if carry else -9)
        if e[1] in CLOTH_FX and not o.get('_clothboost'):
            o['增益']=min(-2,o.get('增益',-8)+4)
            o['_clothboost']=4

CONTACT=[
('钱袋轻摇','掂了掂钱袋|摇了摇钱袋|钱袋轻响|摇晃钱袋|掂起钱袋|钱袋叮当','钱币落桌'),
('钥匙串','晃了晃钥匙|摇了摇钥匙|钥匙串叮当|抓起钥匙串','钥匙'),
('茶盖轻碰','掀开茶盖|拨动茶盖|拨了拨茶盖|茶盖轻碰|盖上壶盖|揭开壶盖|掀起杯盖|茶盖刮过','杯子落桌'),
('茶杯轻放','放下茶杯|搁下茶盏|放下茶盏|茶杯落桌','杯子落桌'),
('门闩滑动','拉开门闩|抽开门闩|插上门闩|拔出插销|插上插销|拨开插销','锁扣'),
('案板切菜','切菜|切葱|切着菜|切萝卜|切黄瓜|切蒜|剁菜|菜刀落在案板','做饭'),
('搓手','搓了搓手|搓着双手|搓了搓双手|搓着手',''),
('扇子扇动','摇着折扇|扇了扇风|轻摇纸扇|摇着蒲扇|摇了摇扇子|轻摇折扇',''),
('沙发落座','坐进沙发|坐到沙发|跌坐在沙发|陷进沙发|坐在沙发上去','椅子移动'),
('毛巾擦拭','毛巾擦|毛巾轻擦|毛巾抹|毛巾擦拭',''),
('枕头移动','挪了挪枕头|挪开枕头|拍松枕头|整理枕头',''),
('床单翻动','整理床单|掀开被单|拉起被单|床单窸窣|铺开床单|掀起床单',''),
('拉链开合','拉开拉链|拉上拉链|拉下拉链|拉动拉链',''),
('火柴划燃','划亮火柴|划着火柴|擦亮火柴|划燃火柴|划了一根火柴','点火')]
def contacts(q,p,pan,available):
    if any(b=='SFX' and k.startswith('NSFW') for b,k,o in q):return
    used={k for b,k,o in q if b=='SFX'}
    if len(used)>=6:return
    for c in re.finditer('[^，。；！？]+',p):
        if re.search(NEG+'|没|想要|像|如同|未|不肯|不愿|别再|不能|刚想|不去|禁止|请你|不许|假装|若是',c[0]):continue
        for k,rx,alt in CONTACT:
            if k in used or alt in used:continue
            m=re.search(rx,c[0])
            if not m or p.count(m[0])!=1 or not available(k):continue
            if any(b=='SFX' and isinstance(o,dict) and o.get('锚') and abs(p.find(o['锚'])-p.find(m[0]))<=2 for b,key,o in q):continue
            q.append(['SFX',k,{'锚':m[0],'偏移':.05,'增益':-7,'声像':pan,'_f6':'明确接触'}])
            used.add(k)
            if len(used)>=6:return
            break



"""Cheap scene scoring, before sample selection. Mixer never edits the source text."""
import re,random,copy
MODES=('纯净阅读','自然沉浸','影视沉浸','广播剧','自定义')
LABELS=('动物生态','生活细节','龙套互动','空间遮挡','剧情动态')
PRESETS=((0,0,0,0,0),(1,0,0,1,0),(1,1,1,1,1),(1,1,1,1,1))
def score(events,parts,spoken,policy,allow_groups=True):
    mode,*flags=policy
    animals,life,groups,space,drama=flags if mode==4 else PRESETS[mode]
    out={};recent={};cursor=0;prior='';bed='';danger=False
    for i,p in enumerate(parts):
        cursor+=len(p)
        seq=copy.deepcopy(events.get(str(i),[]))
        if mode==0:
            seq=[e if e[0]=='VOICE' else ['MIX','立体声',{'语速':e[-1]['语速']}] for e in seq if e[0]=='VOICE' or e[0]=='MIX' and '语速' in e[-1]]
            if seq:out[str(i)]=seq
            continue
        if not groups:seq=[e for e in seq if e[0]!='EXTRA']
        opt=next((e[-1] for e in seq if e[0]=='MIX'),{})
        if not space:opt.pop('转场',None)
        if not drama:opt.pop('情势',None)
        if not any(e[0]=='MIX' for e in seq):control=['MIX','立体声',opt]
        else:control=None
        prev=bed;bed=next((e[1] for e in seq if e[0]=='AMB'),bed)
        room=opt.get('空间',prior)
        nar=spoken[i].startswith('<|speaker:0|>')
        q=re.sub('“[^”]*”','',p) if nar else ''
        silent=opt.get('静默') or re.search('寂静|无声|安静|静悄悄|无人|死寂|肃静|沉默|空荡|静默|回忆|想起|比喻|仿佛|梦见',q)
        crossing='，'.join(t for t in re.split('[，。！？；]',q) if not re.search('尚未|还没|没有|并未|没能|未曾|正要|准备|打算|试图|如果|假如|仿佛|想起|梦见',t))
        if space and crossing:
            if re.search('隔着.{0,3}门|门后传来|隔墙',crossing):opt.setdefault('转场','隔门')
            elif re.search('走进|踏进|推开|走入|钻进|步入|进入',crossing) and re.search('酒馆|客栈|屋里|房间|大厅|店里|大门|木门|客厅|室内',crossing):opt.setdefault('转场','进门')
            elif re.search('走出|冲出|推门而出|来到城外|回到街上',crossing):opt.setdefault('转场','出门')
        if drama and q:
            if re.search('危机解除|松了口气|恢复平静|放下心|如释重负|虚惊一场',q):opt.setdefault('情势','舒缓')
            elif re.search('杀气|危险逼近|虫鸣.{0,4}消失|屏住呼吸|猛然警觉|不祥的预感|威压降临|突然安静',q):opt.setdefault('情势','警觉')
            elif re.search('回家|炊烟|团聚|依偎|重逢',q):opt.setdefault('情势','温情')
        if opt.get('情势')=='警觉':danger=True
        elif opt.get('情势') in ('温情','舒缓') or room!=prior:danger=False
        if danger or silent:seq=[e for e in seq if e[0]!='EXTRA']
        if opt.get('情势')=='警觉' and bed in ('林间鸟鸣','夜虫','人群') and not any(e[0]=='AMB' for e in seq):
            seq.append(['AMB','停',{'淡化':1.45}])
            bed='停'
        hits={e[1] for e in seq if e[0]=='SFX'}
        for k in hits:recent[k]=cursor
        crowd=any(e[0]=='EXTRA' for e in seq)
        def add(k,pan,db,sec):
            if k in hits or cursor-recent.get(k,-1000)<350 or len(hits)>=(4 if mode==3 else 3):return
            seq.append(['SFX',k,{'_detail':'life','偏移':round(sec,2),'增益':db,'声像':pan,'时长':2.6}])
            hits.add(k);recent[k]=cursor
        if drama and opt.get('情势')=='警觉' and re.search('心跳|心脏狂跳|心如擂鼓',q) and not silent:add('心跳','0',-8,.1)
        if life and groups and crowd and not silent and not opt.get('布景') and re.search('相谈|闲聊|谈笑|碰杯|喧哗|交谈',q):
            add('衣料摩擦','55>32',-11,2.4)
        if q and len(q)>=23 and not silent and not danger and not opt.get('布景') and (bed!=prev or room!=prior or i==0 or mode==3):
            market=re.search('闹市|集市|市集|商街|摊贩|市场',q)
            tavern=re.search('酒馆|酒楼|客栈|餐馆|茶馆',q)
            meadow=re.search('麦田|草地|田野|林间|树梢|院落|村庄|牧场|山林',q)
            late=re.search('夜里|深夜|午夜|夜幕|夜色',q)
            if animals and (meadow or (mode!=1 and (market or tavern))):
                if not re.search('无鸟|没有.{0,4}(鸟|动物)|暴雨|暴雪|战场',q):
                    options=['翅膀拍动','鸟鸣'] if market else ['猫叫'] if tavern else ['狗叫'] if late else ['鸟鸣','翅膀拍动']
                    if not any(x in hits for x in ('猫叫','狗叫','鸟鸣','翅膀拍动')) and (not tavern or '猫' in q or random.random()<.22):
                        add(random.choice(options),'52>85' if market else '-58>-80',-9 if not late else -13,min(6.6 if crowd else .45,len(q)*.14))
            if life and market:add('石板脚步' if re.search('骑士|王国|古城|石板',q) else '脚步','35>-32',-11,1.35)
            if life and tavern:add('椅子移动' if '杯' in q else '杯子落桌','-62',-11,.45)
            if life and re.search('推开木门|推开房门|推开大门',crossing):add('开门','-22',-6,0)
            if life and mode==3 and crowd:add('衣料摩擦','42',-12,3.6)
            if animals or life:opt['布景']='完成'
        if opt and control:seq.insert(0,control)
        if seq:out[str(i)]=seq
        prior=room
    from action_detail import enrich
    return enrich(out,parts,spoken,policy,allow_groups)

def perspective(y,t,opt,lead,offset):
    import numpy as np
    from scipy.signal import lfilter
    passage=opt.get('转场')
    if passage and t['bus']=='AMB':
        u=np.clip((np.arange(len(y),dtype='f')+offset)/max(18000,lead),0,1)
        u=u*u*(3-2*u)
        w=np.ones_like(u) if passage=='隔门' else u if t['out'] else 1-u
        if np.any(w):
            low=lfilter([.19],[1,-.81],y,axis=0)
            y+=w[:,None]*(.55*low-y)
    return y
def dynamics(opt,n):
    import numpy as np
    mood=opt.get('情势')
    if not mood:return 1.
    u=np.linspace(0,1,n,dtype='f')
    curve=np.sin(np.pi*u)**2
    return (1+{'警觉':-.68,'舒缓':.16,'温情':-.17}[mood]*curve)[:,None]


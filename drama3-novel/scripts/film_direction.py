"""Narrative continuity and gentle, line-local bed automation."""
import re
from foley_v2 import DENY,generated
def direct(events,parts,spoken,roles,aliases,amount,features,available,layout):
 animals,life,groups,space,drama=features
 state={};place='';bed='';pending='';pending_at=-99
 total=0;last={};last_music=None;span=0
 for i,(p,t,role) in enumerate(zip(parts,spoken,roles)):
    q=events.setdefault(str(i),[])
    mix=next((o for b,k,o in q if b=='MIX'),None)
    def control():
        nonlocal mix
        if mix is None:
            mix={};q.insert(0,['MIX','立体声',mix])
        return mix
    opt=mix or {}
    for b,k,o in q:
        if b=='AMB':bed=k
        if b=='BGM':
            if last_music is not None:last_music['_span']=round(span,1)
            last_music=o if drama and o.get('_score') else None;span=0
    span+=len(p)/4.15+opt.get('留白',0)
    total+=len(p)
    room=opt.get('空间',place)
    if room!=place or opt.get('转场') or (not role and re.search('次日|翌日|与此同时|另一边|多年后|黄昏时|第二天',p)):
        state.clear();pending='';place=room
    if opt.get('动作')=='关闭' or opt.get('静默') or opt.get('距离') in ('心声','隔门') or any(b=='VOICE' for b,k,o in q):continue
    clear=[c for c in re.findall(r'\w+',p) if not DENY.search(c) and not re.search('如果|险些|准备|还没|本打算|正要|好似|仿佛|听不见|没来得及|没能|未曾|不要|不敢|想象|梦见|回忆',c)]
    clean='，'.join(clear)
    def find(rx):
        m=re.search(rx,clean)
        return m[0] if m and p.count(m[0])==1 else ''
    def contains(keys):return any(b=='SFX' and k in keys for b,k,o in q)
    count=0
    def add(k,a,dt,db,side=0,**more):
        nonlocal count
        if not a or contains({k}) or not available(k) or count>=1+(amount>=58)+(amount>=92):return
        if sum(o.get('连击',1) for b,n,o in q if b=='SFX')+more.get('连击',1)>16:return
        if total-last.get(k,-999)<22 and k!='呼吸':return
        q.append(['SFX',k,dict(锚=a,偏移=dt,增益=db,声像=str(side),切片='单次',_tier=1,_f6='连续动作',**more)])
        count+=1;last[k]=total
    if not role and life and amount>=35:
        for b,k,o in q:
            if b=='SFX' and k=='猫叫' and generated(o) and '猫' in clean and amount>=75:
                o.update(增益=-7,切片='单次',时长=1.35)

        cloth={'衣料摩擦','衣袍摆动','甲片轻响','衣料轻动','袖口轻擦','布衣摩擦','震袖'}
        drop=find('掉在|落在|摔在|落到|跌落在|掉落在')
        if drop and re.search(r'(长剑|刀剑|匕首|铁剑|钥匙串|硬币|铜钱|银币)\w{0,7}(掉在|落在|摔在|落到|跌落在|掉落在)\w{0,5}(木板|木地板|青石板|石板|瓷砖|大理石|地毯|草地|水泥地)',clean):
            soft=bool(re.search('地毯|草地',clean));wood=bool(re.search('木板|木地板',clean))
            k='钥匙串' if '钥匙串' in clean else '单枚钱币' if re.search('硬币|银币|铜钱',clean) else '金属余震'
            add(k,drop,.08,-14 if soft else -7 if wood else -4,0,时长=.24 if soft else .57 if wood else 1.1,**({'遮挡':'远景'} if soft else {}))
            if amount>=68 and wood:add('敲击',drop,.04,-11,0,时长=.21)
        blade=find('拔剑|拔刀|拔出长剑|抽出长剑|抽刀|抽剑|长剑出鞘|拔出佩剑')
        if blade:
            if amount>=65 and not contains(cloth):add('甲片轻响' if re.search('铁甲|铠甲|甲胄',clean) else '袖口轻擦',blade,-.23,-11,-12)
            add('拔刀',blade,.02,-5,-10)
            if amount>=80 and not contains({'刀剑碰撞','格挡'}):add('剑鸣',blade,.48,-13,14,时长=1.25)
        if find('拍案而起|拍桌而起|拍桌子|猛拍桌面'):
            a=find('拍案而起|拍桌而起|拍桌子|猛拍桌面')
            add('拍桌',a,0,-5)
            if '而起' in a and amount>=66:add('椅子移动',a,.29,-11,19,时长=.82)
            if amount>=82 and re.search('茶盏|茶杯|杯盖',clean):add('茶盖轻碰',a,.15,-10,-15)
        a=find('两枚银币|两枚铜币|两枚金币')
        if a and re.search('放在桌|搁在桌|放到桌|丢在桌|扔上柜',clean):
            for j,(b,k,o) in enumerate(q):
                if b=='SFX' and k=='钱币落桌' and not contains({'单枚钱币'}) and generated(o) and not o.get('连击') and sum(e[2].get('连击',1) for e in q if e[0]=='SFX')<16 and available('单枚钱币'):
                    q[j]=['SFX','单枚钱币',o]
                    o.pop('取样',None);o.pop('交替',None)
                    o.update(连击=2,间隔=.18,切片='原样',增益=-2,时长=.45,偏移=.04)
                    if find('放在桌|丢在桌|搁在桌|扔上柜'):o['锚']=find('放在桌|丢在桌|搁在桌|扔上柜')
            if amount>=75 and not contains(cloth):add('袖口轻擦',a,-.12,-10,-15)
        if amount>=65 and re.search('推开|走进|踏入|迈进',clean) and re.search('酒馆|木屋|客栈',clean) and not contains({'开门','门把转动','木轴吱呀'}) and opt.get('转场')=='进门' and not re.search('敞开|敞着|门开着|无门',p):
            add('木轴吱呀',find('推开|走进|踏入|迈进'),-.24,-14,-29,时长=.69)
        if amount>=75 and re.search('长桌|酒馆|餐厅',clean) and re.search('谈笑|围坐|落座',clean) and not contains({'椅子移动'}):
            add('椅子移动',find('谈笑|围坐|落座'),-.12,-14,49,遮挡='远景',时长=.8)
        if re.search('屋里|屋内|门内|门后',clean) and '脚步声' in clean:
            for b,k,o in q:
                if b=='SFX' and k.endswith('脚步') and generated(o) and '脚步' in o.get('锚',''):
                    o.setdefault('遮挡','隔墙')
                    if space and '急促' in clean and '远去' not in clean and re.search('院门|门外|门口|走近',p):o.setdefault('移动','走近')
                    if '急促' in clean:
                        o.update(增益=-3,间隔=.26,时长=.49)
                        if '一串' in clean and sum(e[2].get('连击',1) for e in q if e[0]=='SFX')<=14:
                            o['连击']=max(3,o.get('连击',1))
                            if find('急促'):o['锚']='急促'
            for b,k,o in q:
                if b=='SFX' and k in ('鸟鸣','暮虫短鸣') and generated(o):o['增益']=min(o.get('增益',0),-13)
    # Keep short-lived physical state by speaker, never by adjacent line alone.
    if life and amount>=40:
        if not role:
            ids={j for a,j in aliases.items() if a in p}
            actor=next(iter(ids)) if len(ids)==1 else 0
            if not actor and not ids and i+1<len(roles) and roles[i+1] and re.search('说道|喘着说|喊道|低声说|开口|气喘吁吁',clean):actor=roles[i+1]
            if actor:
                if re.search('平复|缓过气|气息平稳|喘匀|呼吸恢复|不再发抖',p):state.pop(actor,None)
                elif re.search('一路狂奔|一路跑进|飞奔而来|疾跑|气喘吁吁|上气不接下气|喘着粗气|跑得上气',clean):state[actor]=[i,2,'急促']
                elif re.search('冻得发抖|颤抖着|哽咽着|抽泣着',clean):state[actor]=[i,2,'颤抖']
                elif re.search('低声说|压低声音|放轻声音|轻声说',clean):state[actor]=[i,1,'轻声']
        elif role in state:
            start,left,kind=state[role]
            if i-start<=4 and left and not re.search('怒吼|大喊|平复|恢复正常',p) and '[angry]' not in t:
                if kind!='轻声' and not contains({'呼吸','吞咽'}) and not any(n.startswith('NSFW/') for b,n,o in q):
                    a=find(r'\w{1,6}')
                    add('呼吸' if kind=='急促' or left==1 else '吞咽',a,-.11,-11 if left==2 else -16,8 if role%2 else -8,时长=.61 if left==2 else .42)
                if kind=='轻声' and drama:control().setdefault('现场','私语')
                state[role][1]-=1
            else:state.pop(role,None)
    public=bool(re.search('酒馆|人群|街市|市集|集市|闹市|古镇|酒肆|客栈|广场|餐厅',bed+place+clean))
    if groups and not role and (public or pending):
        freeze=find('鸦雀无声|人群骤静|所有人都安静|全场寂静|谈笑声戛然而止|突然安静|枪声响起|一声枪响|轰然爆炸|拔剑|掀翻桌子')
        back=find('重新喧闹|恢复喧闹|交谈声又|重新谈笑|恢复了热闹|又热闹起来|继续谈笑')
        if freeze:
            pending='静场';pending_at=i
            if animals and amount>=70 and re.search('鸟群|鸽群|麻雀',clean) and re.search('惊飞|扑棱|飞散',clean):add('鸟群惊飞',freeze,.27,-10,42)
        elif back:pending='回暖';pending_at=i
        elif i-pending_at>2 or pending=='回暖' and i>pending_at:pending=''
        if pending:
            o=control()
            if '现场' not in o:
                o['现场']=pending if pending_at==i else ('余静' if pending=='静场' else '交谈')
                if freeze or back:o['节点']=freeze or back
        elif amount>=65 and re.search('叫卖|谈笑|人声鼎沸|讨价还价',clean):
            o=control()
            if '现场' not in o:
                o['现场']='交谈'
                at=find('叫卖|谈笑|人声鼎沸|讨价还价')
                if at:o['节点']=at
    if drama and ('[whisper]' in t or not role and find('压低声音|低声说|屏住呼吸')):
        control().setdefault('现场','私语')
    if drama and not role and not (mix or {}).get('现场'):
        a=find('终于明白|真相大白|原来如此|揭开面具|猛然醒悟|恍然大悟|胜负已分|城门轰然打开')
        if a:control().update(现场='揭晓',节点=a)
 if last_music is not None:last_music['_span']=round(span,1)

def point(opt,body,n,lead):
 a=opt.get('节点')
 return lead+int((n-lead)*body.index(a)/len(body)) if a and a in body else lead
def curve(opt,bus,at,x,n):
 if opt.get('焦点') and len(x)>1200:
    import numpy as np
    # The shortest ramp is 150 ms. Sample its control curve at 2.5 ms.
    grid=np.r_[x[::60],x[-1]]
    val=curve_sample(opt,bus,at,grid,n)
    return np.interp(x,grid,val[:,0]).astype('f')[:,None]
 return curve_sample(opt,bus,at,x,n)
def curve_sample(opt,bus,at,x,n):
 val=base_curve(opt,bus,at,x,n)
 if opt.get('焦点'):
    from cine_plan import curve as focus_curve
    val=val*focus_curve(opt,bus,at,x,n)
 return val
def base_curve(opt,bus,at,x,n):
 import numpy as np
 mode=opt.get('现场')
 if not mode:return 1.
 db={'静场':(-13,-7,-21),'余静':(-8,-4,-14),'私语':(-4.8,-3.4,-6),'交谈':(1.6,-1.,.8),'回暖':(2.,1.,1.),'揭晓':(-4,1.6,-5)}[mode][{'AMB':0,'BGM':1,'EXTRA':2}[bus]]
 if mode=='揭晓' and bus=='BGM':
    t=(x-at)/24000
    val=np.interp(t,[-1.55,-.32,.04,.72,2.25],[0,-5,-5,db,0])
 elif mode=='回暖':
    val=np.interp((x-at)/24000,[-.6,.95,2.9],[-6,db,0])
 else:
    a=.45 if mode=='静场' else .75
    width=1.7 if mode in ('静场','交谈') else 3.1
    rise=np.clip(((x-at)/24000+a*.42)/a,0,1)
    fall=np.clip((at+24000*(width+1.35)-x)/(24000*1.35),0,1)
    val=db*np.minimum(rise,fall)
 fade=np.minimum(np.clip(x/3600,0,1),np.clip((n-1-x)/5400,0,1))
 return (10**(val*fade/20))[:,None]




"""Foley in already segmented speech. Explicit cues win, never change text."""
import re
RULES={
'拍桌':r'拍案而起|(?:猛|怒|重重)?[拍砸捶擂击](?:了|在|着|向|下|一掌|一拳|了一下|得|面前的|身旁的|那张|木|长|书|石){0,4}(?:桌|案|茶几|柜台|扶手)|一掌.{0,5}(?:桌上|桌面|案上|案几)|桌子.{0,3}一拍',
'震袖':r'[猛怒用力一]*[拂甩挥振抖](?:了|开|起|动|着|长|衣|袍|一){0,3}袖|袖袍一[挥甩震拂]|霍然起身|猛然站起|猛地起身|猛地转身',
'衣料轻动':r'抬(?:起)?手|垂(?:下)?手|伸(?:出)?手|放下手|挽起|卷起衣|拉紧|掀起|裹紧|捋了|撩起|扯了扯|侧过身|欠身|躬身|俯身|起身|坐下|弯腰|抱拳|行礼|整了整|拢了拢|收回手|抬起胳膊|衣角.{0,3}轻|袖口|披上|脱下外套',
'转身':r'转过身|转身|回过身|转身离去','甲片轻响':r'甲片.{0,6}(?:响|碰|动)|铠甲摩擦|披甲起身',
'木轴吱呀':r'水井绞盘|木轴吱呀|辘轳|吱呀|门轴.{0,3}响','劈柴':r'劈(?:开|着|松|木|干|了){0,3}柴|砍柴|劈木头',
'开门':r'推开.{0,5}门|拉开.{0,4}门|门被推开|推门而入|开了门','关门':r'关上.{0,4}门|摔门|门砰地关上|合上房门',
'脚步':r'走到|走向|踏上|踏进|迈开|上前两步|后退.{0,2}步|退了.{0,2}步|脚步声|朝.{1,5}走去',
'奔跑':r'飞奔|狂奔|拔腿就跑|跑过去|跑了过来','椅子移动':r'拉开.{0,3}椅|推开.{0,3}椅|挪动.{0,3}凳|搬来.{0,3}椅',
'杯子落桌':r'放下.{0,4}[盏杯]|[杯盏].{0,4}放在桌|搁下.{0,3}杯','喝水':r'啜了|喝了.{0,2}口|抿了.{0,2}口','倒水':r'倒了.{0,3}[水茶酒]|斟满|倒茶',
'翻书':r'翻开|翻到下一页|翻了.{0,3}页','撕纸':r'撕开.{0,3}[信纸]|撕碎.{0,3}[信纸]','拔刀':r'拔出.{0,3}[剑刀]|拔剑|拔刀|长剑出鞘','收刀':r'还剑入鞘|收刀|剑归鞘',
'锁扣':r'拉开门闩|落锁|开锁|拔下门栓','拍肩':r'拍了拍.{0,5}肩','吞咽':r'咽了.{0,3}口水|吞了吞','水花':r'跃入水|跳进水|沉入齐胸深|水花四溅|蹚水','落地':r'双脚落地|跳下马|稳稳落地'}
ARMOR=r'甲胄|盔甲|披甲|铠甲|甲片|甲士|铁甲|重甲'
def enrich(out,parts,spoken,policy,allow=True):
    mode,*flags=policy
    if mode==0:return out
    life,groups=(flags[1],flags[2]) if mode==4 else (mode>=2,mode>=2)
    last=-100;street=-500;pos=0;bed='';armored=set();busy_until=-1
    for i,(p,line) in enumerate(zip(parts,spoken)):
        seq=out.setdefault(str(i),[])
        head=re.match(r'<\|speaker:(\d+)\|>',line)
        who=head[1] if head else '0';nar=who=='0'
        opt=next((t[2] for t in seq if t[0]=='MIX'),{})
        bed=next((t[1] for t in seq if t[0]=='AMB'),bed)
        pos+=len(p)
        if any(b=='EXTRA' for b,k,o in seq):street=pos
        if opt.get('情势')=='警觉':busy_until=i+2
        if opt.get('静默') or opt.get('动作')=='关闭' or re.search('鸦雀无声|悄无声息|一动不动|纹丝不动',p):continue
        used={k for b,k,o in seq if b=='SFX'}
        before=parts[i-1][-26:] if i else ''
        if not nar and i>0 and spoken[i-1].startswith('<|speaker:0|>') and re.search(ARMOR,before) and not re.search('卸甲|脱下|放下盔甲',before):armored.add(who)
        if not nar and re.search('卸甲|脱下.{0,3}甲',before):armored.discard(who)
        metal=who in armored or nar and re.search(ARMOR,p)
        movement={'衣料摩擦','衣料轻动','震袖','甲片轻响','转身'}
        def add(k,db,anchor='',dt=.02,pan='-18'):
            if k in used or len(used)>=5 or k in movement and movement&used:return False
            if k=='石板脚步' and any('脚步' in h or h=='奔跑' for h in used):return False
            if k=='脚步' and any('脚步' in h or h=='奔跑' for h in used):return False
            o={'增益':db,'声像':pan,'偏移':dt}
            if anchor and p.count(anchor)==1:o['锚']=anchor
            o['_detail']='explicit' if anchor else 'life'
            seq.append(['SFX',k,o]);used.add(k)
            return True
        if nar:
            matches=[]
            for k,rx in RULES.items():
                for m in re.finditer(rx,p):
                    left=re.split('[，。！？；]',p[:m.start()])[-1]
                    if re.search('还没|没有|并未|不曾|不敢|没能|尚未|差点|正要|想要|想起|准备|试图|仿佛|若是|如果|打算|别再|不要|并不|未曾|不能|不许|似乎|听不见|梦见|想象|只要',left[-12:]):continue
                    matches.append((m.start(),k,m));break
            if any(k=='拍桌' for _,k,_ in matches):
                seq[:]=[e for e in seq if not (e[0]=='SFX' and e[1] in ('拍手','敲击') and isinstance(e[2],dict) and re.search('拍|案|桌',e[2].get('锚','')))]
            count=0
            for at,k,m in sorted(matches,key=lambda h:(h[1] not in ('拍桌','震袖','甲片轻响'),h[0])):
                if count>=(1 if mode==1 else 4 if mode==3 else 3):break

                z=m[0]
                if p.count(z)!=1:z=re.split(r'[^\w]',p[at:at+10])[0]
                if not z or p.count(z)!=1:continue
                if add(k,-2 if k=='拍桌' else -4 if k in ('震袖','劈柴','木轴吱呀') else -6,z,-.055,'22' if at%2 else '-24'):
                    count+=1
                    if k in movement:last=pos
            busy=re.search('集市|闹市|街市|市集|摊贩|小贩|商贩|叫卖|熙熙攘攘|行人如织|人来人往|车水马龙|讨价还价|店铺林立|人声鼎沸|沿街商铺|热闹的街|繁华.{0,4}街|早市|夜市',p) or bed in ('中世纪闹市','街市','中世纪马车街','中世纪铁匠街') and re.search('街道|街巷|大街|长街',p)
            if busy and not re.search('冷清|空荡|无人|死寂|离开|远离|散尽|空无|寂静|安静|回忆|听说|夜深|屠杀|战场|战斗|追杀|想起|仿佛|躲藏|杀气|没有|空旷|潜行',p) and i>busy_until:
                if life and bed in ('','停','林间鸟鸣','微风','人群') and re.search('早市|市集|集市|闹市|摊贩|小贩|叫卖|商贩|街市|车水马龙|人来人往',p):
                    if not any(e[0]=='AMB' for e in seq):
                        seq.append(['AMB','街市',{'增益':-3,'淡化':1.6}]);bed='街市'
                    elif bed=='林间鸟鸣':
                        seq[:]=[e for e in seq if e[0]!='AMB']+[['AMB','街市',{'增益':-3,'淡化':1.6}]]
                        bed='街市';add('鸟鸣',-10,dt=1.,pan='-52')
                if life and len(p)>=12:
                    add('石板脚步' if '石板' in p or bed.startswith('中世纪') else '脚步',-9,dt=1.5,pan='55>-48')
                    if '马车' in p:add('马车驶过',-10,dt=2.4,pan='-68>62')
                if groups and allow and pos-street>=230 and len(p)>=18 and not any(e[0]=='EXTRA' for j in range(i,min(i+3,len(parts))) for e in out.get(str(j),[])):
                    pair=(('刚出炉的，趁热尝尝！','给我包两个。') if re.search('面包|烤饼|包子|烧饼',p) else ('让一让，借个道！','慢点儿，别挤。') if re.search('拥挤|穿行|挤|马车|人来人往',p) else ('这边还有新货！','挑两件看看。') if re.search('摊|商贩|店铺|叫卖',p) else ('慢点儿，等等我！','快跟上呀。'))
                    for j,(num,body) in enumerate(zip(('70','66'),pair)):
                        seq.append(['EXTRA',num,dict(台词=body,距离='中',轨迹='经过',声像=str(43+j*19),**({'间隔':.2} if j else {'偏移':.18}))])
                    street=pos
    return {k:q for k,q in sorted(out.items(),key=lambda z:int(z[0])) if q}


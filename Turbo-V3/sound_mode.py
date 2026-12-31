"""TXT import/export and deterministic radio-drama detail pass."""
import re
from cinema import MODES
DEFAULT=(3,)
DENSITY=100
def header(policy,amount):
    flags='|选项='+''.join(str(int(n)) for n in policy[1:]) if policy[0]==4 else ''
    return f'[听笺:{MODES[policy[0]]}|拟音={amount}%{flags}]'

def unpack(text):
    text=text.lstrip('\ufeff')
    rows=text.splitlines(True)
    first=next((i for i,s in enumerate(rows) if s.strip()),len(rows))
    cfg=DEFAULT;density=DENSITY
    prefix=r'^\s*\[\s*听笺\s*[:：]'
    for i,row in enumerate(rows):
        if not re.match(prefix,row):continue
        if i!=first:raise ValueError('听笺设置只能在首个非空行出现一次。')
        raw=re.sub(prefix,'',row.strip()).strip()
        if not raw.endswith(']'):raise ValueError('听笺设置缺少右括号 ]')
        values={}
        for item in raw[:-1].split('|'):
            key,eq,value=item.strip().partition('=')
            if not eq:key,value='模式',key
            key=key.strip().replace('拟音细节','拟音').replace('拟音密度','拟音')
            if key not in ('模式','拟音','选项') or key in values:raise ValueError('听笺设置有重复或未知字段，请用 '+header(DEFAULT,DENSITY))
            values[key]=value.strip()
        name=values.get('模式','广播剧')
        if name not in MODES:raise ValueError('未知模式，请使用 '+ '、'.join(MODES))
        cfg=(MODES.index(name),)
        if cfg==(4,):
            bits=values.pop('选项','')
            if not re.fullmatch('[01]{5}',bits):raise ValueError('自定义模式需要五位选项，如 10111')
            cfg+=tuple(map(int,bits))
        if '选项' in values:raise ValueError('只有自定义模式支持选项。')
        n=re.sub('[％%]$','',values.get('拟音','100'))
        if not re.fullmatch('[0-9]{1,3}',n) or int(n)>100:raise ValueError('拟音细节必须是 0 至 100 的整数。')
        density=int(n);text=''.join(rows[i+1:])
    if not text.strip():raise ValueError('听笺设置之后缺少正文。')
    return text,cfg,density

# threshold, trigger, asset, gain, direction, depth, offset, duration
RULES=[
 (42,'锁链绷紧|收紧锁链','锁链收紧',-10,'-40>22','中景',.07,1.25),
 (64,'链坠轻晃|项链晃动|细链轻响|手链轻晃','细链轻响',-13,'18','前景',.04,.8),
 (46,'剑阵.{0,3}(?:升起|展开|落下)|剑鸣四起|万剑齐发|千百道剑光','剑阵',-12,'-58>48','后景',.16,2.5),
 (75,'剑光绕过|剑气掠过|剑光擦过|剑芒掠过|剑光疾射','剑气',-10,'60>-54','中景',-.07,1.1),
 (70,'(?:水珠|冰针|飞刀|银针|暗器)破空|飞针射出','暗器飞出',-12,'-37>31','中景',-.05,.64),
 (60,'山石震颤|地面震颤|大地颤动|石壁震动|楼阁震颤','震地余波',-13,'-32','后景',.12,1.8),
 (88,'碎石滚落|砂砾簌簌|瓦砾落下|石屑飞溅','碎石滚落',-12,'38','中景',.12,1.05),
 (52,'水珠被.{0,5}劈碎|水珠溅落|水从.{0,5}滴落|水滴落在|第二滴水','水滴',-10,'18','前景',.1,.65),
 (58,'(?:江水|海水|河水)开始倒流|潮水退去|巨浪吞没|浪头拍岸|水面翻涌','水浪',-12,'-48>35','后景',.08,1.85),
 (74,'化作.{0,5}雨|细雨落下|涟漪荡开|划过水面|水面漾开','水波轻漾',-14,'32','后景',.24,1.45),
 (58,'握紧剑柄|双手握剑|攥紧刀柄|五指扣紧剑柄','握紧剑柄',-10,'-12','前景',-.09,.51),
 (68,'纵身跃下|飞身越过|从高处坠下|翻身跃下','高空坠风',-13,'24>-30','中景',.1,1.25),
 (57,'刀锋掠过|挥刀劈下|拔刀横扫|反手一刀','刀锋破空',-10,'40>-34','中景',-.1,.68),
 (62,'门把手转动|拧动门把|转动门把','门把转动',-10,'25','前景',-.06,.68),
 (78,'推开椅子|拉开凳子|挪开椅子|椅脚擦过','椅子移动',-11,'-30','中景',.08,.88),
 (65,'搁下茶盏|放下茶碗|茶盏落在|茶杯放回','茶杯轻放',-10,'14','前景',.07,.6),
 (80,'邻桌碰杯|酒杯相碰|举杯相碰|碰了碰杯','酒杯轻碰',-13,'48','中景',.1,.82),
 (65,'门闩落下|抽开门闩|拉开门栓','门闩滑动',-10,'-24','中景',.03,.7),
 (84,'恍然大悟|顿时明白|终于想通|猛地醒悟','心理·顿悟',-17,'0','中景',-.18,1.2),
 (92,'心头一沉|心猛地一沉|如坠冰窟|脸色骤变','心理·低频坠落',-16,'0','中景',-.14,1.05)]
RULES=[(a,re.compile(rx),*r) for a,rx,*r in RULES]
CLOTH={'衣料摩擦','衣料轻动','衣袍摆动','袖口轻擦','布衣摩擦','甲片轻响','震袖'}
def layer(out,parts,spoken,ids,actors,amount,available,blocked):
    if amount<40:return
    last={};tick=0
    for i,(p,t,sid) in enumerate(zip(parts,spoken,ids)):
        tick+=len(p)
        q=out.setdefault(str(i),[])
        mix=next((o for b,k,o in q if b=='MIX'),{})
        if (mix.get('静默') or mix.get('动作')=='关闭' or mix.get('距离') in ('心声','隔门')
            or any(b=='VOICE' or k.startswith('NSFW/') for b,k,o in q) or re.search(blocked,t) or '[whisper]' in t):continue
        used={k for b,k,o in q if b=='SFX'}
        count=sum(o.get('连击',1) for b,k,o in q if b=='SFX')
        limit=min(16-count,1+int(amount>=85 and len(p)>=16)+int(amount==100 and len(p)>=36))
        times=[p.find(o.get('锚',''))*.21+o.get('偏移',0) for b,k,o in q if b=='SFX']
        def put(key,anchor,db,side,depth,delay,dur,reason):
            nonlocal limit
            pos=p.find(anchor)*.21+delay
            family='衣甲' if key in CLOTH else '心理' if key.startswith('心理') else key
            if (limit<1 or key in used or (anchor and p.count(anchor)!=1) or
                family=='衣甲' and used&CLOTH or family=='心理' and any(k.startswith('心理') for k in used)
                or tick-last.get(family,-500)<{'心理':210,'衣甲':45}.get(family,48)
                or any(abs(u-pos)<.36 for u in times) or not available(key)):return
            opts={'增益':db,'声像':side,'景别':depth,'偏移':delay,'时长':dur,'_f6':'广播剧·'+reason}
            if anchor:opts['锚']=anchor
            if key in CLOTH:opts['切片']='单次'
            q.append(['SFX',key,opts]);used.add(key);times.append(pos);limit-=1;last[family]=tick
        wear,pan=actors[i]
        if sid:
            if amount<75 or len(p)<4 or any(b=='EXTRA' for b,k,o in q):continue
            prev=parts[i-1] if i and not ids[i-1] else ''
            if re.search(blocked+'|传音|低语|耳语|心想|喃喃',prev):continue
            emph=re.search('喝道|厉声|失声|怒道|吼道',prev[-14:]) or re.match('什么[？?!！]|你疯了|站住|住手|放肆',p)
            if emph or re.search('摇了摇头|抬起头|回过头|侧过身|起身|俯下身',prev[-16:]):
                if i and any(b=='SFX' and k in CLOTH for b,k,o in out.get(str(i-1),[])):continue
                put('甲片轻响' if wear=='甲' else '震袖' if emph else '衣料轻动','',-12 if emph else -15,pan,'前景',.04,.55,'对白动作')
            continue
        for clause in re.finditer('[^，。；！？：]+',p):
            c=clause[0]
            if re.search(r'没|未|不曾|并非|并不|不再|不肯|不愿|从不|尚无|不是|并无|拒绝|哪怕|似是|不让|不去|不会|仿佛|犹如|好像|宛如|似乎|如果|假如|打算|准备|将要|正要|想起|梦见|想象|听说|险些|差点|禁止|别再|不要|不能|不敢|不许|无声|似的|传说',c):continue
            for level,rx,k,db,side,depth,delay,dur in RULES:
                if level<=amount and (m:=rx.search(c)):
                    put(k,m[0],db,side,depth,delay,dur,'叙事')
            if amount>=72 and (m:=re.search('抹去|回头望|侧耳|转过脸|探出身|俯下身|猛地回头|伸手去拦|俯身抱起|抬起头|缩回手|转身望去|听罢点头|闻言转身',c)):
                put('甲片轻响' if wear=='甲' else '衣袍摆动' if wear=='袍' else '袖口轻擦',m[0],-12,pan,'前景',-.06,.55,'人物反应')
            if limit<=0:break


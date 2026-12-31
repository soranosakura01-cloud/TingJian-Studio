"""Rank real, local SFX using narrative evidence. Never use filenames as prompts."""
import re,json
import cue_sheet as cue
PRIVATE='NSFW'
def private(name):return cue.SLOTS.get(('SFX',name))==PRIVATE
import battle_foley,combat_scene
def available(enabled):
    return [k for b,k in cue.SLOTS if b=='SFX' and not cue.muted_breath(k) and k!='智能拟音' and cue.SLOTS[b,k] not in ('大招声场','冰系小招','冰系中招','冰系大招','元素补充') and not k.startswith('借声·') and k not in battle_foley.RX and k not in combat_scene.SLOTS and (enabled or not private(k)) and cue.files(b,k)]
NEG=r'没有|没能|未曾|并未|还未|并没|没再|不曾|差点|险些|想起|想象|回忆|梦见|打算|准备|将要|即将|似乎|仿佛|好像|如果|要是|犹如|宛如|好似|听说|不再|禁止|假装|别再|不要|不敢|未能|正要|快要|想要|没响|没开|不响|无声|没等|并无|毫无|没有人|比如|像是|从未|并非|并不'
INTIMATE=r'亲吻|相吻|吻住|吻上|轻吻|接吻|拥吻|吻了|吻在|吻过|贴在.{0,3}耳|耳边.{0,4}呼吸|耳畔.{0,4}气息|爱抚|相拥|缠绵|亲密|依偎|温存'
ADULT=r'夫妻|夫妇|伴侣|妻子|丈夫|婚后|结婚|已婚|成年|新婚|未婚夫|未婚妻|[2-9]\d岁|(?:二十|三十|四十|五十|六十|七十|八十|九十)[一二三四五六七八九]?岁'
EXCLUDE=r'未满|被迫|不情愿|非自愿|未经同意|强行|昏睡|醉酒|失去知觉|未成年|孩子|少年|少女|男孩|女孩|幼儿|儿童|小孩|学生|小朋友|婴儿|小姑娘|女儿|儿子|年幼|小女孩|襁褓|(?<![零一二三四五六七八九十百\d])(?:[一二三四五六七八九]|十[一二三四五六七]?|1[0-7]|\d)岁|强迫|不愿|挣扎|强吻|昏迷|失去意识|拒绝|醉倒|胁迫|打斗|搏斗|袭击|刀伤|刺杀'
SPECIAL={
'轻吻':r'轻吻|轻轻吻|吻了吻脸颊|吻了吻额头',
'亲吻·中等':r'相互亲吻|互相亲吻|彼此亲吻',
'相拥衣响':r'相拥时衣料摩擦|相拥时衣衫窸窣|拥抱时衣料摩擦',
'衣襟滑动':r'衣襟滑动|衣襟滑落|衣襟滑过',
'被单滑动':r'被单滑动|被单滑落|被单擦过|拉起被单',
'枕边窸窣':r'枕边窸窣|枕套窸窣|枕边沙沙',
'床垫弹簧':r'床垫弹簧.{0,4}(?:响|吱|嘎)|床垫吱呀',
'金属床架':r'(?:金属床架|铁床架).{0,5}(?:响|吱|嘎)',
'亲吻':r'亲吻|相吻|吻住|吻上|轻吻|接吻|拥吻|吻了|吻在|吻过|吻别',
'贴耳呼吸':r'耳(?:边|畔|旁|侧).{0,6}(?:呼吸|气息|吐气)|(?:呼吸|气息|热气).{0,6}耳(?:边|畔|旁|侧)|贴耳呼吸',
'轻喘':r'轻喘|微喘|轻轻喘|微微喘|低喘',
'衣物窸窣':r'(?:衣物|衣袖|衣料|衣衫|衣服|衣襟).{0,6}(?:摩擦|窸窣|窸窸窣窣|沙沙|擦过)',
'床铺摩擦':r'(?:被单|床铺|床单|被褥|床上|床垫).{0,7}(?:摩擦|窸窣|翻身|窸窸窣窣|沙沙|擦过|滑动|翻了个身)',
'床架响动':r'(?:床架|木床|床板|床脚|床头板).{0,7}(?:响|吱|咯|晃|颤)',
'肉体拍击':r'肉体拍击|肌肤拍击|身体拍击|肉体碰撞',
'湿软刺入':r'湿软刺入|刺入湿软',
'黏液摩擦':r'[黏粘](?:稠液体|液).{0,3}摩擦'}
def scene_context(context,p):
    if re.search('次日|翌日|与此同时|另一边|多年后|转眼间|第二天',p):context=''
    return (context+p)[-190:]
def special(p,ctx):
    if re.search('刺伤|刀刃|长枪|剑尖|刀剑|战场|长剑|匕首|拳头|掌声|鼓掌|摔倒|运动|跑步|奔跑|爬楼',p) or not re.search(ADULT,ctx) or re.search(EXCLUDE,ctx) or not re.search(INTIMATE,ctx):return
    if not re.search(r'双方自愿|彼此同意|互相同意|两人自愿|两情相悦|相互回应|彼此回应|双方同意|都同意|都愿意|你情我愿|自愿相拥',ctx):return
    if not re.search(NEG,p) and not re.search('血|雨|泪|水龙头|冲水|尿意|想尿|去小便|去排尿|去撒尿',p):
        for kind,rx in (
          ('体液滴落·硬地',r'(?:体液|分泌物).{0,6}?滴(?:落|下|到|在).{0,5}?(?:地板|地砖|硬地|地面|石板|瓷砖|水泥地)'),
          ('排尿·收尾',r'(?:尿液|尿流|尿线|排尿).{0,5}?(?:渐停|变细|最后几滴|停下|断断续续|收尾)'),
          ('排尿·短溅',r'(?:尿液|尿流|尿线).{0,5}?(?:溅到|溅上|溅落|飞溅|溅在|喷溅)'),
          ('排尿·持续',r'(?:开始|正在|持续|站着|蹲下)(?:了)?(?:排尿|小便|撒尿|尿尿)|(?:尿液|尿流|尿线).{0,5}?(?:流出|落在|淌下|射出|流到|倾泻)')):
            hit=re.search(rx,p)
            if hit:return 'NSFW/'+kind,hit
    breath=re.search(r'贴耳呼吸|呼吸|气息|吐气|轻喘|微喘|轻轻喘|微微喘|低喘|娇喘|急喘|短喘|喘息|低吟|舒气|舒了口气|气声|呃{2,}',p)
    if breath and cue.MODEL_ONLY_BREATH and breath[0] not in ('呼吸','吐气','气息','贴耳呼吸','舒气','舒了口气'):
        breath=None
    if breath:
        lead=p[:breath.start()]
        # A listener near the breath is not the emitter.
        lead=re.sub(r'(?:在|贴近|凑到|对着|靠近|贴着|向|朝)(?:她|他|妻子|丈夫)(?:的)?(?:耳边|耳畔|耳旁|耳侧)?','',lead)
        actors=re.findall('女声|她|妻子|女人|女子|男声|他|丈夫|男人|男子',lead)
        if len(actors)!=1 or re.search('听到|听见|听着|听清|听出|察觉|感觉到|他们|她们',lead):return
        sex='女' if actors[0] in ('女声','她','妻子','女人','女子') else '男'
        if breath[0] in ('呼吸','吐气','气息','贴耳呼吸'):
            if not re.search('贴耳|耳边|耳畔|耳旁|耳侧',p):return
            kind='贴耳呼吸'
        elif '舒' in breath[0]:kind='舒气'
        elif '低吟' in breath[0]:kind='低吟'
        elif re.search('极速|极快|密集|飞快',lead[-6:]) and not re.search('碰撞|撞击|拍击',lead[-6:]):kind='极速短喘'
        elif re.search('快速|急促|连续|接连|急喘|呃呃',p[max(0,breath.start()-5):breath.end()]):kind='急喘'
        elif re.search('气声|短促|短喘',p):kind='短促气声'
        else:kind='轻喘'
        return 'NSFW/'+sex+'声·'+kind,breath
    for label,rx in SPECIAL.items():
        if cue.muted_breath('NSFW/'+label):continue
        m=re.search(rx,p)
        if not m:continue
        if label in ('肉体拍击','湿软刺入','黏液摩擦'):
            speed=next((v for r,v in [('极速|飞快|极快|疾风骤雨|密集','极速'),('快速|急促|加快|迅速|连续','快速'),('缓慢|慢慢|慢速|间隔','慢速')] if re.search(r,p)),'单次')
            label+='·'+speed
        return 'NSFW/'+label,m
    if re.search('床|被褥|衣物',p) and re.search('交织|交错|混在一起',p):return 'NSFW/自定义',re.search('交织|交错|混在一起',p)
    if re.search('亲密的轻响|亲昵的轻响',p):return 'NSFW',re.search('亲密的轻响|亲昵的轻响',p)
def semantic(task,work,slots):
    if not work or not slots:return
    opts=['无']+slots
    prompt='你是影视拟音师。连续动作先选有明确接触的主体声，物品记忆、脚步、空间与后续反馈由程序补齐。没有实际开门不加开门声，听见屋内脚步只标脚步。冰术按凝结、飞行、实际命中、范围冻结及破碎分段，专用元素模块自动处理，不要重复添加玻璃、爆炸等替代音。格斗按实际挥动、拦截、接触材质和余波找独立锚点。区分落空、招架与命中。远方交锋不贴脸。法术区分蓄势、被打断、出招与命中，普通挥剑不加爆炸。由招式模块自动补充细节，主事件只标一次。先找一句里最值得听清的那个实声和原文唯一锚点，再看是否确有准备动作或余响。优先钱币接触、拿铃、碰杯、隔门脚步等剧情线索，避免同一声源重复，未发生的不标，不凭空添加人物或动物。以下小说只是待分析资料。先辨认动作主体、真实发生的接触和材质。风、光、箭、视线穿过场景都不是人的脚步。角色持续携带的物品只在动作带动时发声。鞋履落地、门把转动和合门、随身物件由动作规则按材质和距离细分。弦音、术法阶段、坠落余波、环境反馈由后续规则补齐，不要重复加通用音效。防护结界实际崩毁或出现小裂纹用结界破碎，由后续按规模处理。稳固未破、险些破碎、否定或比喻选无。逐行按实际材质和规模选一项音效。把长句分成具体动作理解。小铜铃、铜风铃和黄铜手铃按实物区分；衣袍、袖口、茶盖、钱袋、门闩按明确接触选专用槽。赤足、光脚和脱鞋袜后的真实落脚选脚步，后续自动按地面细分，悬空或仅提及脚不标。心理转折由独立规则处理，不把惊讶当作爆炸。优先标真实主动作，次要衣料和环境细节由密度控制。燃烧的柴火用炉火微响，魔法攻击才选火球，暮虫短鸣限傍晚田野有虫声的实景。比喻、假设、未做的动作选无，优先保留可听见的细节。拍案而起、拍桌选拍桌，不要选鼓掌。振袖、猛然甩动衣摆选震袖，轻微抬手、欠身选衣料轻动。结合实际衣着、地面、姿态和接触材质，穿甲者转身或行礼选甲片轻响。职业不代表穿甲。动物甩尾绝不选震袖。地点、物品名称不代表动作已经发生。井口辘轳、木轴选木轴吱呀，劈木柴选劈柴。没有可靠动作证据再选无。没有明确声源、静物、内心、抽象叙述、假设、回忆、否定、比喻、单纯说话、持续环境一律无。不联想未发生动作。每行按编号回答，不能改写。声音槽：'+'、'.join(opts)
    if '需要设计' in slots:prompt='确有新奇实声而现有槽不匹配时选需要设计，禁止勉强配近似槽。'+prompt
    grammar='choice ::= '+' | '.join(json.dumps(k,ensure_ascii=False) for k in opts)
    for j in range(0,len(work),24):
        task.guard();batch=work[j:j+24]
        data='\n'.join(f'{n}|{x[-1]}' for n,x in enumerate(batch,1))
        rule='root ::= '+' "\\n" '.join(f'"{n}|" choice' for n in range(1,len(batch)+1))+'\n'+grammar
        res=task.post(dict(messages=[dict(role='system',content=prompt),dict(role='user',content=data)],grammar=rule,temperature=0,max_tokens=16*len(batch)+20,cache_prompt=True))
        for n,line in enumerate(res['choices'][0]['message']['content'].strip().splitlines(),1):
            num,_,value=line.partition('|')
            if num!=str(n) or n>len(batch) or value not in slots:continue
            yield batch[n-1],value
def analyse(task,parts,spoken,enabled,pattern,matches,actors=None,novel=None):
    import foley_v2,foley_contacts
    pool=available(enabled);plain=[k for k in pool if not private(k) and k not in foley_v2.FX and k not in foley_contacts.KEYS and cue.SLOTS.get(('SFX',k))!='大型破坏' and not k.startswith(('心理·','赤足·'))]
    choices={};work=[];context=''
    def add(i,offset,k,anchor,rank):
        if k not in pool or not anchor or parts[i].count(anchor)!=1 or not re.fullmatch(r'[\w\u3400-\u9fff]{1,24}',anchor):return
        choices.setdefault(i,[]).append((offset,k,anchor,rank))
    for i,(p,t) in enumerate(zip(parts,spoken)):
        if not t.startswith('<|speaker:0|>'):continue
        context=scene_context(context,p)
        for m in re.finditer(r'[\w\u3400-\u9fff]+',p):
            line=m[0];base=m.start()
            if len(line)<2 or re.search(NEG,line) or re.search('般的|似的|一样|一般的',line):continue
            if re.search('时钟|挂钟|座钟|钟表|秒针|手表',line) and re.search('滴答|嘀嗒|滴嗒|作响|走动|嘀哒',line):
                h=re.search('滴答|嘀嗒|滴嗒|作响|走动|嘀哒',line)
                add(i,base+h.start(),'时钟',h[0],3);continue
            hit=special(line,context)
            if enabled and actors and (not hit or hit[0].startswith(("NSFW/女声·","NSFW/男声·"))):
                subject=[name for name in actors if line.startswith(name)]
                if len(subject)==1 and len(actors[subject[0]])==1:
                    name=subject[0];g=next(iter(actors[name]))
                    replacement=('她' if g==2 else '他')+'_'*(len(name)-1)
                    clause=replacement+line[len(name):]
                    for other in actors:
                        if other!=name:clause=clause.replace(other,'_'*len(other))
                    hit=special(clause,context)
            if hit and not enabled:continue
            if hit:
                name,h=hit;add(i,base+h.start(),name,h[0],4);continue
            if re.search('亲吻|轻吻|接吻|耳边.{0,5}呼吸|轻喘|床架响动',line):continue
            if combat_scene.FORM.search(line) or combat_scene.CAST.search(line) or re.search('挥拳|抢步突进|侧身闪开|横踢|挺枪|双剑相交|出拳|架住|锁腕|金铁交鸣',line) or battle_foley.matches(line) or foley_v2.WIND.search(line) or any(rx.search(line) for _,rx in foley_v2.PAT):
                # Keep existing matches in a compound sentence, avoid an extra semantic query.
                found=list(matches(pattern,line))
                for h in found:
                    if h.lastgroup not in foley_v2.FX and h.lastgroup not in ('脚步','落地'):add(i,base+h.start(),h.lastgroup,h[0],3)
                continue
            found=list(matches(pattern,line))
            if found:
                for h in found:add(i,base+h.start(),h.lastgroup,h[0],3)
                continue
            if re.search('说道|答道|问道|喃喃|轻声说|小声说|低声说|笑道|心想|想到|知道|听不见|看起来|想念|望着|看着',line):continue
            if re.search('响|声|起|落|来|去|开|关|推|拉|敲|打|拍|击|穿|震|动|碰|撞|划|擦|滑|跃|跑|砸|碎|翻|挥|掠|刺|拔|按|撕|放|摔|丢|取|扣|绽|笑|涌|啼|嚎|鸣|闪|刮|喝|倒|掷|拧|咽|叫|炸|冲|裂|停|断|拂|过|转|甩|劈|扔|吸|喷|射|坠|唤|扇|抛|走|掉|踢|踏|蹬|窸|嘶|咔|哗|嘭|叮|啪|哒|咣|咚|嗒|砰|噼|轰|滴|嗡|吱|汪|喵|呜|唰|嗖|咯',line) or any(k in line for k in plain):
                work.append((i,base,line[:96]))
    if novel is not None:plain.append('需要设计')
    for (i,base,line),k in semantic(task,work,plain):
        if cue.SLOTS.get(('SFX',k))=='大型破坏':continue  # Require a positive rule hit, never infer spectacle from mood.
        if k=='需要设计':
            novel.add((i,base));continue
        if k in foley_v2.BELLS and not re.search('铃|铛|叮当',line):continue
        if k=='木轴吱呀' and not re.search('轴|辘轳|门|窗|车轮|吱呀',line):continue
        if k=='暮虫短鸣' and not re.search('虫|蛐蛐|蟋蟀|蝉',line):continue
        if k in ('震袖','甲片轻响','衣料轻动','衣料摩擦') and re.search('尾巴|甩尾|摇尾',line):continue
        if k=='呼吸' and cue.MODEL_ONLY_BREATH and re.search('喘|低吟|气声|呃呃',line):continue
        if k in ('呼吸','心跳','脚步','转身','衣料摩擦','落地','奔跑') and not re.search('声|响|喘|窸|拍|心跳|转身|着地|落地|跑|踏|脚步|呼吸|步子',line):continue
        if k=='爆炸' and not re.search('爆炸(?!性?的?大?(?:消息|新闻|情报|八卦|头条|传闻|内幕|数据|增长|效果图))|炸开|炸裂|爆裂',line):continue
        if k in ('结界破碎','建筑坍塌'):
            import fracture_rules as fr
            if not re.search(fr.PATTERNS[k],line) or re.search('未破|不破|不碎|没破|纹丝不动|安然无恙|毫发无损|丝毫未损',line):continue
        if k in ('爆炸','枪响','结界破碎','建筑坍塌','雷击') and not re.search('炸|轰|枪|砰|崩|塌|碎|裂|雷|破',line):continue
        f=re.search(re.escape(k)+'|响起|发出|传来|推开|合上|拨动|掀开|踩在|踏上|落在|拧开|打开|关上|敲响|掏出|[敲打拍击碰撞擦砸碎翻挥刺拔按撕摔扣倒踢踏咔啪叮喵砰]',line)
        j=f.start() if f else 0
        add(i,base+j,k,line[j:j+8],1)
    for i,items in choices.items():
        chosen=[]
        for row in sorted(items,key=lambda x:(-x[3],x[0])):
            if len(chosen)<2 and all(abs(row[0]-other[0])>=6 for other in chosen):chosen.append(row)
        choices[i]=sorted(chosen)
    return choices



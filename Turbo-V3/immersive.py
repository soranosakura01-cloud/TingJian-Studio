"""Narrative stage pass and book-local leitmotif selection. No voice synthesis."""
from pathlib import Path
import hashlib,re,json,os,uuid
PERSPECTIVES=('客观','回忆','传音','震后','水下','凝神','抽离')
MOVES=('固定','走近','远离','经过','环绕','升起','坠落')
def listen(opt,p):
 a=opt.get('听锚')
 if a and p.count(a)!=1:raise ValueError('听锚必须在本句唯一出现：'+a)
 if a:opt['_listen_pos']=p.index(a)/max(1,len(p))
def review(block,row):
    mode,moment=row
    for name,rx in [('传音','神识传音|心中响起|直接传入脑海'),('水下','潜入水中|沉进水里|没入水中'),('震后','轰然爆裂|结界碎裂|震耳欲聋'),('抽离','意识模糊|眼前一黑'),('回忆','想起|那年|当年|总爱偷偷|记忆深处'),('凝神','凝神|侧耳|屏住呼吸|攥在手心')]:
        if re.search(rx,block):mode=name;break
    else:mode='客观'
    for name,rx in [('重逢','好久不见|终于回来了|久别重逢'),('告别','永别|最后一眼|保重|临别'),('登场','降临|现身|从黑暗中走出|踏下长阶'),('决意','决不|绝不|发誓|我一定|一条命也不借')]:
        if re.search(rx,block):moment=name;break
    else:moment='平常'
    return [mode,moment]
def remembered(root,book,role,slot=None):
 if not slot:return None
 code=hashlib.sha256(('v3\n'+book+'\n'+role+'\n'+slot).encode()).hexdigest()
 try:return json.loads((root/'.themes'/f'{code}.json').read_text('utf8')).get('slot')
 except (OSError,ValueError,AttributeError):return None
def motif(pool,root,opt):
 import music_guard
 slot=opt.get('_theme_slot') or pool[0].parent.name
 seed='v3\n'+opt.get('_book','默认')+'\n'+opt['主题']+'\n'+slot
 code=hashlib.sha256(seed.encode()).hexdigest()
 path=root/'.themes'/f'{code}.json'
 try:rec=json.loads(path.read_text('utf8'))
 except (OSError,ValueError):rec={}
 pool=[p for p in pool if not music_guard.reason(slot,p.name)]
 if not pool:return ''
 found=next((p for p in pool if isinstance(rec,dict) and rec.get('slot')==slot and p.relative_to(root).as_posix()==rec.get('file')),None)
 if found is None:
    found=pool[0]
    if not opt.get('_preview'):
        try:
            path.parent.mkdir(exist_ok=True);tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
            tmp.write_text(json.dumps(dict(file=found.relative_to(root).as_posix(),slot=slot),ensure_ascii=False),'utf8');os.replace(tmp,path)
        except OSError:pass
 opt['_motif']=True
 opt.setdefault('_score',opt.get('选段','叙事'))
 return found.name
def plan(out,parts,ids,names,layout,starts,amount,space,drama,available,library):
 import cue_sheet as c
 auto=bool(layout and 'events' in layout)
 hints=(layout or {}).get('aural',{})
 world=next((k.split('/')[0] for q in out.values() for b,k,o in q if b=='BGM' and '/' in k),'古代' if re.search('剑|法阵|仙|王朝',''.join(parts[:15])) else '现代')
 roles={i:re.split('[/、，,]',n)[0].strip() for i,n in enumerate(names) if i and n}
 tower_air=False
 room='';prev='';clock=0;last=-999;seen={};actor=None
 for i,(p,r) in enumerate(zip(parts,ids)):
    q=out.setdefault(str(i),[])
    o=next((z for b,k,z in q if b=='MIX'),None)
    if o is None:o={};q.insert(0,['MIX','立体声',o])
    def setp(mode,m=None):
        if o.get('听点') or not drama:return
        o['听点']=mode
        if m and p.count(m)==1 and len(m)<=24:o['听锚']=m
    def find(rx):
        for s in re.finditer(rx,p):
            before=re.split('[，。；！？]',p[:s.start()])[-1]
            if not re.search('未曾|没能|尚未|没有|还没|如果|仿佛|好像|假如|似乎|差点|正要|不曾|没来得及|不敢|计划|想象',before):return s[0]
    hint,timehint=hints.get(str(starts[i]),('客观','平常')) if starts is not None and i<len(starts) else ('客观','平常')
    locked=o.get('动作')=='关闭' or o.get('静默')
    who=roles.get(r,'');fx=next((k for b,k,z in q if b=='VOICE'),'')
    if space and auto and not r:
        if find('登上钟楼|上钟楼|回钟楼|钟楼里|钟楼内|钟楼上|走进钟楼|灯塔内|登上石塔'):o['空间']='钟楼'
        elif find('跃下钟楼|冲出大殿|跃出窗外|跳下城墙'):o['空间']='旷野'
        elif find('走进会堂|议事厅内|会议厅内'):o['空间']='会堂'
        elif find('走进楼梯间|室内石阶|石阶间'):o['空间']='石阶'
        elif find('街巷里|走进街巷'):o['空间']='街巷'
    room=o.get('空间',room)
    if space and auto:
        if any(b=='AMB' for b,k,z in q):tower_air=False
        elif o.get('空间')=='钟楼' and ('AMB','微风') in c.SLOTS and c.files('AMB','微风',library):
            q.append(['AMB','微风',dict(淡化=2.2,增益=-8,_air=True)]);tower_air=True
        elif tower_air and o.get('空间') and room not in ('钟楼','旷野'):
            q.append(['AMB','停',dict(淡化=1.3)]);tower_air=False
    if space and room in ('钟楼','石阶','客厅','隧道','会堂','山洞','山谷'):o.setdefault('响应','实测')
    if auto and not r and not locked and amount:
        if re.search('齐声|高喊|欢呼',p) and not re.search('退避|逃窜|四散|后退',p):
            q[:]=[e for e in q if not(e[0]=='SFX' and e[1]=='人群退避' and e[-1].get('_model'))]
        if re.search('赤足|光脚|赤脚',p) and find('踏下|踏上|走下|步下|踏过'):
            for e in q:
                if e[:2]==['SFX','脚步'] and e[-1].get('_model'):
                    typ='赤足·石板' if re.search('石阶|石板',p) else '赤足·木楼梯' if '木梯' in p else '赤足·硬地'
                    if available(typ) and re.search('阶|石板|楼梯|木梯|硬地',p):
                        e[1]=typ;e[-1].pop('取样',None)
                        if sum(x[-1].get('连击',1) for x in q if x[0]=='SFX')<=14:e[-1].update(连击=3,间隔=.43,切片='单次',时长=.46)
        if space and find('直贯长空|冲天而起') and '剑气' in p and not any(b=='SFX' and k=='剑气' for b,k,z in q) and available('剑气') and sum(z.get('连击',1) for b,k,z in q if b=='SFX')<16:
            q.append(['SFX','剑气',dict(锚=find('直贯长空|冲天而起'),轨道='升起',增益=-6,时长=1.8,_detail='motion')])
    if not locked and space:
        rx='走近|靠近|迎面走来|越走越近|逼近|踏下长阶|走上前|奔来|远去|走远|远离|渐行渐远|转身离去|掠过|擦肩而过|从旁经过|飞驰而过|绕着.{1,5}转|盘旋|升空|直贯长空|冲天而起|落下|跃下|坠下|降临|俯冲'
        def direction(a):
            if re.search('远去|走远|远离|渐行渐远|转身离去',a):return '远离'
            if re.search('掠过|擦肩|经过|飞驰',a):return '经过'
            if re.search('绕着|盘旋',a):return '环绕'
            if re.search('升空|直贯|冲天',a):return '升起'
            if re.search('落下|跃下|坠下|降临|俯冲',a):return '坠落'
            return '走近'
        if not r and (m:=find(rx)):
            mode=direction(m)
            if amount and auto and mode=='坠落' and re.search('跃下|坠下|俯冲',m) and not any(b=='SFX' and k=='高空坠风' for b,k,z in q) and available('高空坠风') and sum(z.get('连击',1) for b,k,z in q if b=='SFX')<16:
                q.append(['SFX','高空坠风',dict(锚=m,切片='单次',偏移=.03,增益=-9,时长=1.6,_detail='motion')])
            for b,k,z in q:
                if b!='SFX' or not (auto or z.get('_detail') or z.get('_model')):continue
                if not re.search('脚步|赤足|高空坠风|剑气|破空|马车|飞行|脚步|车驶|马蹄|皮靴|振风|奔跑',k):continue
                if z.get('锚') and abs(p.find(z['锚'])-p.find(m))>14:continue
                if mode in ('走近','远离','经过'):z.setdefault('移动',mode)
                z.setdefault('轨道',mode)
        if r and prev and re.search('说|喊|问|叫|喝|道|吼',prev) and '距离' not in o:
            a=re.search(rx,prev)
            if a and not re.search('没有|还没|尚未|想要|似乎|仿佛',prev) and ('边' in prev or '一面' in prev or '着' in prev or re.search('跃下|俯冲|走近|远去|逼近|掠过',prev)):
                o.setdefault('走位',direction(a[0]))
    if drama and not r and not locked and (m:=find('结界碎裂|结界破碎|屏障崩碎|山崩地裂|轰然爆裂')) and any(b=='SFX' and (z.get('规模')=='大' or k=='爆炸') for b,k,z in q):
        setp('震后',m)
    if drama and not locked:
        if fx=='灵魂传音' or r and re.search('神识传音|直接传入脑海|心中传来',prev):setp('传音')
        elif not r:
            for key,rx in [('水下','潜入水中|沉入水底|没入水中|沉进水里|在水下'),('震后','震耳欲聋|耳边嗡鸣|听不见了|耳中轰鸣|轰然爆裂|爆炸声震'),('回忆','想起当年|回想起|记忆深处|仿佛回到|忆起|总爱偷偷|已经死了整整|回忆起'),('凝神','侧耳|凝神|屏住呼吸|攥在手心|竖起耳朵|专注聆听'),('抽离','眼前一黑|天旋地转|意识模糊|万籁俱静|声音渐渐远去')]:
                if m:=find(rx):setp(key,m);break
            if hint=='回忆' and find('那年|小时候|当年|往事'):setp(hint)
            if hint=='凝神' and find('细听|静听|端详|凝视'):setp(hint)
    if o.get('听点'):listen(o,p)
    music=next((e for e in q if e[0]=='BGM'),None)
    if auto and drama and music and music[1]!='停' and not music[2].get('主题'):
        if i==0 and music[1].endswith('紧张追逐') and not re.search('追|逃|奔|杀|危险|急促',p):
            k=world+'/平静日常'
            if ('BGM',k) in c.SLOTS and c.files('BGM',k,library):music[1:]=[k,dict(淡化=2.6,_score='叙事')]
        if re.search('齐声|万人|万军',p) and re.search('斗|剑|大喊|法阵|战',prev+''.join(parts[i:i+3])) and music[1].endswith('悬疑'):
            k=world+'/史诗决战'
            if ('BGM',k) in c.SLOTS and c.files('BGM',k,library):music[1:]=[k,dict(淡化=2.6,_score='高潮',增益=-3)]
    if music and music[1]!='停' and actor and clock-last<6 and auto and not music[2].get('主题'):
        q.remove(music);music=None
    if music:last=clock
    if auto and drama and not locked:
        # Audibly introduce the character, reprise at a supported memory or decision. Never interrupt stop cues.
        # A self-inserted battle theme can outlive the AI's underlying calm cue.
        if (not music and not r and actor and seen.get(actor)=='逆转高燃' and clock-last>12
            and i>=len(parts)*.65 and re.search('^(天亮了|战斗结束|尘埃落定|一切归于平静|大战过后|风平浪静)',p)
            and not re.search('再战|追杀|危机|冲杀|激战|杀声|战斗仍|仍在|反扑|再次袭来|厮杀',''.join(parts[i:i+4]))
            and not any(b=='BGM' for j in range(i+1,i+4) for b,k,z in out.get(str(j),[]))):
            endslot=world+'/宁静收束'
            if ('BGM',endslot) in c.SLOTS and c.files('BGM',endslot,library):
                music=['BGM',endslot,dict(淡化=3.2,_score='铺垫')]
                q.append(music);last=clock;actor=None
        person=who
        if not r:
            person=next((name for name in roles.values() if name in p and len(name)>1),'')
            if not person and re.search('爹|爸爸',p):person=next((name for name in roles.values() if name in ('父亲','爹','爸爸')),'')
        if len(person)>24 or not re.fullmatch(r'[\w·]+',person):person=''
        context=(prev[-18:]+p if r else p)
        kind=None
        if person and person not in ('人群','众人','旁白','未知','男人','女人','孩子','他','她'):
            if re.search('神识传音|灵魂传音|爹托着|父亲托着|妈妈抱着|母亲抱着|儿时|小时候|总爱偷偷|想起当年|当年.*教',context) and re.search('爹|父亲|爸爸|母亲|妈妈',context):
                kin=next((n for n in roles.values() if n in (('爹','父亲','爸爸') if re.search('爹|父亲|爸爸',context) else ('母亲','妈妈'))),None)
                if kin:person=kin;kind='孤独回忆'
            if not kind and re.search('降临|现身|挡在面前|从黑暗中走出|杀气腾腾',context):kind='恐怖压迫' if re.search('魔王|恶魔|黑暗|杀气|阴影',context) else '庄严肃穆'
            if not kind and re.search('神女|神明|仙子|圣女',person) and re.search('踏下|走来|出场|分开|出现|降临',context):kind='庄严肃穆' if world=='西方幻想' else '仙侠空灵'
            if not kind and r and re.search('决心|发誓|绝不|决不|一条命也不|我来承担|守护到底|誓死|我一定',context):kind='逆转高燃'
            if not kind and r and timehint in ('重逢','告别') and re.search('再见|终于见|好久不见|永别|保重|等我回来',context):kind='淡淡忧伤'
            if not kind and person in seen and re.search('终于归来|重逢|再次出现|最后一面|再度现身',context):kind=seen[person]
        if music and music[1].endswith(('宁静收束','孤独回忆','淡淡忧伤')) and not kind:
            future=''.join(parts[i:i+3])
            for n,k in seen.items():
                if k=='孤独回忆' and (n in future or n=='父亲' and '爹' in future or n=='母亲' and '娘' in future) and re.search('每年|从前|总爱|小时候|当年|想起',future):
                    person=n;kind=k;break
        if music and (music[1].endswith(('暗黑史诗','热血战斗','史诗决战','逆转高燃','紧张追逐')) or music[2].get('选段')=='高潮'):kind=None
        if kind and (music is None and clock-last>7 or music and music[1]!='停' and not any(x in music[2] for x in ('主题','段','起点','_manual_edit'))):
            slot=world+'/'+kind
            if (('BGM',slot) in c.SLOTS and c.files('BGM',slot,library)) and (not actor or actor!=person or music):
                opt=dict(主题=person,淡化=2.3,增益=-3 if person in seen or kind=='孤独回忆' else -1,_theme_auto=True)
                if music:music[1:]=[slot,opt]
                else:q.append(['BGM',slot,opt])
                seen[person]=kind;last=clock;actor=person
        elif music:actor=None
    prev=p if not r else '';clock+=len(p)/4.15+o.get('留白',0)



"""Foot contact and subjective cues. Called only on text, before resolving audio."""
import re
FLOORS=[
('大理石','大理石|白玉地砖'),('金属板','金属板|铁板|钢板|铜板地面'),('冰面','冰面|冰湖|冰层'),
('苔藓','苔藓|青苔'),('毛皮','毛皮|兽皮|羊皮毯'),('软垫','软垫|坐垫|海绵垫'),('厚地毯','厚厚的地毯|厚地毯|长绒地毯'),
('碎贝壳','碎贝壳|贝壳沙'),('淤泥','淤泥|泥沼'),('魔法阵','魔法阵|法阵|水莲|光阵|光环|符阵'),
('湿木板','湿漉漉的木板|湿木板|湿木地板'),('湿石板','湿石板|湿漉漉的石板|湿滑的石板'),
('湿沙','湿沙|湿砂|潮湿的?沙|湿润的?沙|湿漉漉的?沙|海浪退去的沙'),
('浅水','浅水|水洼|积水|溪水|水坑|水边|涉水|趟水|蹚水|水潭|浅滩'),
('木楼梯','木楼梯|木梯|木阶|木质台阶|木台阶'),
('甲板','甲板|船板|船舷木板'),
('实木','实木(?:地板|地面|板)?|厚木板'),
('木板','木板|木地板|木质地板|木桥|木廊|木栈道|木地面|木台'),
('地毯','地毯|绒毯|毛毯|毡毯'),
('浴室','浴室(?:地砖|瓷砖)?|浴房|浴间|湿瓷砖|浴室地面'),
('碎石','碎石|砾石|砂砾|石子|卵石'),
('石板','青石板?|石板|石阶|石砖|石面|石径|石地|青砖|石头|石台'),
('水泥','水泥|混凝土'),
('落叶','落叶|枯叶|干树叶'),
('泥地','泥泞|泥浆|烂泥|泥地|软泥|湿泥'),
('土路','泥土|黄土|土路|土坡|土地|土道'),
('雪地','积雪|雪地|雪原|雪面|雪上|新雪'),
('草地','草坪|草地|草丛|草甸|草皮|麦田|草叶'),
('干沙','干沙|干砂|沙漠|海滩|沙滩|沙地|沙丘|沙子|细沙'),
('硬地','地砖|瓷砖|硬地|光滑的地面')]
floorpat=re.compile('|'.join('(?P<g%d>%s)'%(j,rx) for j,(_,rx) in enumerate(FLOORS)))
bare=r'赤着(?:双|两只)?脚|光着(?:双|两只)?脚|赤脚|光脚|赤足|裸足|赤着双足|赤裸的双脚|赤着足|打赤脚|打赤膊光脚|没穿鞋袜|不着鞋袜|赤着脚丫|脱(?:下|掉|去)(?:了)?(?:双脚的|脚上的)?(?:鞋袜|袜子|鞋和袜子|靴袜)|光着脚丫'
shod=r'穿(?:上|回|着|好)|换(?:上|回)|套(?:上|回)|蹬(?:上|回)|脚穿|脚蹬|踩着'
shoe=re.compile('(?P<bare>'+bare+')|(?P<on>(?:'+shod+').{0,6}?(?:高跟鞋|皮靴|长靴|战靴|布鞋|靴子?|鞋子?|袜子?|木屐))|(?P<off>脱(?:下|掉|去)了?.{0,4}?(?:鞋子?|靴子?))')
neg=re.compile('还没|还未|并未|不曾|不敢|没有|差点|正要|想要|想象|想起|梦见|回忆|听说|仿佛|如同|就像|假如|如果|打算|准备|不要|尚未|未曾|不能|不再|没能|险些|没走|没踩|没动|不许|刚想|不愿|无声|悄无声息|一动不动|纹丝不动|踌躇不前|未落地|从未|未穿上|没穿上|并非|不是|没脱|没跑|没踏|不肯')
move=re.compile('冲上|冲下|冲过|冲进|冲出|冲来|往前冲|冲了上去|抢步突进|前冲|冲刺|突进|踮着脚尖走|蹑手蹑脚地走|脚步声|一步步|一脚踩|迈开步|迈出|迈步|迈进|行走|沿着.{1,8}?走|走路|走动|走向|走出|走进|走到|走过|走上|走下|走近|走远|走回|跑回|踏回|退回|返回|折回|走下去|前行|踏出|趟过|蹚过|踩碎|踩响|踱着步|走来|走去|走着|走在|走了|踏上|踏进|踏入|踏过|踏在|踩下|踩进|踩上|踩过|踩到|踩着|踩在|踩了|踩出|落脚|脚尖点地|双脚落地|落地|脚掌贴上|脚掌落在|跳下|跳到|跳上|奔跑|跑进|跑到|跑过|跑来|跑出|跑上|跑下|跑向|跑了|跑在|跑着|冲进|冲出|冲向|穿过|跨过|步入|步上|踱步|踱到|踱过|蹚水|趟水|涉水|挪动脚步|退了|退后|上前|往前走|向前走|往回走|向前跑|小跑|疾奔|狂奔|飞奔|缓步|漫步|散步|行至|挪了.{0,2}步|下了楼|上了楼|下床|着地|[走跑踩踏]$')
generic={'脚步','木地板脚步','石板脚步','草地脚步','雪地脚步','奔跑'}
def generated(o):return isinstance(o,dict) and (o.get('_f6') or o.get('_detail') or o.get('_model'))
def match_anchor(p,c,m):
    for size in (0,2,4,7):
        x=c[m.start():m.end()+size]
        if len(x)<=24 and p.count(x)==1 and re.fullmatch(r'\w+',x):return x
    return None
class Walker:
    def __init__(self,people,aliases):
        self.aliases=aliases
        self.feet={i:st.get('shoes','') for i,st in people.items()}
        self.wet={};self.cut()
    def cut(self):
        self.pronoun='';self.who=0;self.ground='硬地';self.feet[0]='';self.wet.pop(0,None)
    def apply(self,q,p,people,enabled,amount,available):
        found=[];blocked=False
        for seg in re.finditer('[^，。！？；：、…]+',p):
            c=seg[0]
            if re.search('[“”「」"]',c):continue
            names=sorted((c.index(a),i) for a,i in self.aliases.items() if a in c)
            if names:
                new=names[0][1]
                if self.who!=new and self.ground=='魔法阵':self.ground='硬地'
                self.who=new;self.pronoun=''

            elif c[:1] in ('她','他','我'):
                if (self.pronoun and self.pronoun!=c[0]) or (not self.pronoun and self.who and not shoe.search(c) and re.search('走进|进入|来到|走出',c) and self.ground=='魔法阵'):self.who=0;self.feet[0]='';self.wet.pop(0,None);self.ground='硬地'
                self.pronoun=c[0]
            elif re.match('另一人|有人|一个人|陌生人|路人|旁人|另一名|远处传来|门外传来|屋里|门后|隔壁|身后传来|背后传来|人群|士兵们|大家|众人',c):self.who=0;self.feet[0]='';self.wet.pop(0,None)
            who=self.who
            if len(set(i for _,i in names))>1 and not shoe.search(c) and not move.search(c):continue
            for mark in shoe.finditer(c):
                if neg.search(c[:mark.start()]) or re.search('不想|拒绝|没打算|不肯|别|并不',c[:mark.start()]):continue
                self.feet[who]='赤足' if mark.lastgroup=='bare' else (mark[0][2:] if mark.lastgroup=='on' else '未定')
            if neg.search(c):
                if self.feet[who]=='赤足' and move.search(c):blocked=True
                continue
            if re.search(r'(?:箭矢|利箭|目光|气流|寒风|疾风|风声|夜风|光线|阳光|幽灵|剑气)穿过|(?:枯叶|树叶|雨滴|石子|落叶|花瓣|羽毛|茶杯|匕首|石块|纸张|杯子|瓷瓶).{0,4}落地',c):continue
            floors=list(floorpat.finditer(c))
            motions=list(move.finditer(c))
            if floors and (motions or re.search('站在|脚下|铺着|脚下的|身处|地面是',c)):
                self.ground=FLOORS[int(floors[-1].lastgroup[1:])][0]
            if self.feet[who]!='赤足' or not motions:continue
            if re.search('悬空|飞行|御剑|骑马|骑着|飘过|被抱|抱着她|抱着他|脚不沾地|脚步声从|传来|听见|听到|步声响起|走神|走心|时间|思绪|目光|视线|影子|水流|眼泪|泪水|雨滴|落地窗|利落地|寒风穿过|目光穿过|气流穿过|箭矢穿过',c) or (people[who].get('pose') in ('骑','空') and not re.search('落地|下马|着地|踏在|踏上|踩在',c)):continue
            for j,m in enumerate(motions):
                end=motions[j+1].start() if j+1<len(motions) else len(c)
                target=next((v for v in floors if m.start()<=v.start()<end),None)
                if not target:target=next((v for v in reversed(floors) if v.start()<m.start()),None)
                mat=FLOORS[int(target.lastgroup[1:])][0] if target else self.ground
                if found and found[-1][0]==mat and found[-1][1]==who and seg.start()+m.start()-found[-1][3]<12:continue
                anchor=match_anchor(p,c,m)
                if not anchor and target and p.count(target[0])==1:anchor=target[0]
                if not anchor:continue
                fast=bool(re.search('跑|奔|急促|冲|飞快|疾步',c))
                slow=bool(re.search('轻|踮|缓|悄|小心|蹑|慢',c))
                count=1 if re.search('(?<!一)一步(?!步)|一下|落地|着地|点地|落脚|踩了一脚|脚掌贴上|只踩|踏了一脚',c) else 2 if re.search('两步|二步',c) else 3 if '三步' in c else 4 if fast and amount>=75 else 3 if amount>=50 else 2
                if mat=='魔法阵' or re.search('急停|蹬地|踮起脚尖|脚尖点地',c):count=1
                slow=slow or bool(re.search('疲惫|踉跄|虚弱|拖着|拖步',c))
                gap=.26 if fast else .345 if '轻快' in c else .68 if slow else .45
                found.append((mat,who,anchor,seg.start()+m.start(),count,gap,-10 if slow else -6 if fast else -7))
        for i,val in self.feet.items():
            if val:people[i]['shoes']=val
            else:people[i].pop('shoes',None)
        if re.search('翌日|次日|多年后|第二天|几小时后|几个小时后',p):self.wet.clear()
        for i,val in self.feet.items():
            if val!='赤足':self.wet.pop(i,None)
        if re.search('擦干|抹干|晾干',p):self.wet.pop(self.who,None)
        if not enabled or not (found or blocked):return
        manual=set()
        for e in q[:]:
            b,k,o=e
            if b!='SFX' or (k not in generic and not k.startswith('赤足·')):continue
            if not generated(o):
                if k in generic or not o.get('锚'):return
                manual.add(k);manual.add(o.get('锚'));continue
            if o.get('_f6')=='街景' or (o.get('锚')=='脚步声' and re.search('屋里|门后|身后|隔门|门外|传来',p)):continue
            q.remove(e)
        budget=16-sum(o.get('连击',1) for b,k,o in q if b=='SFX' and isinstance(o,dict))
        for j,(mat,who,anchor,pos,count,gap,db) in enumerate(found):
            k='赤足·'+mat
            damp=self.wet.get(who,0)
            if damp>45 and mat in ('石板','木板') and available('赤足·湿'+mat):k='赤足·湿'+mat
            if mat=='浅水':self.wet[who]=100;damp=0
            elif mat=='湿沙':self.wet[who]=max(55,damp-15);damp=0
            elif damp:self.wet[who]=max(0,damp-(62 if mat in ('地毯','草地','干沙','厚地毯','毛皮','软垫','苔藓') else 13)*count)
            if anchor in manual or k in manual or budget<=0 or sum(b=='SFX' for b,_,_ in q)>=6:continue
            if not available(k):k='赤足·硬地'
            if not available(k):continue
            span=(found[j+1][3] if j+1<len(found) else len(p))-pos
            count=min(count,budget,max(1,int(.19*span/gap)+1))
            opts={'锚':anchor,'偏移':.04,'增益':db,'声像':str(people[who].get('pan',0)),'_f6':'赤足落点'}
            if damp:opts['湿度']=min(14,damp) if mat in ('地毯','草地','干沙','厚地毯','毛皮','软垫','苔藓') else damp
            if count>1:opts.update(连击=count,间隔=gap)
            q.append(['SFX',k,opts]);budget-=count

# Subjective accents are optional. Never manufacture a dramatic turn from punctuation.
PSY=[
('心理·Hit重击','凶手就是|原来凶手|竟是叛徒|当场毙命|真相大白',-.06,-10),
('心理·Hit短击','猛然惊醒|猛地惊醒|瞳孔骤缩|心头一震|骤然认出',-.08,-11),
('心理·低频坠落','心沉到了谷底|心猛地一沉|心头一沉|如坠冰窟|最后一丝希望也破灭了',.06,-10),
('心理·Whoosh轻掠','恍然大悟|忽然明白|忽然想通|脑海中闪过',-.25,-13),
('心理·Whoosh急转','猛然回神|骤然回神|眼前一黑|眼前一花',-.25,-12),
('心理·反向吸入','记忆突然涌回|记忆猛然涌回|突然意识到',-.68,-12),
('心理·Riser渐紧','呼吸越来越急促|心跳越来越快|危险正在逼近',-.45,-13),
('心理·不安渐强','不祥的预感|恐惧逐渐蔓延|寒意顺着脊背',-.25,-13)]
def accent(q,p,amount,available):
    if amount<65 or re.search('开玩笑|说笑|假装|笑话|并非|难道|会不会|如果|好像|[?？]',p):return False
    if any(b in ('VOICE','EXTRA') or b=='SFX' and (k.startswith(('心理·','NSFW')) or k in ('爆炸','低频冲击','威压','耳鸣','转场呼啸','悬念重音','记忆闪回','惊讶','灵光一现')) for b,k,o in q):return False
    if sum(o.get('连击',1) for b,k,o in q if b=='SFX' and isinstance(o,dict))>=5:return False
    for k,rx,dt,db in PSY:
        if amount<80 and k not in ('心理·Hit重击','心理·低频坠落','心理·Hit短击'):continue
        m=re.search(rx,p)
        if not m or p.count(m[0])!=1 or not available(k):continue
        if any(b=='SFX' and isinstance(o,dict) and o.get('锚') and abs(p.find(o['锚'])-m.start())<5 for b,n,o in q):continue
        if neg.search(re.split('[，。！？；]',p[:m.start()])[-1]):continue
        if any(b=='SFX' and n=='心跳' and (not opt.get('锚') or abs(p.find(opt['锚'])-m.start())<12) for b,n,opt in q):continue
        o={'锚':m[0],'偏移':max(dt,-.16*m.start()),'增益':db,'_f6':'心理节点'}
        if '坠落' in k:o['落点']='词尾'
        q.append(['SFX',k,o]);return True
    return False





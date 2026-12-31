"""Gender constraints for automatic voice assignments. Speaker IDs never encode gender."""
import re
from collections import Counter,defaultdict
import age_cast as age
F='成年女人|女主角|女人|女性|女青年|中年女子|妻子|娘子|魔女|神女|少女|女孩|姑娘|女子|女侠|女官|女王|公主|女巫|女祭司|女骑士|女将军|女法师|女皇|皇后|夫人|女士|小姐|师姐|师妹|妹妹|姐姐|母亲|妈妈|奶奶|婆婆|老妪|老妇人|老太太|女童|小女孩|成年女性|女声'
M='成年男人|男主角|男人|男性|男青年|青年男子|中年男子|壮汉|大汉|汉子|小伙子|公子|少公子|大哥|大叔|叔叔|丈夫|夫君|男爵|男儿|老汉|大爷|男孩|男子|男童|小男孩|男生|男士|少年郎|青年男子|王子|皇子|少爷|老爷爷|老伯|老翁|祖父|爷爷|父亲|爸爸|哥哥|弟弟|师兄|师弟|成年男性|男声'
TITLES=re.compile('(?:'+F+'|'+M+')')
ROLE=re.compile(r'<\|speaker:([0-9]|1[0-5])\|>')
VERB=r'(?:轻声|轻轻|缓缓|平静地|低声|急忙|焦急地|悲伤地|冷冷|笑着|哭着|小声|沉声|颤声|开口|厉声|大声|柔声|低|怒|忙|又|便|答|点头|摇头|叹了口气|，){0,4}(?:说道|问道|喊道|答道|笑道|哭道|说|问|道|喊|答|叫|回道|反问|吩咐|开口|嘱咐|喝问|：)'
AUNT=r'(?:[赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜谢邹苏潘葛范彭鲁韦马方唐罗梁宋林胡郭刘黄徐高杜小老])?(?:大娘|大婶|婶子|阿姨|大嫂|婶娘|姑妈|婶婶)'
def aunt(label):
    return bool(re.fullmatch(AUNT,label or ''))
ADDRESS=r'对着|朝着|冲着|向着|望着|看着|盯着|面对|转向|面向|凝视着|对|朝|向|冲|给'
def subject_only(s):
    return re.split(ADDRESS,s,maxsplit=1)[0]
def lead_gender(s):
    # Only the grammatical subject directly introducing this quotation counts.
    s=re.split(r'[。！？“”「」；\n]',s.strip().rstrip('“「『'))[-1].strip()
    m=re.fullmatch(r'([^，：:]{1,34}?)'+VERB+r'[：:，]*',s)
    if not m:return 0
    sub=subject_only(m[1])
    if sub in ('他','她'):return 1 if sub=='他' else 2
    if re.search(r'提到|叫做|想起|听到|听见|回忆|传来|模仿|听说|以为|似乎|关于|身后|面前|旁边|父女|母子|夫妻|男女|和|与|以及|叫住|父母|他们|她们',sub):return 0
    if sex(sub):return sex(sub)
    titles={sex(x[0]) for x in TITLES.finditer(sub)}
    if len(titles)==1 and re.fullmatch(r'(?:一位|一个|那名|这名|这位|那位|这|那|那个|这个|年轻的|中年的|一名|身穿黑衣的)?(?:'+M+'|'+F+r')[一-龥·]{0,5}',sub):return next(iter(titles))
    return 0
def sex(label):
    if re.fullmatch(r'[一-龥]{1,3}(?:公子|少爷|大哥|大叔|师兄|师弟|老爷|叔叔)',label or ''):return 1
    if aunt(label):return 2
    if label in age.POOLS:return 2 if '女' in label else 1
    if re.fullmatch(F,label):return 2
    if re.fullmatch(M,label):return 1
    return 0
def matches(num,g):
    import voice_bank as b
    return not g or num in (b.WOMEN if g==2 else b.MEN)
def from_text(text):
    # Learn named titles only in narration, not in dialogue addressing someone else.
    text=re.sub(r'\[[^\]\r\n]*\]','',text)
    chunks=ROLE.split(text);lines=list(zip(map(int,chunks[1::2]),chunks[2::2]))
    narrative='\n'.join(s for i,s in lines if not i)
    names={}
    for m in TITLES.finditer(narrative):
        name=re.match(r'([\u4e00-\u9fff·]{2,8})(?=[，。：！？、\s])',narrative[m.end():m.end()+9])
        if name and not re.search('的|了|向|对|正|已经|说|道|问|着|叫|开口|站|看|走|来|身|发出|转过|听|抬',name[1]) and narrative.count(name[1])>=2:
            names.setdefault(name[1],set()).add(sex(m[0]))
    names={n:next(iter(v)) for n,v in names.items() if len(v)==1}
    votes=defaultdict(Counter);labels=defaultdict(Counter);before=''
    for j,(i,body) in enumerate(lines):
        if not i:
            # A vocative in dialogue or the object of "对/向" isn't speaker evidence.
            nxt=lines[j+1][0] if j+1<len(lines) else 0
            clause=re.split(r'[。！？\n]',body.strip().rstrip('。！？'))[-1].strip()
            title=re.match(r'^(?:裁缝|掌柜|邻居|店主)?('+AUNT+r')',clause)
            if title and nxt:
                tail=clause[title.end():]
                direct=re.fullmatch(VERB+r'[：:，。？！]*',tail)
                bridge=(j and lines[j-1][0]==nxt and clause.endswith('，')
                        and re.match('拍了拍|抬手|点了点头|摇了摇头|叹了口气|笑了笑|抹了抹|摆了摆手',tail)
                        and not re.search(r'[他她]|[：:“”]|(?:却|打断|插嘴|听着|听完|听到|听见)',tail))
                if direct or bridge:
                    votes[nxt][2]+=6;labels[nxt][title[1]]+=6
            before=(before+body.strip())[-180:];continue
        lead=re.split('[。！？]',before.strip())[-1]
        if len(lead)<2:lead=before.strip().rstrip('。！？').split('。')[-1]
        lead=lead[-90:]
        if re.search(r'(?:他和她|她和他|[他她]与[他她]|(?:两人|二人|众人|大家)(?:一起|同时|齐声)|异口同声)',lead):before='';continue
        direct_gender=lead_gender(lead)
        if direct_gender:votes[i][direct_gender]+=5
        # Remove a vocative object from a reporting clause before title matching.
        lead=re.sub(r'(?:'+ADDRESS+r')[^，：。！？]{1,20}?(?='+VERB+r'[：:，。？！]*$)','',lead)
        after=lines[j+1][1].strip()[:48] if j+1<len(lines) and not lines[j+1][0] else ''
        if re.search(r'^[^，。！？]*[：:]',after):after=''
        for h in re.finditer('('+F+'|'+M+'|她|他)'+VERB+'[：，。？！、]*$',lead):
            if re.search('(?:向|对|问|朝|给|冲|叫住|看着|望着|听到|告诉|她的|他的|对着|朝着|冲着|向着|盯着)$',lead[:h.start()]):continue
            if not re.fullmatch(VERB+'[：，。？！、]*',lead[h.end(1):]):continue
            gender={'她':2,'他':1}.get(h[1],sex(h[1]))
            votes[i][gender]+=4
        direct=re.search('('+F+'|'+M+')([一-龥·]{2,6}?)'+VERB+'[：，。？！、]*$',lead)
        if direct and not re.search('向|冲|对|望着|看着|告诉|听见|叫住|问过|和|跟|给|的|走|着|眼|头|手',direct[2]) and not re.search('向|对|冲|给|朝',lead[:direct.start()][-1:]):
            votes[i][sex(direct[1])]+=4
        for name,g in names.items():
            if re.search('(?:向|朝|给|望着|对|冲|看着)'+re.escape(name),lead):continue
            if re.search(re.escape(name)+VERB+'[：，。？！、]*$',lead) or re.match(re.escape(name)+VERB,after):
                votes[i][g]+=5;labels[i][name]+=5
            elif re.search(r'^(?:说到这里，|说罢，|话音未落，)?'+re.escape(name)+r'(?:顿|猛|一边|后半句|说|颤|尖|哭|笑|继续|连忙|点头|摇头|叹)',after):
                votes[i][g]+=2;labels[i][name]+=2
            elif name in lead and lead.endswith(('：','，')) and re.search('喊|道|说|发问|嘶|尖声|吼|答|哭|吐出|开口|叫|笑',lead.split(name)[-1]):
                votes[i][g]+=2;labels[i][name]+=2
        before=''
    out={}
    for i,c in votes.items():
        if not c:continue
        g,n=c.most_common(1)[0]
        if n<4 or c[3-g]:continue
        label=labels[i].most_common(1)
        out[i]=(label[0][0] if label and label[0][1]>=4 and len(labels[i])==1 else '',g)
    return out
def evidence(rows):
    votes=defaultdict(Counter)
    for row in rows:
        if not row[2]:continue
        g=row[10] if len(row)>10 else sex(row[6]) if len(row)>6 else 0
        if g in (1,2):votes[row[2]][g]+=1
    return {i:c.most_common(1)[0][0] for i,c in votes.items() if c and (len(c)==1 or max(c.values())>2*min(c.values()))}
def fix(names,voices,ages,locks,expected=None):
    import voice_bank as b
    expected=expected or {};changed=[]
    for i in range(1,len(voices)):
        if locks[i]:continue
        g=expected.get(i) or sex(ages[i]) or sex(names[i])
        if not g:continue
        if sex(ages[i]) and sex(ages[i])!=g:
            ages[i]=('女童' if g==2 else '男童') if ages[i].endswith('童') else ages[i][:-1]+('女' if g==2 else '男')
        if g==2 and aunt(names[i]) and ages[i] not in age.POOLS:
            ages[i]='成年女'
        if matches(voices[i],g):continue
        preferred=age.POOLS.get(ages[i],age.POOLS['成年女' if g==2 else '成年男'])
        pool=[n for n in preferred if matches(n,g)]
        if aunt(names[i]) and 73 in pool:pool=[73]+pool
        voices[i]=next((n for n in pool if n not in voices),pool[0]);changed.append(i)
    return changed
def tagged(text,names,voices,ages,locks,root=None,book='默认'):
    import cast_memory as mem
    known=mem.load(root).get(book,{}) if root else {}
    targets={}
    for i,(name,g) in from_text(text).items():
        if locks[i]:continue
        if names[i] and name and name not in list(mem.keys(names[i])):continue
        if name and not names[i] and name not in names:names[i]=name
        old=known.get(name) if name else None
        if old and not old[2] and old[1] not in age.POOLS and ages[i] in age.POOLS and voices[i] in age.POOLS[ages[i]] and old[0] not in age.POOLS[ages[i]]:old=None
        if old and (old[2] or matches(old[0],g)):
            voices[i],ages[i],locks[i]=old[:3]
        targets[i]=g
    return fix(names,voices,ages,locks,targets)




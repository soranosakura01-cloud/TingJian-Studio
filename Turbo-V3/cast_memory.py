"""Local name-to-voice bindings grouped by book."""
import json,os,re,uuid
from pathlib import Path
import voice_bank as bank
import age_cast,new_voices
TRAITS={
 '元气':(40,16),'文静':(41,19),'直率':(42,27),'清冷':(43,20),'傲娇':(44,13),'软萌':(45,17),
 '飒爽':(46,27),'神秘':(47,26),'憨厚':(48,6),'温吞':(49,4),'粗犷':(50,46),'低哑':(51,39,36),
 '沉稳':(25,29),'威严':(23,30),'温和':(14,6,37,38),'慈祥':(38,37),'沧桑':(36,39),'幽默':(24,2)}
for _trait,_new in {'元气':(56,60,71),'文静':(57,63,75),'直率':(62,70,64),'清冷':(59,61,74),'傲娇':(58,60),'软萌':(63,71),'飒爽':(62,65,70),'神秘':(69,74),'憨厚':(67,73),'温吞':(57,68,75),'粗犷':(67,76),'低哑':(69,77,39),'沉稳':(59,65,68,72),'威严':(65,72,76),'温和':(57,63,66,68,75,39),'慈祥':(78,39,77),'沧桑':(76,77,39),'幽默':(58,64,73)}.items():
    TRAITS[_trait]+=_new
def keys(label):
    for name in re.split('[、,，/]',label):
        n=name.strip()
        if n and n not in ('他','她','他们','她们','某人','男','女','男人','女人','老人','孩子','我','你','未知','旁白','路人','无','男声','女声','说话人'):yield n
def load(root):
    p=root/'voices.json'
    if not p.exists():return {}
    books=json.loads(p.read_text('utf8'))
    for people in books.values():
        for binding in people.values():
            binding[0]=age_cast.active_voice(binding[0])
    return books
def identities(root,book,rows,labels):
    people=load(root).get(book,{})
    known={n:label for label in labels[1:] for n in keys(label)}
    result=[]
    for row in rows:
        name=row[4]
        item=people.get(name)
        if item and name not in known:
            label=next((known[n] for n in keys(item[3]) if n in known),None)
            primary=next(keys(label or item[3]),name)
            row=(*row[:4],primary,*row[5:])
        result.append(row)
    return result
def remember(root,book,labels,voices,ages,locks):
    data=load(root);people=data.setdefault(book,{})
    for i,label in enumerate(labels):
        if not i:continue
        ids=list(keys(label))
        if not ids:continue
        previous=next((people[n][3] for n in ids if n in people),None)
        if previous and len({people[n][3] for n in ids if n in people})>1:continue
        if previous and len(ids)>1:
            label='、'.join(dict.fromkeys([*keys(previous),*ids]))
            ids=list(keys(label))
        if previous and len(ids)==1 and ids[0] in keys(previous):label=previous
        rec=[voices[i],ages[i],bool(locks[i]),label]
        for alias,old in list(people.items()):
            if set(keys(old[3])).intersection(ids):people[alias]=rec
        for n in ids:people[n]=rec
    p=root/(uuid.uuid4().hex+'.tmp')
    p.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    os.replace(p,root/'voices.json')
def choose(root,book,labels,vs,rows,ages,locks):
    people=load(root).get(book,{}) if root else {}
    import voice_guard as guard
    expected=guard.evidence(rows)
    used={vs[0]};preserved=set()
    for i,label in enumerate(labels):
        if not i or not label:continue
        item=next((people[n] for n in keys(label) if n in people),None)
        if not locks[i] and item and item[0] in bank.GROUPS[i] and (item[2] or guard.matches(item[0],expected.get(i))):
            vs[i],ages[i],locks[i]=item[:3]
            preserved.add(i)
        if locks[i] or ages[i]!='未定' or i in preserved:used.add(vs[i])
    # Persistent identity can guide casting, never a temporary VOICE insert.
    profiles={('魔族','男'):(86,51,20,23,50),('魔族','女'):(87,85,43,47,29),('神圣','女'):(82,84,30,6,29),('神圣','男'):(89,23,25,15,12)}
    for row in rows:
        i=row[2];kind=row[6]
        if not i or locks[i] or i in preserved or ages[i]!='未定' or len(row)<9 or not row[8]:continue
        if kind.startswith('成年') or kind=='未定':
            sex=kind[-1] if kind!='未定' else ('男' if vs[i] in bank.MEN else '女')
            picks=profiles.get((row[8],sex),())
            if picks:
                vs[i]=next((n for n in picks if n not in used),picks[0])
                used.add(vs[i]);ages[i]=kind;preserved.add(i)
    for row in rows:
        i=row[2];kind=row[6]
        if not i or i in preserved or locks[i] or ages[i]!='未定' or len(row)<8:continue
        if not kind.startswith(('成年','少年','老年')):continue
        allowed=age_cast.POOLS.get(kind,[])
        if kind in ('成年女','少年女'):allowed=allowed+list(range(40,48))
        traits=TRAITS.get(row[7],())
        jobs=[n for rx,n in [('掌柜|摊主|店主|老板',64),('骑士|卫兵|侍卫',65),('吟游诗人|乐师',66),('船夫|渔夫|水手',67),('医生|医师|大夫',68),('谋士|军师',69),('老板娘|店主|摊主|掌柜',70),('花商|卖花',71),('女官|女王',72),('阿姨|邻居',73),('法师|女巫',74),('母亲|妈妈',75),('老兵',76),('老匠|老木匠',77),('大娘|老太太',78),('老奶奶|祖母|婆婆',39)] if re.search(rx,labels[i])]
        v=next((v for v in (*new_voices.preferred(kind,row[7],labels[i]),*jobs,*traits) if v in allowed and v in bank.GROUPS[i] and v not in used),None)
        if v is not None:vs[i]=v;ages[i]=kind;used.add(v)
    age_cast.choose(labels,vs,rows,ages,[lock or i in preserved for i,lock in enumerate(locks)])
    guard.fix(labels,vs,ages,locks,expected)

def links(text,people):
    """Only bind explicit speaking subjects. Never assign a listener or infer by slot."""
    import voice_guard as guard
    from collections import defaultdict
    found=defaultdict(set)
    candidates=[k for k in people if len(k)>1 and k in text and not re.fullmatch('角色\\s*\\d+|大娘|少爷|夫人|老板|姐姐|哥哥|妹妹|弟弟|师父|师傅|师兄|师姐|奶奶|爷爷|婆婆|母亲|父亲|姑娘|公子|阿姨|大叔|掌柜',k)]
    if not candidates:return found
    key='('+'|'.join(map(re.escape,sorted(candidates,key=len,reverse=True)))+')'
    pattern=re.compile(r'(?:^|[。！？；\n])\s*(?:这时，?|此时，?|只见|随后，?)?'+key+r'(?:微微|微笑着|轻声|冷冷地|连忙|忽然|终于|皱眉|笑了笑，|转身|点了点头，|淡淡地|低声地|沉声|缓缓){0,3}(?:'+guard.VERB+r'|开口道|接话|回应|回应道|追问|解释道|提醒道|回答|笑着回答|厉喝|打断道)[，。！？：:]*$')
    chunks=guard.ROLE.split(re.sub(r'\[[^\]\r\n]*\]','',text))
    prev=''
    for i,body in zip(map(int,chunks[1::2]),chunks[2::2]):
        if not i:prev=(prev+body.strip())[-200:];continue
        h=pattern.search(prev)
        if h:found[i].add(people[h[1]][3])
        prev=''
    return found

def recall_named(people,ns,vs,ages,locks,text=''):
    import voice_guard as guard
    evidence=links(text,people)
    for i in range(1,len(ns)):
        if locks[i]:continue
        hits=evidence.get(i,set())
        if len(hits)==1 and not ns[i]:
            candidate=next(iter(hits))
            if not any(set(keys(candidate))&set(keys(n)) for n in ns):ns[i]=candidate
        items=[people[k] for k in keys(ns[i]) if k in people]
        if not items or len({r[3] for r in items})!=1:continue
        voice,kind,pinned,label=items[0]
        if hits and hits!={label}:continue
        if voice not in bank.GROUPS[i]:continue
        # A legacy binding with no age must not replace a compatible chapter casting with an incompatible one.
        if not pinned and kind not in age_cast.POOLS and ages[i] in age_cast.POOLS and vs[i] in age_cast.POOLS[ages[i]] and voice not in age_cast.POOLS[ages[i]]:continue
        if not pinned and (not guard.matches(voice,guard.sex(ages[i])) or not guard.matches(voice,guard.sex(ns[i])) or not guard.matches(voice,guard.sex(kind))):continue
        vs[i]=voice
        if kind in age_cast.POOLS:ages[i]=kind
        locks[i]=pinned

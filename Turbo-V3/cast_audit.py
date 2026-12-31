"""Shared cast preflight for the reader and portable skill. No inference or writes."""
import re,hashlib,json
from collections import defaultdict
import age_cast as age,voice_guard as guard,elder_tags
POOLS={k:list(v) for k,v in age.POOLS.items()}
POOLS['成年男'].append(23)
def gender(n):
    return next((guard.sex(k) for k,pool in POOLS.items() if n in pool),0)
def group(k):
    return '儿童' if k.endswith('童') else k[:-1] if k in POOLS else ''
def pick(k,vs):
    pool=POOLS[k]
    return next((n for n in pool if n not in vs),pool[0])
def digest(lines,ns,vs,ages,locks):
    return hashlib.sha256(json.dumps([4,lines,ns,vs,ages,locks],ensure_ascii=False).encode()).hexdigest()
def aliases(s):
    return [n.strip() for n in re.split('[、,，/]',s) if n.strip() and n.strip() not in ('他','她','我','你','旁白','未知','男','女','男声','女声','路人','某人')]
def inspect(lines,ns,vs,ages,locks,rows=(),unknown=0):
    role_lines=defaultdict(list);prev='';full='\n'.join(lines)
    spoken=guard.from_text(full);elders=elder_tags.infer(full)
    for j,t in enumerate(lines):
        h=guard.ROLE.match(t)
        if not h or not 0<=int(h[1])<=15:raise ValueError('无效角色编号')
        i=int(h[1]);body=re.sub(r'\[[a-z]+\]','',t[h.end():]).strip()
        if i==0:prev=(prev+body)[-130:];continue
        after=lines[j+1].split('|>',1)[-1] if j+1<len(lines) and lines[j+1].startswith('<|speaker:0|>') else ''
        role_lines[i].append((j+1,prev,body,after));prev=''
    table=defaultdict(list)
    for row in rows or ():
        if row[2]:table[row[2]].append(row)
    results=[];used=list(vs)
    if unknown:
        results.append(dict(i=0,label='暂按旁白',why=f'{unknown} 处对白归属不明，确认沿用旁白或返回修改角色标记',kind='未定',voice=vs[0],before=vs[0],locked=True,example='',changed=False))
    for i,contexts in sorted(role_lines.items()):
        hints=table[i];label=ns[i];problems=[]
        guessed,sex=spoken.get(i,('',0))
        if not label and guessed:label=guessed
        names=aliases(label)
        if guessed and names and guessed not in names:problems.append('原文说话人与角色表不同')
        ids={r[4] for r in hints if aliases(r[4])}
        if len(ids-set(names))>1 or (ids and names and ids.isdisjoint(names)):problems.append('同一编号可能对应不同人物')
        if not label and len(ids)==1:label=next(iter(ids));names=aliases(label)
        if any(set(names)&set(aliases(n)) for j,n in enumerate(ns) if j!=i and j in role_lines):problems.append('同名或别名重复使用')
        sexes=set();groups=set();weak_age=set();weak_sex=set()
        def add(kind):
            if kind in POOLS:sexes.add(guard.sex(kind));groups.add(group(kind))
        if sex:sexes.add(sex)
        if i in elders:add(elders[i][1])
        if guard.sex(label):sexes.add(guard.sex(label))
        example=''
        for j,left,body,right in contexts:
            fragment=re.split('[。！？]',left.rstrip('。！？'))[-1][-76:]
            if not example:example=f'第 {j} 段  {fragment[-24:]}「{body[:34]}」'
            following=re.split('[，。！？]',right)[0][:36]
            if '：' in following or ':' in following:following=''
            for lead in [fragment,following]:
                # Take an age only from the speaking subject. Never inspect the quoted listener.
                m=re.search(r'(?P<subject>[^，：。；！？]{1,36}?)'+guard.VERB+r'[：，。！？]*$',lead)
                if not m:continue
                subject=m['subject']
                if re.search('回忆|当年|那年|仿佛|想起|小时候|曾经|听说',subject):continue
                subject=guard.subject_only(subject)
                if re.search('他和她|她和他|[他她]与[他她]|异口同声|两人齐声',subject):continue
                if not subject:continue
                if subject in ('她','他'):sexes.add(2 if subject=='她' else 1)
                found=list(guard.TITLES.finditer(subject))
                if found:
                    title=found[-1][0];sexes.add(guard.sex(title))
                    if re.fullmatch('小女孩|小男孩|男童|女童',title):groups.add('儿童')
                    elif re.fullmatch('少女|少年郎',title):groups.add('少年')
                    elif re.fullmatch('成年女性|成年男性|中年男子|中年女子',title):groups.add('成年')
                    elif elder_tags.RX.fullmatch(title):groups.add('老年')
                num=re.findall('('+age.NUM+')岁',subject)
                if len(num)==1 and 0<age.number(num[0])<=120:
                    groups.add(age.group(age.number(num[0])))
                    example=f'第 {j} 段  {lead[-38:]}「{body[:24]}」'
        for r in hints:
            if len(r)>10 and r[10] in (1,2):weak_sex.add(r[10])
            if len(r)>6 and r[6] in POOLS:
                weak_age.add(group(r[6]));weak_sex.add(guard.sex(r[6]))
        if len(sexes)>1 or len(groups)>1:problems.append('原文证据冲突或跨越年龄段')
        if len(weak_age)>1 or len(weak_sex)>1:problems.append('不同段落的 AI 判断不一致')
        declared=ages[i]
        g=next(iter(sexes)) if len(sexes)==1 else guard.sex(declared) or (next(iter(weak_sex)) if len(weak_sex)==1 else 0)
        ag=next(iter(groups)) if len(groups)==1 else group(declared) or (next(iter(weak_age)) if len(weak_age)==1 else '')
        if guard.aunt(label) and not groups and g==2 and not group(declared):ag='成年'
        if not sexes and guard.sex(declared) and weak_sex and guard.sex(declared) not in weak_sex:problems.append('角色表与 AI 性别有分歧')
        if not groups and group(declared) and weak_age and group(declared) not in weak_age:problems.append('角色表与 AI 年龄有分歧')
        if any(len(r)>5 and r[5] for r in hints) and not (sexes and groups) and declared not in POOLS:problems.append('AI 未能确认说话人')
        if not names and not sexes and not weak_sex and declared in POOLS:
            problems.append('没有姓名和性别线索，不能仅按旧编号选声')
        if sexes and weak_sex and sexes.isdisjoint(weak_sex):problems.append('原文与 AI 性别不一致')
        if not g:problems.append('性别未定')
        if not ag:problems.append('年龄未定')
        target=age.tag(ag,g)
        voice=vs[i]
        if g and not ag and not locks[i] and len(sexes)<=1 and gender(voice)!=g:
            voice=pick('成年女' if g==2 else '成年男',used)
            used[i]=voice
        if locks[i] and ((g and gender(voice)!=g) or (target in POOLS and voice not in POOLS[target]) or (target!='未定' and declared not in ('未定',target))):
            problems.append('锁定设置与人物证据不符')
        if not problems and target in POOLS and voice not in POOLS[target]:
            voice=73 if guard.aunt(label) and target=="成年女" and 73 not in used else pick(target,used);used[i]=voice
        if problems and len(sexes)==1 and not locks[i] and target in POOLS and not any('不同人物' in x or '说话人与' in x or '重复使用' in x or '跨越年龄段' in x for x in problems):
            if gender(voice)!=g:voice=pick(target,used);used[i]=voice
        elif problems:target=declared if declared in POOLS else target
        changed=voice!=vs[i] or target!=declared
        results.append(dict(i=i,label=label or f'角色 {i}',kind=target,voice=voice,before=vs[i],
            why='、'.join(dict.fromkeys(problems)),locked=bool(locks[i]),example=example,changed=changed,expected=g if len(sexes)<=1 else 0))
    return results


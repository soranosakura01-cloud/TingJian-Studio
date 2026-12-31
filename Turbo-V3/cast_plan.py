import re
from pathlib import Path
ROOT=(Path(__file__).resolve().parents[1]/'FishDrama3/CastV3')
MALE=['瑞安 · 沉稳','瑞安 · 爽朗','艾登 · 温和','傅叔 · 成熟']
DEFAULT=(6,12,0)
HEAD=re.compile(r'<\|speaker:(\d+)\|>|^(旁白|男声|男|女声|女)[：:]')
FX=re.compile(r'\[(whisper|sighs|laughs|laughing|angry)\]')
def plan(text,buffer,prefix='',aliases=('','')):
    people={}
    for group,n in zip(aliases,(1,2)):
        for name in re.split(r'[\s,，、;；]+',group.strip()):
            if not name:continue
            if name in people and people[name]!=n:raise ValueError('重复的人物名：'+name)
            people[name]=n
    names='|'.join(map(re.escape,sorted(people,key=len,reverse=True)))
    subject='('+(names+'|' if names else '')+'她|他|女孩|男孩|女人|男人|母亲|父亲|姑娘|少年|少女|女士|先生|妈妈|爸爸)'
    action=r'(?:说|问|喊|道|答|叫|低语|嚷|笑|开口|嘟囔|回应)'
    items=[];ends=set();unknown=0
    def emit(who,body):
        if not 0<=who<=15:raise ValueError('角色编号范围为 0 至 15，请先分场或重新编号。')
        fx=''
        for frag in re.split(r'(\[(?:whisper|sighs|laughs|laughing|angry)\])',body):
            frag=frag.strip()
            if not frag:continue
            if FX.fullmatch(frag):fx+=frag;continue
            if re.search(r'<\||\|>|\[[a-zA-Z]',frag):raise ValueError('请检查角色或情绪标签：'+frag[:40])
            if len(fx)>24:raise ValueError('请减少连续情绪标签')
            while frag:
                n=min(78,len(frag))
                if n<len(frag):
                    n=max([i+1 for i,c in enumerate(frag[:n]) if c in '。！？；，、… ' and i>=12] or [n])
                chunk=frag[:n].strip()
                if chunk:items.append((chunk,f'<|speaker:{who}|>'+fx+chunk))
                frag=frag[n:].strip();fx=''
        if fx:raise ValueError('情绪标签后需要正文')
    for i,line in enumerate(text.splitlines()):
        line=line.strip()
        if not line:continue
        prev=prefix if i==0 else ''
        marks=list(HEAD.finditer(line))
        inherited=list(HEAD.finditer(prev.lstrip()))
        def role(m):
            return int(m[1]) if m[1] else {'旁':0,'男':1,'女':2}[m[2][0]]
        named=re.match('^('+names+')[：:]',line) if names else None
        if named and not marks:
            emit(people[named[1]],line[named.end():])
        elif marks or inherited:
            emit(role(inherited[-1]) if inherited else 0,line[:marks[0].start()] if marks else line)
            for j,m in enumerate(marks):
                emit(role(m),line[m.end():marks[j+1].start() if j+1<len(marks) else None])
        else:
            p=0
            for m in re.finditer('“([^”]+)”|「([^」]+)」|"([^"]+)"',line):
                left=line[p:m.start()];emit(0,left)
                right=line[m.end():].lstrip('，,。 ')
                match=re.search(subject+r'[^，。！？：:]{0,9}'+action+r'[道着了声说]*[，：:。]?$',(prev+left).strip())
                if not match:match=re.match(subject+r'[^，。！？：:]{0,6}'+action,right)
                who=0 if not match else people.get(match[1],2 if match[1] in ('她','女孩','女人','母亲','姑娘','少女','女士','妈妈') else 1)
                unknown+=int(not who)
                emit(who,m[1] or m[2] or m[3]);p=m.end();prev=''
            emit(0,line[p:])
        if items:ends.add(len(items)-1)
    plain=[x for x,y in items];spoken=[y for x,y in items]
    mid=sum(map(len,plain))/(2 if buffer==1 else 3)
    total=0;first=1
    for j,x in enumerate(plain):
        total+=len(x)
        if buffer==2 or total>=mid:first=j+1;break
    return plain,first,ends,spoken,unknown


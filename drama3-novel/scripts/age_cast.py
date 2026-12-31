import re
KINDS=('儿童','少年','成年','老年')
POOLS={'男童':[32,34],'女童':[33,35],'少年男':[22,19,13],'少年女':[40,41,42,44,45,31,7,8,9],'成年男':[12,14,20,17,21,27,26,16,48,49,50,51,24,25],'成年女':[6,0,4,29,30,5,43,46,47,1,2,3,10,11],'老年男':[36,37,18,15],'老年女':[38,39,28,30]}
for _age,_voices in {'男童': [52, 53], '女童': [54, 55], '少年男': [56, 57, 58, 59], '少年女': [60, 61, 62, 63], '成年男': [64, 65, 66, 67, 68, 69], '成年女': [70, 71, 72, 73, 74, 75], '老年男': [76, 77], '老年女': [78]}.items():POOLS[_age][2:2]=_voices
import new_voices
for _age,_voices in new_voices.POOLS.items():POOLS[_age][:0]=_voices
def active_voice(n):
    return 39 if type(n) is int and n==79 else n
def tag(age,sex):
    if age not in KINDS or sex not in (1,2):return '未定'
    gender='男' if sex==1 else '女'
    return gender+'童' if age=='儿童' else age+gender
def estimate(name,guess,left,right):
    if not name or name in ('他','她','我','未知','旁白'):return guess
    key=re.escape(name)
    for part in [left,right]:
        if name not in part:continue
        m=re.search(r'([0-9一二三四五六七八九十零两百]{1,3})岁(?:的)?(?:小?男孩|小?女孩|少年|少女|老人)?'+key+'|'+key+r'(?:今年|才|刚满|已经|年仅|，今年)([0-9一二三四五六七八九十零两百]{1,3})岁',part)
        if m:
            s=(m[1] or m[2]).replace('两','二')
            if s.isdecimal():num=int(s)
            elif '百' in s:num=100
            elif '十' in s:
                a,_,b=s.partition('十');num='零一二三四五六七八九'.find(a or '一')*10+'零一二三四五六七八九'.find(b)
            else:num='零一二三四五六七八九'.find(s)
            if num>=0:return '儿童' if num<=12 else '少年' if num<18 else '成年' if num<60 else '老年'
        for pattern,kind in [('小男孩|小女孩|小朋友|小学生|幼儿','儿童'),('少年|少女|中学生','少年'),('老人|老奶奶|老爷爷|老先生|老伯|老太太','老年'),('成年女性|成年男性|中年男子|中年女子','成年')]:
            if re.search('(?:'+pattern+')'+key,part) or re.fullmatch(pattern,name):return kind
    return guess
def choose(labels,voices,rows,ages,fixed):
    used={voices[i] for i in range(16) if i==0 or fixed[i] or labels[i] and ages[i]!='未定'}
    for row in rows:
        i=row[2]
        if not i or i>15 or ages[i]!='未定':continue
        kind=row[6] if len(row)>6 else '未定'
        if kind not in POOLS:continue
        ages[i]=kind
        if fixed[i]:continue
        pool=POOLS[kind]
        voices[i]=next((k for k in pool if k not in used),pool[0])
        used.add(voices[i])


# Explicit ages and scene time jumps belong to the story, never to a listener in a quote.
NUM=r'[0-9零〇一二两三四五六七八九十百]{1,4}'
def number(s):
    if s.isdecimal():return int(s)
    digits='零一二三四五六七八九'
    s=s.replace('两','二').replace('〇','零')
    total=0;digit=0
    for ch in s:
        if ch in digits:digit=10*digit+digits.index(ch)
        elif ch in '十百':
            total+=(digit or 1)*(10 if ch=='十' else 100);digit=0
    return total+digit
def group(n):
    return '儿童' if n<=12 else '少年' if n<18 else '成年' if n<60 else '老年'
class Timeline:
    def __init__(self,text,quotes):
        import bisect
        self.bisect=bisect.bisect_right
        bits=[];p=0
        for lo,hi in quotes:
            bits.extend((text[p:lo],' '*max(0,hi-lo)));p=hi
        self.raw=''.join(bits)+text[p:];self.cache={}
        self.points=[-1];self.years=[0]
        jump=r'(?:^|[。！？；\n])\s*(?:(?:转眼|一晃|时隔|转眼间|又|此后)[，、 ]*)?(?:('+NUM+r')年(?:之后|以后|后)|(?:又)?过了('+NUM+r')年)(?=[，。！、：\s]|$)'
        for m in re.finditer(jump,self.raw):
            self.points.append(m.end());self.years.append(self.years[-1]+number(m[1] or m[2]))
    def year(self,p):return self.years[self.bisect(self.points,p)-1]
    def get(self,name,p,default):
        if name in ('他','她','你','我','未知','旁白','无','男','女','老人','小孩','少女','少年','父亲','母亲','男人','女人') or not name:return default
        if name not in self.cache:
            nm=re.escape(name)
            rx=nm+r'(?:[，,]?)(?:那年|今年|年仅|才|刚满|已满|已经|时年|刚过|如今|年方|现年|刚)?('+NUM+r')岁|('+NUM+r')岁(?:的)?(?:小?男孩|小?女孩|少年|少女|老人|男童|女童)?'+nm
            anchors=[]
            for m in re.finditer(rx,self.raw):
                if re.search('回忆起|想起|梦见|记得|仿佛|如果|要是|假如|等到',self.raw[max(0,m.start()-10):m.start()]):continue
                n=number(m[1] or m[2])
                if 0<n<=120:anchors.append((m.end(),n-self.year(m.end())))
            self.cache[name]=anchors
        a=self.cache[name]
        k=self.bisect(a,(p,100000))-1
        if k>=0:return group(self.year(p)+a[k][1])
        return default

def identity(name,left,right):
    for key,pat in [('魔族','魔王|魔君|魔帝|魔尊|魔主|魔神|邪神'),('神圣','神明|神女|神王|神祇|天神|神君|天尊|神尊|天道')]:
        if re.fullmatch(pat,name):return key
        if not name or name in ('他','她','我','未知','旁白'):continue
        if re.search('(?:'+pat+')(?:大人)?'+re.escape(name),left+' '+right):return key
    return ''


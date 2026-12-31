"""Evidence from tagged dialogue. Speaker numbers are opaque identifiers."""
import re
from collections import Counter,defaultdict
F='老奶奶|婆婆|老妪|老妇人|老太太|老夫人|老婆婆|奶奶|姥姥|祖母|阿婆|外婆|老嬷嬷'
M='老爷爷|老伯|老翁|老叟|老先生|老爷子|爷爷|祖父|外公|姥爷'
RX=re.compile('(?:'+F+'|'+M+')')
def kind(title):return '老年女' if re.fullmatch(F,title) else '老年男'
def infer(text):
    rows=re.split(r'<\|speaker:(\d+)\|>',text)
    votes=defaultdict(Counter);titles=defaultdict(Counter)
    prev=0;nar='';left=''
    for who,body in zip(rows[1::2],rows[2::2]):
        i=int(who);body=re.sub(r'\[[a-z]+\]','',body).strip()
        if not 0<=i<16:continue
        if not i:
            nar=(nar+body)[-150:]
            continue
        for h in RX.finditer(nar):
            if re.search('(?:向|对|朝|给|冲|叫住|看着|望着|告诉|对着|向着|冲着)(?:[一-龥]{0,4})$',nar[:h.start()]):continue
            if re.search('[。！？]',nar[h.end():].rstrip('。！？')):continue
            if re.match(r'(?:轻轻|缓缓|低声|笑着|冷冷|颤声|叹了口气|轻声|转身|开口|微笑着|皱眉|忽然|慈祥地|笑|沉声|忙|又|便|平静地|缓声|厉声|随即|点头|摇头|答|问|喊|低|着|，){0,5}(?:说|问|道|答|喊|开口|：)',nar[h.end():]):
                votes[i][kind(h[0])]+=5;titles[i][h[0]]+=2
        if prev and i!=prev and not nar:
            for h in RX.finditer(body[:30]):
                prefix=body[:h.start()]
                if re.search('我家|我的|他的|她的|找|告诉|见过|想起|听说|谢谢你帮|那位|问问|去看',prefix):continue
                name=next((prefix[-k:] for k in range(min(len(prefix),6),1,-1) if prefix[-k:] in left and re.fullmatch('[一-龥]+',prefix[-k:])), '')
                direct=re.match(r'(?:哎呀|哎|唉|嘿嘿|啊|多谢|谢谢|是|好|嗯|咯咯咯|[，。！、… ])*$',prefix) and re.match('[，！、。？您你请快别先放听看]',body[h.end():])
                if name or direct:
                    votes[prev][kind(h[0])]+=5 if name else 2
                    titles[prev][name+h[0]]+=5 if name else 1
                break
        if re.search('老身|老婆子我|我老婆子',body):votes[i]['老年女']+=5
        if re.search('老夫我|老朽我',body):votes[i]['老年男']+=4
        if re.search('老娘',body) and votes.get(i,{}).get('老年女',0):votes[i]['老年女']+=1
        prev=i;left=nar if nar else left[-90:];nar=''
    out={}
    for i,c in votes.items():
        if not c:continue
        age,count=c.most_common(1)[0]
        if count<4 or sum(c.values())!=count:continue
        label=next((name for name,_ in titles[i].most_common() if len(name)>2 and re.search('婆婆|爷爷|奶奶|姥姥',name)),None)
        if not label:label=next(iter(titles[i]),'')
        out[i]=(label,age)
    return out
def assign(text,names,vs,ages,locks):
    import voice_bank as bank
    changed=[]
    for i,(label,age) in infer(text).items():
        if locks[i] or ages[i]!='未定' or vs[i]!=bank.DEFAULT[i]:continue
        if names[i] and names[i] not in label and not RX.search(names[i]):continue
        if label and not names[i] and label not in names:names[i]=label
        choices=(38,39) if age=='老年女' else (36,37)
        vs[i]=next((n for n in choices if n not in vs),choices[0]);ages[i]=age
        changed.append(i)
    return changed

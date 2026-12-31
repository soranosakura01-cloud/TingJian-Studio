"""Sentence-level delivery. Dry audio and the book's manual role speeds remain independent."""
import re,bisect
BASE={'元气':.035,'直率':.025,'飒爽':.025,'文静':-.025,'沉稳':-.025,'温吞':-.045,'温和':-.02,'慈祥':-.03,'威严':-.025,'清冷':-.015}
MOOD={'自然':0,'急切':.12,'悲伤':-.12,'迟疑':-.075,'兴奋':.075,'克制':-.05,'紧张':.055}
def choose(body,context,trait,mood,emotion):
    # Explicit delivery beats the model and character tendencies. No inference from punctuation.
    if re.search('不慌不忙|不紧不慢|一字一顿|缓缓|慢条斯理|放慢语速|慢慢地?说',context):mood='克制'
    elif re.search('语速飞快|急促|急切|焦急|着急|急忙|急声|急道|急喊|慌忙|催促|脱口而出',context):mood='急切'
    elif re.search('哽咽|悲伤|悲痛|悲泣|悲戚|抽泣|哭腔|含泪|泣不成声|伤心得|悲恸',context):mood='悲伤'
    elif re.search('犹豫|迟疑|吞吞吐吐|结结巴巴',context):mood='迟疑'
    elif re.search('兴奋|欢呼|雀跃',context):mood='兴奋'
    elif re.search('来不及了|赶快|快跑|快逃|快走|快躲开|快救|快撤|马上撤',body):mood='急切'
    elif re.search('别急|不用急|不要急|慢慢来|别着急|不用着急',body) and mood=='急切':mood='自然'
    if mood=='自然':
        mood={'叹气':'克制','笑着':'自然','笑出声':'兴奋'}.get(emotion,'自然')
    delta=MOOD.get(mood,0)+BASE.get(trait,0)
    if mood=='自然' and emotion=='低语':delta-=.025
    return round(max(.85,min(1.16,1+delta)),2)
def split_quotes(text,quotes):
    for a,b in quotes:
        pos=a
        for m in re.finditer(r'[。！？!?]+(?=\s*[\w])',text[a:b]):
            stop=a+m.end()
            if re.search(r'\w',text[pos:stop]):
                yield pos,stop
                pos=stop
        if pos<b:yield pos,b
def attach(events,parts,starts,decisions):
    keys=[row[0] for row in decisions]
    for i,p in enumerate(starts):
        j=bisect.bisect_right(keys,p)-1
        if j<0:continue
        row=decisions[j]
        if p>=row[1] or not row[2] or len(row)<10 or row[9]==1:continue
        seq=events.setdefault(str(i),[])
        ctrl=next((e[-1] for e in seq if e[0]=='MIX'),None)
        if ctrl is None:
            ctrl={};seq.insert(0,['MIX','立体声',ctrl])
        ctrl.setdefault('语速',row[9])
    return dict(sorted(events.items(),key=lambda kv:int(kv[0])))
def factor(seq):
    return next((e[-1].get('语速',1.) for e in seq if e[0]=='MIX'),1.)
def adjust(x,seq,base=1.):
    rate=factor(seq)*base
    if rate==1:return x
    from voice_fx import fit
    return fit(x,max(1,round(len(x)/rate)))


"""Chapter pass. Marker names are text, never file names."""
import re,math
def layers(p,q,amount,available):
 if amount<45 or any(b=='SFX' and k.startswith('NSFW') for b,k,o in q):return
 used={k for b,k,o in q if b=='SFX'}
 seen=sum(o.get('连击',1) for b,k,o in q if b=='SFX')
 cloth={'袖口轻擦','布衣摩擦','衣料轻动','震袖','衣袍摆动','衣料摩擦'}
 budget=min(16-seen,1+(amount>=65)+(amount>=85))
 def layer(name,word,dt,db,pan):
    nonlocal budget
    if budget<=0 or name in used or name in cloth and used&cloth or not available(name):return
    q.append(['SFX',name,dict(锚=word,偏移=dt,增益=db,声像=str(pan),切片='单次',_layer=True,_detail='cinematic')])
    used.add(name);budget-=1
 for c in re.split('[，。？！；…]',p):
    if re.search('像|如果|并没有|没有|尚未|还未|不想|想要|差一点|不打算|不曾|从未|未及|没来得及|还没|差点|险些|刚要|尚未|不曾|梦|仿佛|似乎|并未|不敢|不能|没能|听不见|正要|想象|回忆|并不|不再|未曾|假如|准备|打算|禁止|别再|不许|未能',c):continue
    for rx,main,pre,tail in [
     ('拔出长剑|拔剑|抽剑|长剑出鞘','拔刀','握紧剑柄','剑鞘轻碰'),
     ('双剑相交|两剑相撞|刀剑相撞','刀剑碰撞','剑锋回转','金属余震'),
     ('拉弓|拉满弓弦','拉弓','袖口轻擦',''),
     ('推开木门|拉开木门','开门','袖口轻擦','木轴吱呀'),
     ('拍案而起|拍桌而起','拍桌','震袖','椅子移动'),
     ('酒杯.{0,4}碰|举杯相碰','酒杯轻碰','袖口轻擦',''),
     ('摔碎茶杯|瓷碗摔碎','瓷器碎裂','衣料轻动',''),
     ('石墙崩塌|山岩崩裂','岩石崩裂','','碎石滚落'),
     ('掏出.{0,4}银币|取出.{0,4}金币','钱袋轻摇','袖口轻擦',''),
     ('拧动门把|转动门把','门把转动','衣料轻动',''),
     ('掀开茶盖|放下茶杯','茶盖轻碰' if '茶盖' in c else '茶杯轻放','袖口轻擦','')]:
        m=re.search(rx,c)
        if not m or p.count(m[0])!=1:continue
        if pre and (budget>1 or main in used):layer(pre,m[0],-.25,-12,-12)
        if main not in used and not any(b=='SFX' and not o.get('_layer') and o.get('锚') and o['锚'] in m[0] for b,k,o in q):layer(main,m[0],.035,-5,0)
        if tail and amount>=75 and not (tail=='剑鞘轻碰' and '剑鸣' in used):layer(tail,m[0],.38,-13,16)
def direct(events,parts,roles,amount,available,layout,starts,life):
 rows=[];energy=sorted((int(k),v) for k,v in (layout or {}).get('energy',{}).items());j=0;state='自然'
 for i,p in enumerate(parts):
    if starts is not None and i<len(starts):
        while j<len(energy) and energy[j][0]<=starts[i]:state=energy[j][1];j+=1
    q=events.setdefault(str(i),[])
    o=next((o for b,k,o in q if b=='MIX'),None)
    if o is None:o={};q.insert(0,['MIX','立体声',o])
    off=o.get('动作')=='关闭' or o.get('静默')
    from foley_scene import SILENT
    if life and not roles[i] and not off and not re.search(SILENT,p) and o.get('距离') not in ('心声','隔门') and not any(z[0]=='VOICE' for z in q):layers(p,q,amount,available)
    hits=[(k,z.get('锚','')) for b,k,z in q if b=='SFX' and not z.get('_layer') and z.get('锚') and p.count(z['锚'])==1]
    ranked=sorted([(4 if re.search('爆炸|坍塌|破碎|拔刀|刀剑|拍桌|心理·Hit',k) else 3 if re.search('铜铃|门锁|门闩|碰|钱币|脚步声|急促',k+a) else 1,a) for k,a in hits],reverse=True)
    hot=ranked[0] if ranked else (0,'')
    quiet=o.get('现场') in ('静场','私语','余静') or o.get('情势') in ('温情','悲伤')
    e={'克制':.21,'活跃':.59,'惊动':.81}.get(state,.41)
    if quiet or roles[i]:e=.22 if quiet else .34
    if hot[0]==4 or o.get('现场')=='揭晓':e=.95
    if off:e=.08
    focus='对白' if roles[i] or quiet else '动作' if hot[0]>=3 else '环境' if any(b=='AMB' and k!='停' for b,k,z in q) else '旁白'
    if quiet and hot[0]>=3 and not roles[i] and o.get('现场')!='私语':focus='动作'
    if not o.get('焦点') and focus=='动作' and o.get('现场')=='交谈' and hot[1] and hot[0]>=3:
        o['_room_node']=o.get('节点');o['节点']=hot[1]
    o.setdefault('焦点',focus)
    if not off and not roles[i] and o.get('焦点')=='动作' and hot[1] and not o.get('节点'):o.setdefault('节点',hot[1])
    rows.append((o,e))
 for i,(o,e) in enumerate(rows):
    prev=rows[max(i-1,0)][1];nxt=rows[min(i+1,len(rows)-1)][1]
    o.setdefault('张力',round(100*(.65*e+.14*prev+.21*nxt)))
    o['_arc']=[round(prev*100),o['张力'],round(nxt*100)]
    for b,k,z in events[str(i)]:
        if b=='BGM' and k!='停' and not any(key in z for key in ('起点','终点','段','主题')):
            z.setdefault('选段',z.get('_score') or ('高潮' if e>.8 else '推进' if e>.54 else '铺垫' if e<.29 else '叙事'))
 prepare(events,parts)
def prepare(events,parts,bounds=None,times=None):
 music=[];keys=[];clock=0.
 for i,p in enumerate(parts):
    q=events.get(str(i),[]);o=next((x[-1] for x in q if x[0]=='MIX'),{})
    start=bounds[i]/24000 if bounds else clock
    lead=o.get('留白',0);dur=max(.45,len(p)/4.15)/o.get('语速',1)
    clock=start+lead+dur+o.get('尾音',0)
    for e in q:
        if e[0]=='BGM':music.append((i,start,e))
    a=o.get('节点')
    if a and a in p and (o.get('焦点') in ('动作','音乐') or o.get('现场')=='揭晓'):
        n=p.index(a);delta=lead+dur*n/max(1,len(p))
        if times and len(times[i])>n:delta=times[i][n]/24000
        for b,k,*rest in q:
            z=rest[-1]
            if b=='SFX' and isinstance(z,dict) and z.get('锚')==a and not z.get('_layer'):
                if z.get('落点')=='词尾':
                    delta=times[i][n+len(a)]/24000 if times and len(times[i])>n+len(a) else delta+dur*len(a)/len(p)
                delta+=z.get('偏移',0)/o.get('语速',1);break
        priority=o.get('张力',50)+(50 if o.get('现场')=='揭晓' else 0)+(15 if re.search('铜铃|脚步|急促',a) else 0)
        keys.append((i,priority,start+delta,a))
 for pos,(i,start,e) in enumerate(music):
    o=e[-1]
    if not isinstance(o,dict) or e[1]=='停' or not (o.get('_score') or o.get('选段')):continue
    end=music[pos+1][1] if pos+1<len(music) else bounds[-1]/24000 if bounds else clock
    o['_span']=round(end-start,3);o.pop('_sync',None)
    options=[(prio,t-start,a,ix) for ix,prio,t,a in keys if start+.55<t<end-.3]
    if options:
        _,dt,a,ix=max(options);o['_sync']=[round(dt,4),a,ix]
def curve(opt,bus,at,x,n):
 import numpy as np
 f=opt.get('焦点')
 if not f:return 1.
 bg=bus=='BGM'
 db={'对白':-1.6 if bg else -2.1,'旁白':-.5,'环境':-1 if bg else 1,'音乐':1.25 if bg else -1,'动作':-2.6 if bg else -3.1}[f]
 if bus=='EXTRA' and f=='环境':db=.25
 if f=='动作':db=db*np.interp((x-at)/24000,[-1.1,-.22,.38,1.55],[0,1,1,0])
 if bg:
    arc=opt.get('_arc',[opt.get('张力',50)]*3)
    db=db+np.interp(x,[0,n*.65,n],[(arc[0]+arc[1])/2,arc[1],(arc[1]+arc[2])/2])*.026-1.3
 edge=np.clip(np.minimum(x,n-1-x)/9000,0,1)
 return (10**(db*edge/20))[:,None]





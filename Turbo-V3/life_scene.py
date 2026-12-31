"""Chapter-wide optional Foley pass. No audio reads, inference or random redraw."""
import re
NEG=re.compile('好像|仿佛|犹如|如同|宛如|像是|像一|回忆|曾经|想起|没有|还没|并未|未曾|不曾|差点|险些|假如|如果|准备|即将|悄无声息|无声|纹丝不动')
WEAR=set('袖口轻擦 布衣摩擦 震袖 衣料摩擦 衣料轻动 衣袍摆动 裙摆扫地 甲片轻响 腰带皮革'.split())
PROPS={'铜铃':'小铜铃','钥匙串':'钥匙串','钱袋':'钱袋轻摇','玉佩':'玉佩轻碰','手杖':'杖底点地','剑鞘':'剑鞘轻碰','银铃':'银铃','脚链':'细链轻响','铃铛':'铃铛','项链':'细链轻响'}
def auto(o):return any(o.get(x) for x in ('_f6','_model','_detail','_life8')) and not any(x in o for x in ('_desk','_manual_edit','_region'))
def step(k):return k.endswith('脚步') or k.startswith(('赤足·','皮靴·','布鞋·','皮鞋·','高跟鞋·'))
def enrich(out,parts,spoken,ids,aliases,actors,state,memory,amount,flags,available):
 animals,life,groups,space,drama=flags
 last={};tick=0;wet={};scene='';person=0;items={}
 for alias,j in aliases.items():
  prev=(memory or {}).get(alias,{})
  if prev.get('carry') in PROPS:items[j]=prev['carry']
 for i,p in enumerate(parts):
  tick+=len(p);q=out.setdefault(str(i),[]);speaker=ids[i]
  mix=next((o for b,k,o in q if b=='MIX'),{})
  change=mix.get('空间',scene)!=scene or re.search('次日|翌日|与此同时|另一边|多年后|黄昏时',p)
  if change:
   last.clear();person=0
   if re.search('次日|翌日|多年后|换上干|晾干',p):wet.clear()
  scene=mix.get('空间',scene)
  if mix.get('动作')=='关闭' or mix.get('静默') or mix.get('距离')=='心声' or any(b=='VOICE' for b,k,o in q):continue
  if speaker:person=speaker
  who=person;wear,side=actors[i];busy=any(b=='EXTRA' for b,k,o in q)
  cloth='甲片轻响' if wear=='甲' else '腰带皮革' if wear=='皮' else '袖口轻擦'
  def fx():return [(k,o) for b,k,o in q if b=='SFX']
  def put(k,anchor,why,db=-11,delay=.04,pan=None,threshold=50,**kw):
   if not life or amount<threshold or not anchor or p.count(anchor)!=1 or len(anchor)>24 or not available(k):return
   existing=fx()
   if sum(o.get('连击',1) for _,o in existing)>=14 or len(existing)>=min(10,3+len(p)//8+amount//38):return
   if any(n==k or k in WEAR and n in WEAR and abs(p.find(o.get('锚',''))-p.index(anchor))<8 for n,o in existing):return
   opt=dict(锚=anchor,偏移=delay,增益=db,声像=str(pan if pan is not None else side),_life8=why,_f6=why)
   opt.update(kw);q.append(['SFX',k,opt]);last[k]=tick
  raw=re.sub('“[^”]*”|「[^」]*」|『[^』]*』',lambda m:' '*len(m[0]),p)
  if speaker:
   if re.search('^什么[？！!]|^放肆|^住手|^怎么可能',p) and not re.search('低声|轻声|耳语|压低',parts[i-1][-12:] if i else ''):
    for k,o in fx():
     if k in WEAR and auto(o):o['增益']=max(-7,o.get('增益',-7))
    put('甲片轻响' if wear=='甲' else '震袖',p[:2],'情绪起势',-8,-.085,threshold=65)
  elif life:
   for clause in re.findall(r'[\w一-龥]+',raw):
    if NEG.search(clause):continue
    def word(rx):
     m=re.search(rx,clause);return m[0] if m else ''
    mentions=[(clause.index(a),-len(a),j) for a,j in aliases.items() if a in clause]
    if mentions:person=who=min(mentions)[2]
    if who and (mentions or re.match('他|她|随即|转身|从|又|将|把|拿|挑|买|解|挂|放|收|佩|戴',clause)):
     item=word('|'.join(PROPS))
     if re.search('摘下|放下|交给|递给|丢下|解下|扔掉|送给|挂在门',clause) and item==items.get(who):items.pop(who,None)
     elif item and word('佩戴|系着|佩着|带着|戴着|挂着|买下|挑了|拿起|抓起|握着|握住|收起|装进|揣进|腰间|拎着|手持'):items[who]=item
    rise=word('站起身|起身|站起来|坐起|猛地站起')
    if rise:
     put(cloth,rise,'起身牵衣',-10,-.08)
     if re.search('藤椅|柳条椅',clause):put('藤椅承重',rise,'座面卸力',-10,.09)
     elif re.search('椅子|椅上|椅中|凳子|椅背',clause):put('椅子移动',rise,'座面卸力',-10,.12,时长=.69,切片='单次')
    win=word('推开木窗|打开木窗|推开窗户|拉开窗户|推开窗扇|开窗|打开窗户|关上窗户|合上木窗')
    if win:
     put(cloth,win,'伸手',-13,-.23)
     if '木' in win or '窗扣' in clause:put('木窗解扣',win,'窗扣',-9,-.09)
     if not any(n in ('窗户','滑窗开启') for n,o in fx()):put('滑窗开启',win,'窗框',-9,.15)
    if word('迈步|走向|走到|奔向|走近|走进|走出|缓步') and not any(step(k) or k=='奔跑' for k,o in fx()):
     floor='石板脚步' if '石板' in p else '木地板脚步' if '木地板' in p else '脚步'
     put(floor,word('迈步|走向|走到|奔向|走近|走进|走出|缓步'),'移步',-11,.02,'-18>18',连击=2,间隔=.28 if '奔' in clause else .48,切片='单次')
    moving=word('快步|转身|迈步|走进|奔跑|跑过|跃下|穿过|挤过')
    item=items.get(who)
    if moving and item and who and tick-last.get(PROPS[item],-999)>85 and (mentions or re.match('他|她|转身|迈步|快步',clause)):
     put(PROPS[item],moving,'物随人动',-15,.27,threshold=75,时长=.85,印记='随身'+str(who))
    if word('攥紧|捏紧|抓紧|握紧|绷紧') and (wear=='皮' or word('皮革|皮手套|皮带|皮鞭|缰绳')):put('皮革攥紧',word('攥紧|握紧|捏紧|抓紧|绷紧'),'紧张抓握',-8)
    if word('畏缩|惊退|吓得后退|踉跄后退|退了半步'):put('拖步摩擦',word('畏缩|惊退|吓得后退|踉跄后退|退了半步'),'退缩',-10)
    if word('松了口气|如释重负|松开了手|垂下肩膀|放松下来'):put(cloth,word('松了口气|如释重负|松开了手|垂下肩膀|放松下来'),'卸力',-14,.32,threshold=72)
    if word('勃然大怒|愤然转身|大惊失色|霍然起身'):put('甲片轻响' if wear=='甲' else '震袖',word('勃然大怒|愤然转身|大惊失色|霍然起身'),'骤动',-6,-.07)
    if word('湿透|淋湿|浸透|爬上岸|走出水|滴着水|水淋淋|湿衣'):wet[who]=4
    if word('换上干|烘干|擦干|晾干'):wet.pop(who,None)
    if word('拧干|拧出|挤出水|拧了拧') and word('衣|布|巾|袖'):put('湿布挤水',word('拧干|拧出|挤出水|拧了拧'),'湿布受力',-9)
    if wet.get(who) and word('起身|抬手|甩袖|迈步|抬脚|上岸|站起|挪动'):
     put('水滴',word('起身|抬手|甩袖|迈步|抬脚|上岸|站起|挪动'),'残水',-16+wet[who],.22,threshold=62,切片='单次')
     wet[who]-=1
    if word('放下木箱|卸下木箱|木箱落地|放下箱子'):put('木箱轻放',word('放下木箱|卸下木箱|木箱落地|放下箱子'),'接触木箱',-6)
    if amount>=70 and not re.search('死寂|静悄悄|空无一人|寂静|空荡|安静|冷清|荒废|无人',raw):
     for rx,k,pan,duration in [('集市|市集|码头|货摊|搬货|摊贩','木箱轻放','52>38',.8),('麦田|麦浪|稻田|草原|草丛|草坡','草浪起伏','-46>31',3.4),('客栈|酒馆|茶馆|茶楼','碗筷','-54',1.23)]:
      a=word(rx)
      if a and tick-last.get(k,-999)>210 and not (k=='碗筷' and any(n=='酒杯轻碰' for n,o in fx())):
       put(k,a,'后景生活',-14 if busy else -12,.56,pan,景别='后景',时长=duration,切片='单次' if k=='碗筷' else '原样')
    for rx,k in [('冰封|急冻|冻住|冻结','薄冰蔓延'),('震塌|砸穿|轰塌|山崩|地动山摇','碎石滚落'),('狂风卷起|气浪横扫|爆炸|震天巨响','鸟群惊飞')]:
     a=word(rx)
     if not a or tick-last.get(k,-999)<110:continue
     if k=='鸟群惊飞' and (not animals or not re.search('林|树|鸟|鸽',raw)):continue
     if k=='薄冰蔓延' and not re.search('湖|河|溪|池|水面|潭',raw):continue
     if not any(n in ('冰川断崩','山体垮塌','城垣倾覆','万里冰封') for n,o in fx()):put(k,a,'环境反馈',-13,1.06,'35>72',景别='后景')
  for e in q[:]:
   b,k,o=e
   if b!='SFX' or not auto(o):continue
   a=o.get('锚','')
   if a and (re.search('像一|仿佛|好似|宛如|如同|还没推开|没有开门',a) or k in ('开门','木轴吱呀','门把转动') and re.search('还没推开|未开门|没有打开|没开门',raw)):q.remove(e);continue
   if k=='木轴吱呀' and not re.search('吱|轴|嘎|门扇',raw):q.remove(e);continue
   if k in ('呼吸','NSFW/贴耳呼吸') and re.search('sigh|breath|pant|喘',spoken[i]):q.remove(e);continue
   if k in PROPS.values() and who and PROPS.get(items.get(who))==k and '取样' not in o:o.setdefault('印记','随身'+str(who))
   if space and step(k) and re.search('屋里|屋内|门后|门外|隔壁|楼上',p) and ('脚步' in p and (a in ('脚步声','急促','脚步') or o.get('遮挡'))):
    o.update(遮挡='楼上' if '楼上' in p else '隔墙')
    if '急促' in p:o.update(间隔=.245,移动='走近',连击=3)
   if k in WEAR and (speaker or mix.get('焦点')=='对白') and not o.get('_life8') and '震袖'!=k:o['增益']=max(-24,min(o.get('增益',0),-12))
  # Never delete explicit edits. Same-take flams are only pruned within one action.
  seen=[]
  for e in sorted([e for e in q if e[0]=='SFX'],key=lambda e:bool(auto(e[2]))):
   _,k,o=e;a=o.get('锚','');at=(max(0,p.find(a))*.215 if a else 0)+o.get('偏移',0)
   family='布' if k in WEAR else '步' if step(k) else k
   if auto(o) and any(family==f and abs(at-x)<.32 for f,x in seen):q.remove(e);continue
   seen.append((family,at))
 for a,j in aliases.items():
  record=state.setdefault(a,{})
  if j in items:record['carry']=items[j]
  else:record.pop('carry',None)


def window_filter(y,t,actions,offset,sr):
    import numpy as np
    from scipy.signal import lfilter
    if not len(y):return y
    initial=t.get('_closed8',float(not actions[0][1]) if actions else 0.)
    goal=t.get('_target8',initial)
    z=np.empty(len(y),'f');pos=0
    for at,closed in list(actions)+[(offset+len(y),None)]:
        end=max(pos,min(len(y),at-offset))
        if end>pos:
            z[pos:end]=goal+(initial-goal)*np.exp(-np.arange(1,end-pos+1,dtype='f')/(.285*sr))
            initial=float(z[end-1]);pos=end
        if closed is not None:goal=float(closed)
    t['_closed8']=goal if abs(initial-goal)<.001 else initial
    t['_target8']=goal
    low=lfilter([.23],[1,-.77],y,axis=0)
    return (y+z[:,None]*(.64*low-y)).astype('f')

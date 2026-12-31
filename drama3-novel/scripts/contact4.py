import re
from footstage import floorpat,FLOORS,generic,neg,generated
motion=re.compile('踏出一步|迈出一步|踏出|迈出|踩上|踩到|踩着|跑向|走到|走进|走出|走来|走向|走下|走过|冲上|冲下|冲过|冲进|冲出|冲来|往前冲|冲了上去|抢步突进|抢步上前|抢步|朝前急冲|向前冲|前冲|冲上前|冲了出去|冲了过来|突进|冲刺|冲向|飞奔|狂奔|奔向|疾奔|疾冲|疾步|快步|小跑|奔跑|缓步|踱步|蹑手蹑脚|一步步|慢慢走|走近|走远|走上|跑上|跑进|跑过|走过|踏上|踏进|退后|后退')
def cadence(t):
 if re.search('踉跄|负伤|疲惫|虚弱|蹑手蹑脚|小心翼翼|迟疑|犹豫|缓步|踱步|慢慢|一步步往后',t):return .65
 if re.search('惊慌|逃命|暴怒|狂奔|冲刺|拼命|急冲|疾冲',t):return .216
 if re.search('跑|奔|抢步|突进|冲|慌忙|焦急|急忙|急切|匆忙|疾步',t):return .267
 if re.search('轻快|快步|兴奋',t):return .35
 return .46
def apply(out,parts,ids,actors,amount,available,aliases):
 ground='';prev='';feet={};who=0
 for i,p in enumerate(parts):
  if ids[i]:continue
  q=out.setdefault(str(i),[]);opt=next((o for b,k,o in q if b=='MIX'),{})
  if re.search('翌日|次日|与此同时|天亮了|数日后|另一边|转眼间',p):ground='';prev=''
  if opt.get('静默') or opt.get('动作')=='关闭' or re.search('悄无声息|无声无息|屏住呼吸',p):continue
  def drop(keys):
   q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in keys and generated(e[-1]))]
  def emit(k,anchor,db=-5,pan='0',delay=0,depth='中景',**params):
   if not anchor or p.count(anchor)!=1 or not available(k):return
   if any(b=='SFX' and key==k and (not generated(o) or o.get('锚')==anchor) for b,key,o in q):return
   if sum(o.get('连击',1) for b,key,o in q if b=='SFX')+params.get('连击',1)>16:return
   q.append(['SFX',k,dict(锚=anchor,增益=db,声像=pan,偏移=delay,景别=depth,_f6='材质拟音',**params)])
  # Avoid cartoon reaction stings on ordinary dialogue and narration.
  if not re.search('搞笑|滑稽|尴尬|喜剧|汗颜|冷笑话',p):
   q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in ('汗颜','惊讶','搞笑') and e[-1].get('_model'))]
  if not re.search('拳头|拳击|一拳|出拳|挥拳|拳锋|重拳|拳脚|拳风|拳砸',p):drop({'拳击'})
  if '碎光' in p and not re.search('金属|断剑|断刀|断裂',p):drop({'金属断裂'})
  if '水墙' in p and '土墙' not in p:drop({'土墙升起'})
  if re.search('山石震颤|石壁颤动|岩石震动',p) and not re.search('崩裂|碎裂|炸碎|裂开|山崩',p):drop({'岩石崩裂'})
  if re.search('木板|木桥|栈道|木地板|木阶',p):drop({'木轴吱呀'})
  if re.search('抹去|擦掉|擦去|擦了擦|抹了抹',p) and re.search('水珠|脸|面颊|额头|汗水|眉心|泪水',p):
   drop({'水滴','水波轻漾','水花','袖口轻擦','衣料轻动','布衣摩擦'})
  if re.search('挥剑|横斩|斩出|挥刀',p) and not re.search('出鞘|拔刀|拔剑',p):drop({'拔刀','利剑出鞘'})
  if re.search('水珠|水滴|滴水|箭矢|剑气|目光|光线|火球',p) and not motion.search(p):drop(generic|{k for b,k,o in q if k.startswith('赤足·')})
  if re.search('水珠|水滴|滴水',p) and re.search('破空|眉心|钉进|射出|穿过|弹出',p):
   drop({'拳击','暗器飞出','水滴','水箭破空','水箭命中','水波轻漾'})
  if re.search('水墙|水球|江水|巨浪|水柱|海啸',p) and re.search('升起|冲天|倒流|吞没|炸开|横扫|拔地|爆开|掀起',p):
   drop({'水柱升腾','水墙推进','水压爆裂','水浪'})
   if '水球' in p:drop({'爆炸','树枝折落','鸟群惊飞'})
  if '潮汐蓄势' in [k for b,k,o in q] and re.search('江水|大江|汪洋|巨浪|海啸|水墙|洪水',p) and available('逆潮蓄压'):
   for e in q:
    if e[1]=='潮汐蓄势' and generated(e[2]):
     e[1]='逆潮蓄压';e[2].pop('取样',None);e[2].pop('时长',None)
     e[2].update(增益=-4,偏移=-.42,景别='中景',切片='原样')
  # Resolve each contact separately, including a change of ground in one sentence.
  for frag in re.finditer('[^，。！？；：]+',p):
   c=frag[0];at=frag.start()
   if neg.search(c) or re.search('如同|犹如|未曾|好像|将要|不肯|并非|未及|似乎|不让|并不|禁止|欲要|正准备',c):continue
   names=sorted((c.find(a),j) for a,j in aliases.items() if a in c)
   if names:who=names[0][1]
   elif re.match('另一人|士兵们|众人|路人|陌生人',c):who=0;feet.pop(0,None)
   if re.search('赤着脚|光着脚|赤脚|赤足|光脚|脱下鞋',c):feet[who]='赤足'
   if re.search('穿上.{0,3}鞋|穿着.{0,3}鞋|穿上.{0,3}靴',c):feet[who]='鞋'
   f=floorpat.search(c);m=motion.search(c) or (re.search('穿过|经过',c) if f and not re.search('水|风|光|箭|剑气|弹|飞|石子',c) else None)
   if f and (m or re.search('脚下|站在|踏在|踩在|铺着|地面|桥面|地上|身处',c)):ground=FLOORS[int(f.lastgroup[1:])][0]
   if m and not re.search('骑|飞身|御剑|凌空|掠空|腾空|悬空|飞行|扑翅|巨浪|海水|水流|人潮|剑光|火焰|箭矢|光束|劲气|马蹄|离地|脚不沾地',c):
    mood=p[max(0,at-9):frag.end()]+(prev[-12:] if not names and at<4 and re.search('他|她|随即',c[:2]) else '');gap=cadence(mood)
    mat=ground
    if not mat and re.search('脚下.{0,2}木板',p[frag.end():frag.end()+12]):mat='木板'
    bare=feet.get(who)=='赤足'
    existing=[e for e in q if e[0]=='SFX' and (e[1] in generic or e[1].startswith(('赤足·','皮靴·','布鞋·','皮鞋·')) or e[1].endswith('冲步'))]
    slot='赤足·'+mat if bare and mat else {'木板':'木板冲步' if gap<=.3 else '木地板脚步','实木':'木地板脚步','甲板':'木地板脚步','石板':'石板脚步','草地':'草地脚步','雪地':'雪地脚步'}.get(mat,'')
    if not bare:
     slot={'金属板':'金属冲步','碎石':'碎石冲步','浅水':'涉水冲步','土路':'土路冲步','干沙':'干沙冲步','湿沙':'湿沙冲步','湿木板':'木地板脚步','湿石板':'石板脚步','地毯':'地毯冲步','厚地毯':'地毯冲步','水泥':'石板脚步','大理石':'石板脚步','木楼梯':'木地板脚步'}.get(mat,slot)
     if mat and not slot:
      drop(generic);existing=[e for e in existing if e in q]
    if not any(not generated(e[-1]) for e in existing):
     if gap<=.3:drop({'抢步突进'})
     found=False
     for e in existing:
      if e[-1].get('锚') and e[-1]['锚'] not in c and p.count(e[-1]['锚'])==1:continue
      o=e[-1];found=True
      if slot and available(slot) and (e[1] in generic or e[1]=='赤足·硬地' or e[1].startswith('赤足·') and not bare):
       e[1]=slot;o.pop('取样',None)
      if o.get('连击',1)>1:o['间隔']=gap
      elif gap<=.35 and not re.search('一步|一下|一脚',c) and sum(z.get('连击',1) for b,k,z in q if b=='SFX')<=14:o.update(连击=3,间隔=gap)
      if gap<=.30:o['增益']=-3
     if not found and (gap<=.35 or mat) and amount and not re.search('御剑|腾空|悬空|凌空|骑马|骑着|飞行|脚不沾地',p[:frag.end()]):
      if not slot:slot='脚步' if not mat else ''
      if slot and available(slot):
       n=1 if re.search('仅一步|只一步|出一步|迈一步|一脚',c) else 2 if '两步' in c else 4 if re.search('狂奔|疾奔|逃命',c) else 3
       emit(slot,m[0],-3 if gap<.32 else -7,'-35>14' if gap<.32 else '-15',0,'前景',连击=n,间隔=gap,移动='远离' if re.search('离开|走远|后退|退后|逃离',mood) else '走近',切片='单次')
   if (draw:=re.search('拔剑|拔出.{0,3}剑|长剑出鞘|利剑出鞘|抽剑出鞘',c)) and available('利剑出鞘'):
    drop({'拔刀','剑鞘轻碰','剑鸣'});emit('利剑出鞘',draw[0],-2,'-26>27',-.04,'前景',质感='清脆')
   if not amount:continue
   water=bool(re.search('水珠|水滴|滴水|水弹',p[max(0,at-24):frag.end()]))
   if water and re.search('破空|射出|弹出|攻击|穿过|钉进|击中|打在|破风|击穿|射向|袭来',p) and (a:=re.search('水珠破空|水滴破空|水珠射出|弹出水珠|水珠疾射|水弹射出|第[二三四五六]滴水?',c)):
    emit('水珠弹射',a[0],-3,'-49>42',-.05,'前景')
   if water and re.search('眉心|面颊|脸颊|皮肤|额头|脸上|手背|胸口',c) and (a:=re.search('打在|击中|打中|击在|拍在|撞在',c)):
    emit('水珠拍肤',a[0],-4,'24',.07,'前景')
   if water and '木' in c and (a:=re.search('钉进|击中|打在|撞上',c)):emit('水珠击木',a[0],-4,'30',.08,'前景')
   if '水花四溅' in c and re.search('水珠|剑锋',p):drop({'水花'});emit('水刃连击','水花四溅',-4,'35>-29',-.15)
   if re.search('倒流|翻涌|卷起|升起|倒卷|掀起',c) and (a:=re.search('江水|大江|潮水|海水|巨浪|水墙',c)):
    if not any(k=='江潮拔起' for b,k,o in q):emit('江潮拔起',a[0],-5,'-15>15',-.18)
   if '水柱' in c and (a:=re.search('冲天而起|拔地而起|喷涌|腾起|升起',c)):emit('水柱喷涌',a[0],-3,'-16>20',-.28)
   if re.search('水墙|海啸|巨浪|洪峰',c) and (a:=re.search('横扫|吞没|席卷|压下|碾压|扑来|砸下',c)):
    if not any(k=='洪峰碾压' for b,k,o in q):emit('洪峰碾压',a[0],-3,'-32>30',-.33)
   if re.search('水球|水墙|巨浪|水龙|水幕',c) and (a:=re.search('炸开|爆裂|爆开|崩碎|爆散',c)):emit('浪爆回落',a[0],-3,'12',-.06)
   if re.search('射|出|击|掷|飞|劈|扑|袭|斩|炸|砸|轰|崩|爆|掠|贯|破空',c) and not re.search('蓄力|尚在|将要|准备|凝聚',c):
    for rx,key in [('火球|炎弹|火弹','焰弹飞袭'),('冰箭|霜箭|冰锥','霜箭疾射'),('雷法|雷霆|天雷|雷电','雷法轰击'),('风刃|风刀','疾风刃'),('岩枪|岩弹|岩刺|岩石爆','岩爆冲击'),('水箭|水矢','水箭破空')]:
     if a:=re.search(rx,c):
      drop({'魔法冲击','施法',a[0]});emit(key,a[0],-5,'-33>34')
      if key=='水箭破空' and (hit:=re.search('击中|打中|击碎',c)):emit('水箭命中',hit[0],-5,'26',.1)
      break
  prev=p



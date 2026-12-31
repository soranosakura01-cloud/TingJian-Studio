"""Escalate real large releases, not ordinary spells, dialogue or predicted damage."""
import re
import combat_scene as cs
NAMES='洪涛覆海 九霄雷劫 焚天火海 极寒冰崩 飓风吞天 地脉崩裂 万剑裂空 圣光裁决 深渊吞噬 禁咒爆发 拳掌撼岳 巨爆震天 巨物掠空'.split()
PRE={k:k+'·蓄势' for k in NAMES[:11]}
ALL=set(NAMES)|set(PRE.values())
TRIGGER=re.compile(cs.BIG.pattern+'|禁术|开大|奥义|神罚|最终一击|绝杀|最强一击|惊天动地|山崩地裂|排山倒海|遮天蔽日|铺天盖地|毁天灭地|万丈|百丈|千丈|滔天|海啸|整条[江河]|整片海|整座山|天地变色|天地震颤|陨石雨|万剑|剑雨|剑海|洪峰|雷劫|雷海|末日|核爆|烈焰风暴|火海|天火|冰封千里|惊天一剑|惊天一掌|惊天一拳|倾天|巨型|巨大的?(?:陨石|火球|水龙|冰锥|爆炸)|最后一击|万千道|天降陨石|大爆炸|龙卷风|黑洞|震碎山|一剑开天|焚天|陨星')
ACTION=re.compile(cs.CAST.pattern+'|从天而降|砸了下来|劈成两半|轰成碎片|齐射|相撞|碰撞|砸下|炸裂|引爆|爆炸|砸落|砸下|砸向|劈下|挥出|挥下|打出|击出|拍出|挥落|劈开|横扫|轰击|震碎|卷起|腾空而起|拔地而起|拔起|倒卷|扑向|碾压|降下|落下|坠下|降临|吞没|吞噬|咆哮着|席卷|崩落|倾覆|冲天而起|压下|冲出|迸发|轰下|齐发|轰鸣而至|呼啸而下|当空斩落|砸穿|贯穿|释放|爆发|斩落|轰穿|出手|一剑开天')
DENY=re.compile(cs.NEG.pattern+'|招式名|练习|名字叫|传闻|打断|未遂|失败|中断|虚张声势|尚未|即将|取消|还未|险些|欲要|本该|来不及|没来得及|凝而不发|只差|差一点|眼看就要|消息|爆炸性|新闻|提起了|讲述|描述|录像|录影|影像|预告片|照片|图纸|说起|脑补|吹嘘|不曾|不能|无意|尚在|并非')
SWIFT=re.compile('偷袭|瞬发|猝然|猝不及防|毫无征兆|毫无预兆|突然|冷不防|弹指间|瞬间')
MISS=re.compile('落空|擦身而过|擦肩而过|从.{0,5}身侧掠过|躲过|闪开|没有击中|打偏|掠过头顶')
KIND=['海啸|洪峰|浪涛|江水|汪洋|潮汐|江河|水龙|水系|水墙|水柱|水幕|江潮|巨浪|海浪|海水|滔天大浪|洪水|整条江|水法|水刃','雷|闪电|电弧','火|焰|熔岩','冰|霜|极寒|寒潮','飓风|狂风|龙卷|风暴|风刃|风系','山岳|岩石|地脉|土系|陨石|巨岩|岩爆|地震|山崩','剑|刀芒|刀气|刀光|巨刀|斩击','圣光|神光|神罚|圣洁|光柱|光明|天使','暗影|黑暗|幽冥|深渊|黑洞|暗能|魔气|黑雾','法阵|禁咒|魔法|灵力|法术','拳|掌|内劲|真气|重锤|巨锤','爆炸|引爆|大爆炸|核爆|炸药']
def kind(text):
 # Prefer the actual spell in the releasing clause to background weather.
 targets=[]
 for k,r in zip(NAMES,KIND):
  for m in re.finditer(r,text):
   weak=m[0] in ('法阵','禁咒','魔法','灵力','法术','爆炸','拳','掌','暗','真气')
   if m[0]=='掌' and text[m.end():].startswith(('心','中','上','间')):continue
   targets.append((not weak,m.end(),len(m[0]),k))
 if targets:return max(targets)[-1]
 return ''
ATTACK=set('魔法冲击 破势爆发 雷法轰击 雷击 火球 火焰 风刃 剑气 剑阵 岩爆冲击 水柱喷涌 水压爆裂 洪峰碾压 江潮拔起 魔力过载 爆炸 冲击波 灵压震荡 低频冲击 焰弹飞袭 焰弹爆裂 圣光降临 空间撕裂 地震 轰鸣 轻剑快切 重刃横扫 出拳破风 拳掌闷击 震地余波'.split())
PRESET=cs.CHARGE|{'灵力汇聚','能量上升','逆潮蓄压'}
def route(out,parts,ids,amount,available):
 last=-99;pending='';lastprep=-99
 for i,p in enumerate(parts):
  q=out.get(str(i),[])
  mix=next((o for b,k,o in q if b=='MIX'),{})
  if mix.get('转场') or i-lastprep>2:pending=''
  if ids[i] or mix.get('动作')=='关闭' or mix.get('静默') or mix.get('距离') in ('心声','隔门'):continue
  raw=re.sub('“[^”]*”|「[^」]*」|『[^』]*』',lambda m:' '*len(m[0]),p)
  def effects():return [(k,o) for b,k,o in q if b=='SFX']
  def pinned(o):return any(x in o for x in ('_desk','_manual_edit','取样','印记','时长','交替','_region')) or o.get('规模') in ('原样','小') or o.get('连击',1)>1
  manual=next(((k,o) for k,o in effects() if k in NAMES or k in ATTACK and o.get('规模')=='大' and not pinned(o)),None)
  if re.search('录像|照片|预告片|影像|招式名|讲述|说起|提起了|传闻|假如|想象|如果|回忆|想起',raw) and not manual:
   q[:]=[e for e in q if not(e[0]=='SFX' and cs.auto(e[2]) and e[1] in ATTACK|PRESET|{'法力残响','鸟群惊飞','树枝折落','山谷余响'})]
   pending='';continue
  if cs.BREAK.search(raw) or re.search('蓄力.{0,6}打断|施法.{0,6}打断|蓄势.{0,6}中断|未能释放|取消了.{0,4}术',raw):
   pending=''
   q[:]=[e for e in q if not(e[0]=='SFX' and cs.auto(e[2]) and e[1] in ATTACK|{'法力残响'})]
   continue
  if not manual and (amount<35 or any(k in ATTACK and pinned(o) for k,o in effects())):continue
  action=None;ctx='';strong=False
  for a in re.finditer('[一-龥]+',raw):
   clause=a[0]
   if DENY.search(clause):continue
   near=re.split('[。！？；]',raw[:a.start()])[-1][-38:]+clause
   if DENY.search(near):continue
   if not TRIGGER.search(near) and not pending:
    following=re.split('[。！？；]',raw[a.end():])[0][:25]
    if not (ACTION.search(clause) and TRIGGER.search(following) and re.search('万丈|千丈|劈成两半|山崩地裂|天地震颤|地动山摇|整座山|震碎山',following) and not DENY.search(following)):continue
    near+=following
   m=ACTION.search(clause)
   if m and (kind(near) or pending or re.search('绝招|大招|杀招|奥义|禁术|绝技|全力一击',near)):
    action=m[0];ctx=near;strong=True
    if re.search('施展|祭出|释放|使出|放出|出手',action) and kind(clause) in ('','禁咒爆发'):
     future=re.split('[。！？；]',raw[a.end():])[0][:40]
     if not DENY.search(future):
      ctx+=future
      act=ACTION.search(future)
      if act:action=act[0]
    break
  if not strong and not manual:
   if DENY.search(raw) and not re.search('准备|正要|将要|即将',raw):
    q[:]=[e for e in q if not(e[0]=='SFX' and cs.auto(e[2]) and e[1] in {'破势爆发','灵压震荡','法力残响'} and e[2].get('锚','') in raw)]
   if TRIGGER.search(raw) and not DENY.search(raw) and re.search('蓄力|蓄势|凝聚|结印|汇聚|攀升|聚气|凝结|积蓄|酝酿',raw):
    pending=kind(raw) or '禁咒爆发';lastprep=i
    if pending in PRE and available(PRE[pending]):
     for e in q:
      if e[0]=='SFX' and e[1] in PRESET and cs.auto(e[2]) and not pinned(e[2]):
       e[1]=PRE[pending];e[2]['切片']='原样';break
   continue
  explicit=manual and manual[0] in NAMES
  target=manual[0] if explicit else kind(ctx or raw) or pending or kind(manual[0] if manual else '') or '禁咒爆发'
  charge=target
  if MISS.search(raw) and not explicit:target='巨物掠空'
  if not available(target):continue
  if not manual and any(k in ATTACK and not cs.auto(o) and k not in ('魔法冲击','破势爆发','灵压震荡','低频冲击','冲击波','震地余波','雷法轰击','爆炸','剑气','火球','岩爆冲击','剑阵','雷击','圣光降临') for k,o in effects()):continue
  if not manual and not any(k in ATTACK for k,o in effects()) and i-last<2 and not TRIGGER.search(ctx):continue
  anchor=action if action and p.count(action)==1 else ''
  match=manual or next(((k,o) for k,o in effects() if k in ATTACK and (not o.get('锚') or o['锚'] in ctx or o['锚']==anchor)),None)
  if not match and not anchor:continue
  if any(k in PRE.values() and not cs.auto(o) for k,o in effects()):
   q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in PRESET and cs.auto(e[2]))]
  if not match and sum(o.get('连击',1) for k,o in effects())>=16:continue
  base=dict(match[1]) if match else {'锚':anchor,'_f6':'招式'}
  if not explicit:
   base.update(规模='大',切片='原样')
   if not match or cs.auto(base):
    base.update(声像='-10>10',增益=-3,景别='前景',偏移=0)
    if anchor:base['锚']=anchor
   else:base.setdefault('增益',-3)
  def related(k,o):
   if match and o is match[1]:return True
   if not cs.auto(o) or pinned(o):return False
   if k in PRESET and (SWIFT.search(raw) or pending):return True
   if k.startswith('借声·') and k[3:] in ('水幕重冲','雷压震空','烈焰卷风','暗流回吸','冰晶穿风') and o.get('锚','') in ctx:return True
   if k=='江潮拔起' and target=='洪涛覆海' and o.get('锚','')!=anchor:return False
   if k not in ATTACK|{'法力残响'}:return False
   return k in ('破势爆发','法力残响','灵压震荡','低频冲击','冲击波') or not o.get('锚') or o['锚'] in (ctx or raw)
  q[:]=[e for e in q if not(e[0]=='SFX' and related(e[1],e[2]))]
  if charge in PRE and not pending and not SWIFT.search(raw) and available(PRE[charge]) and amount>=35:
   prep=next((e for e in q if e[0]=='SFX' and e[1] in PRESET|set(PRE.values())),None)
   if prep and not explicit and cs.auto(prep[2]) and not pinned(prep[2]):
    prep[1]=PRE[charge];prep[2]['切片']='原样'
    q[:]=[e for e in q if e is prep or not(e[0]=='SFX' and e[1] in PRESET and cs.auto(e[2]) and not pinned(e[2]))]
    if prep[2].get('偏移',0)<-1 or prep[2].get('_windup') or prep[2].get('锚')==base.get('锚'):
     prep[2].update(偏移=-2.35,增益=-8)
     if base.get('锚'):prep[2].update(锚=base['锚'],_windup=p.index(base['锚'])<9)
   elif not prep and not explicit and not any(k in PRESET or k==PRE[charge] for j in range(max(0,last+1,i-2),i) for b,k,o in out.get(str(j),[]) if b=='SFX') and base.get('锚') and sum(o.get('连击',1) for k,o in effects())<15:
    q.append(['SFX',PRE[charge],{'锚':base['锚'],'偏移':-2.35,'增益':-8,'切片':'原样','_f6':'招式','_windup':p.index(base['锚'])<9}])
  if explicit:
   q[:]=[e for e in q if not(e[0]=='SFX' and cs.auto(e[2]) and e[1] in PRESET)]
  if target=='巨爆震天':
   q[:]=[e for e in q if not(e[0]=='SFX' and cs.auto(e[2]) and (e[1]=='鸟群惊飞' and '鸟' not in raw or e[1]=='树枝折落' and '树' not in raw))]
  q.append(['SFX',target,base]);out[str(i)]=q;last=i;pending=''



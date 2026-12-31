"""A second pass on narration only. Place exchanges, not a hit for each noun."""
import re
from functools import lru_cache
GROUPS={'身法与拳脚': '抢步突进 侧闪掠身 翻滚卸力 滑步刹停 凌空落步 出拳破风 横踢扫风 拳掌闷击 拳脚截挡 擒拿锁腕 肩靠重击', '兵刃招式': '轻剑快切 重刃横扫 枪尖破风 枪杆震颤 棍锋回旋 并刃架招 刃口滑擦 剑身颤鸣 双刃快连 飞刃擦耳 弓弦弹振 重器抡起', '绝招与余波': '破势爆发 灵压震荡 震地余波 碎屑回落 法力残响', '战斗后景': '远处兵刃 远处拳脚 远处法爆 远处交锋', '招式蓄力': '内劲提气 剑势凝聚 雷能蓄势 烈焰蓄势 冰霜凝结 风压汇聚 潮汐蓄势 岩土蓄势 圣光蓄势 暗能蓄势 法阵蓄势 灵压攀升 蓄力中断'}
GROUPS['兵刃招式']+=' 重兵硬架 破铁重斩'
SLOTS={k for names in GROUPS.values() for k in names.split()}
FAR=set(GROUPS['战斗后景'].split())
CHARGE=set(GROUPS['招式蓄力'].split())-{'蓄力中断'}
MOTION=set('刀锋破空 挥棍 出拳破风 横踢扫风 轻剑快切 重刃横扫 枪尖破风 棍锋回旋 双刃快连'.split())
PARRY=set('重兵硬架 格挡 刀剑碰撞 盾牌格挡 并刃架招 铁盾受击 重兵砸盾 刃擦盾面 刀剑击甲 拳脚截挡 棍棒碰撞 重型武器碰撞'.split())
SPELL=set('破势爆发 魔法冲击 施法 雷击 火球 风刃 剑气 剑阵 爆炸'.split())
NEG=re.compile('没有|并未|并不|没来得及|未能|没能|不曾|并没有|本要|想要|未曾|从来没有|不曾|未及|从未|还没|尚未|尚在计划|本想|打算|险些|差点|将要|即将|正要|企图|准备|如果|假如|要是|倘若|仿佛|宛如|犹如|像是|好似|就像|如同|回忆|想起|听说|据说|梦见|演示图|以为|想象|不敢|不要|不会|禁止|不许|别再|不再|无声|悄无声息|没有发出')
DEF=re.compile('格开|格挡|架住|挡住|拦下|招架|挡下|挡开|架开|被挡|偏转|躲过|避开|避过|闪过|闪开|落空|扑空|未中|擦身|擦过|没打中|没击中|未命中|化解|未碰到')
WILD=re.compile('斩断|劈断|砍断|斩碎|劈碎|斩开|金铁交鸣|兵刃|交战|打斗声|重器|翻滚卸力|地面震颤|碎石纷纷|地动山摇|雷能|电弧|冰霜|运足|拔剑|刀|剑|斧|锤|棍|长枪|枪尖|拳|踢|腿风|扫腿|肘击|掌风|挥掌|一掌|箭|弓弦|飞镖|暗器|战圈|交锋|厮杀|重击|强敌|敌手|对手|出招|杀招|绝技|大招|绝招|蓄力|蓄势|凝聚|汇聚|灵力|法阵|法术|魔力|咒印|雷霆|雷龙|火龙|雷光|火球|冰锥|轰出|轰然|近身搏斗|冲击波|侧身闪|锁腕|肘撞|闪身|发力蹬地|掌击|爆炸声')
FORM=re.compile('凝聚|汇聚|聚拢|汇入|凝成|聚集|凝于|蓄力|蓄势|运足|催动|积蓄|法阵亮起|捏诀|结印|聚气|真气翻涌|吟唱咒文|咒印亮起|掐诀|灵压攀升|气势攀升')
CAST=re.compile('施展(?:出)?(?:绝技|绝招|大招)|祭出(?:杀招|绝招|大招)|放出大招|使出(?:绝技|绝招|杀招)|释放(?:了)?(?:绝招|大招)|轰然爆发|倾泻而下|暴射而出|迸射而出|轰然劈落|轰然落下|轰出|劈落|轰落|爆射而出|轰然炸开|斩出|轰向|席卷而出|喷薄而出|脱手而出|爆发开来|破空而出|呼啸而出|撕裂长空|喷涌而出|释放出去|轰然降下')
BIG=re.compile('绝招|大招|终极|全力一击|禁咒|天崩地裂|绝技|杀招|雷龙|火龙|万剑归宗|漫天剑雨|惊天一击|雷霆万钧|毁天灭地|天罚|天雷|倾尽全力')
BREAK=re.compile('蓄力被打断|打断了?蓄力|强行收功|灵力溃散|法阵熄灭|咒术中断|施法被打断|蓄势被打断|取消施法|强行散去|魔力溃散')
SIDE=re.compile('远方|远处|远端|背景里|身后不远|身后传来|城墙外|谷底传来|另一侧传来|另一边传来|林外传来|远远传来|远远响起|百丈外')
ELEMENT=[('雷能蓄势','雷|电弧|闪电'),('烈焰蓄势','火|熔岩|赤焰|烈焰'),('冰霜凝结','冰|霜|寒气'),('潮汐蓄势','水|潮汐|海浪'),('岩土蓄势','岩|土墙|地脉|岩土|大地'),('风压汇聚','风暴|旋风|狂风|风刃|飓风'),('圣光蓄势','神光|圣光|神圣|光明'),('暗能蓄势','暗|深渊|魔气|黑雾|幽冥'),('剑势凝聚','剑|刀意|刀气'),('法阵蓄势','法阵|魔法阵|咒|术式|符文|结印'),('内劲提气','真气|内力|气海|丹田|内劲|拳|掌')]
def element(text):
 return next((k for k,r in ELEMENT if re.search(r,text)),'灵压攀升')
def auto(o):return o.get('_model') or o.get('_f6') or o.get('_detail')
def decorate(out,parts,ids,amount,space,available):
 if not amount:return
 charged=-9;last='';recent=-9;weapon='';cloth_at=step_at=-10
 for i,p in enumerate(parts):
  q=out.get(str(i),[])
  mix=next((o for b,k,o in q if b=='MIX'),{})
  if mix.get('转场') or re.search('翌日|与此同时|多年后|另一边|次日',p):charged=recent=-9;last='';weapon=''
  if ids[i] or mix.get('动作')=='关闭' or mix.get('静默') or mix.get('距离') in ('隔门','心声'):continue
  raw=re.sub('“[^”]*”|「[^」]*」|『[^』]*』',lambda m:' '*len(m[0]),p)
  fight=bool(WILD.search(raw))
  if not fight and i-recent>1 and not BREAK.search(raw) and not (i-charged<=2 and CAST.search(raw)):continue
  if i-recent>1:weapon=''
  if fight:recent=i
  cap=2 if amount<40 else 4 if amount<65 else 7 if amount<90 else 11
  made=0;far_done=False
  for chunk in re.finditer(r'[\w]+',raw):
   c=chunk[0];start=chunk.start()
   if re.search('只是招式名|招式叫|传说中|招式名叫|要练习|记得当初|未出手|挥剑的念头|挥剑的动作图|挥剑的打算|收起了拳头',c) or NEG.search(c) or re.search('如果|假如|回忆|想象|要是|倘若',raw[:start].split('。')[-1][-20:]):continue
   def add(k,m,delta=0,db=-7,pan='0',tier=1,depth='中景',same=(),**kw):
    nonlocal made
    if not m or made>=cap or amount<({1:1,2:42,3:78}[tier]):return False
    anchor=m[0];a=start+m.start()
    if p.count(anchor)!=1:
     anchor=next((p[a:a+t] for t in range(len(anchor)+1,min(24,len(c)-m.start())+1) if p.count(p[a:a+t])==1),'')
    if not anchor or len(anchor)>24:return False
    if not available(k):return False
    if any(b=='SFX' and (name==k or name in same) and (not o.get('锚') or o['锚'] in c or anchor in o['锚']) for b,name,o in q):return False
    if sum(o.get('连击',1) for b,_,o in q if b=='SFX')+kw.get('连击',1)>16:return False
    opts={'锚':anchor,'偏移':delta,'声像':pan if space else '0','增益':db,'_f6':'招式','_tier':tier,**kw}
    if space:opts['景别']=depth
    if k in SLOTS:opts['切片']='原样'
    q.append(['SFX',k,opts]);made+=1;return True
   def hit(rx):return re.search(rx,c)
   if SIDE.search(c) or (start and SIDE.search(raw[max(0,start-6):start]) and hit('传来|响起')):
    m=hit('刀剑相撞|金铁交鸣|兵刃相交|兵刃|刀剑|剑鸣|打斗声|厮杀声|拳脚|交锋|法术|法爆|爆炸声|爆炸|轰鸣|交战')
    if m and not far_done:
     slot='远处兵刃' if re.search('刀|剑|刃|金铁',c) else '远处拳脚' if '拳脚' in c else '远处法爆' if re.search('爆|法术|轰鸣',c) else '远处交锋'
     if available(slot):
      q[:]=[e for e in q if not (e[0]=='SFX' and auto(e[2]) and e[1] in PARRY|SPELL|{'轰鸣','远处爆炸','树枝折落','山谷余响','金属余震','剑鸣'} and e[2].get('锚','') in c)]
     far_done=add(slot,m,.08,-10,'-47' if '左' in c else '44',1,'后景',FAR|{'远处爆炸'})
    continue
   direction='54>-44' if re.search('从右|右向左|右侧',c) else '-46>48'
   r=hit('木棍|铁棍|长棍|棍|拳|肘|脚踢|踢|腿|重剑|大剑|巨剑|长剑|剑|刀|巨斧|战斧|重锤|巨锤|长枪|枪尖|掌风')
   if r:weapon=r[0]
   # Never use a contact-only sample as the sound of travel.
   if DEF.search(c) or hit('挥拳|出拳|一拳|踢出|横踢|扫腿|刺向|刺出|长枪刺|枪尖直刺'):
    for e in list(q):
     b,k,o=e
     if b!='SFX' or not auto(o) or o.get('锚','') not in c:continue
     if k in ('拳击','踢击','长枪突刺','短刃刺击') and (DEF.search(c) or not hit('中|正中|打在|砸在|踢在|撞上|入|贯穿|刺进|触及')):q.remove(e)
   if hit('连出三拳|连打三拳|三记重拳|一连三拳|连挥三拳'):
    add('出拳破风',hit('连出三拳|连打三拳|三记重拳|一连三拳|连挥三拳'),-.11,-7,'-24>25',1,'前景',MOTION,连击=3,间隔=.29)
    if re.search('拳拳到肉|全都打中|尽数命中|全都命中',p[start:start+len(c)+9]) and not DEF.search(p):
     add('拳掌闷击',hit('连出三拳|连打三拳|三记重拳|一连三拳|连挥三拳'),.04,-6,'12',1,'前景',{'拳击'},连击=3,间隔=.29)
    continue
   cancel=BREAK.search(c)
   if cancel:
    q[:]=[e for e in q if not (e[0]=='SFX' and e[1] in SPELL and auto(e[2]) and e[2].get('锚','') in c)]
    add('蓄力中断',cancel,.04,-7,'-12>18');charged=-9;last='';continue
   prep=FORM.search(c);cast=CAST.search(c)
   if prep and not re.search('瞬发|毫无预兆|猝然',c) and not (cast and cast.start()<prep.start()) and re.search('蓄力|蓄势|灵|法|真气|内力|剑气|剑意|雷|魔|气海|咒|诀|结印|气势|力量|能量|冰霜|火焰|风暴|符文|圣光|暗影|劲气|聚气|掌心|丹田|地脉',c):
    last=element(p[start:start+len(c)+12].split('。')[0]+' '+p[:start][-10:])
    if available(last):
     q[:]=[e for e in q if not (e[0]=='SFX' and e[1] in ('灵力汇聚','能量上升','施法') and auto(e[2]) and e[2].get('锚','') in c)]
    if i-charged>1 and not any(k in CHARGE for b,k,o in q):
     add(last,prep,-.18,-8,'-19>12',1,'中景',CHARGE|{'灵力汇聚','能量上升'})
     if BIG.search(p) and last!='灵压攀升':add('灵压攀升',prep,.38,-14,'16>-10',3)
    charged=i
   if cast and (i-charged<=2 or BIG.search(c)) and not hit('试图|失败|未遂|中断|被打断'):
    if i-charged>2 and not re.search('瞬发|毫无预兆|突然|猝然',p) and not any(b=='SFX' and (k in CHARGE or k in SPELL or k in ('能量上升','灵力汇聚')) and not auto(o) for b,k,o in q):
     if add(element(p[max(0,start-10):start+len(c)+12]),cast,-1.48,-8,'-22>8',1,'中景',CHARGE|{'灵力汇聚','能量上升'}) and start+cast.start()<7:q[-1][2]['_windup']=True
    if not hit('被打断|没能释放|未发出'):
     add('破势爆发',cast,.07,-5,direction,1,'前景',SPELL)
    add('灵压震荡',cast,.24,-10,'0',2,'中景',{'冲击波','低频冲击'})
    if not re.search('地面震颤|地面炸裂|地面龟裂|碎石|残响|余波',p):add('法力残响',cast,.66,-11,'28>-21',3,'后景',{'魔力消散'})
    charged=-9;last='';continue
   m=hit('箭矢擦过|擦耳而过|贴着耳畔|飞刀掠过|飞镖掠过|擦着耳|紧贴耳侧')
   if m and re.search('箭|暗器|飞刀|飞镖|飞刃',p):
    add('飞刃擦耳',m,-.11,-6,direction,1,'前景',{'箭矢破空','暗器飞出'})
   m=hit('弓弦一震|松开弓弦|撒放|松弦|放箭|一箭射出|离弦')
   if m:add('弓弦弹振',m,.02,-8,'-17',1,'前景',{'放箭','弩箭发射'})
   m=hit('抢步|疾冲|踏步突进|欺身|蹬地|踏地而起|一个箭步|箭步上前|纵身扑|猛扑|突进')
   if m and add('抢步突进',m,-.09,-9,'-28>0',1,'前景',{'蹬地发力','奔跑'}):step_at=i
   for rx,k in [('侧身避|侧身闪|闪身|侧闪|翻身避|偏头躲|矮身避|闪避','侧闪掠身'),('就地一滚|翻滚|滚地卸力','翻滚卸力'),('滑退|滑出数步|滑行数丈|滑步|急刹|刹住脚步','滑步刹停'),('双脚落地|落地站稳|凌空落下|落回地面','凌空落步'),('扣住手腕|扣住.{0,3}腕|反扭|锁腕|擒住','擒拿锁腕'),('肩撞|铁山靠|肩膀撞上|肩头撞在','肩靠重击')]:
    m=hit(rx)
    if m:add(k,m,-.04,-8,'22>-14',1,'前景',{'急停擦地','落地'} if k in ('滑步刹停','凌空落步') else ())
   m=hit('连斩两剑|双刀交错|连挥两剑|连劈两刀|双剑齐出|挥拳|出拳|一拳|拳锋|拳风|直拳|勾拳|拳头挥|挥掌|一掌|掌风|扫堂腿|横扫一腿|横踢|鞭腿|踢出|一脚踢|抬腿踢|飞踢|踢向|踢中|踢在|挥剑|挥刀|一剑|一刀|横斩|劈下|斩向|劈向|一剑刺|长枪刺|挺枪|一枪刺|枪尖刺|枪尖直刺|挥棍|抡棍|一棍|挥斧|抡锤|抡起|挥锤|横扫|刺向|刺出|斩出')
   if m and not hit('一脚踢开门|一刀切|一拳大小|一掌宽|一剑之遥|抡起袖|剑拔弩张|一刀两断的决心|一枪击毙|扣动扳机|开枪|一剑未|一剑没|一拳未|一拳没|一拳之隔|一刀未|一刀没'):
    key=m[0]+weapon
    slot=next((k for rx,k in [('两剑|两刀|双刀|双剑','双刃快连'),('拳|挥掌|一掌|掌风','出拳破风'),('腿|踢','横踢扫风'),('锤|斧','重器抡起'),('枪','枪尖破风'),('棍','棍锋回旋'),('刀|重剑|巨剑|大剑','重刃横扫'),('剑|横斩|斩出','轻剑快切')] if re.search(rx,key)),None)
    if slot and not (slot=='枪尖破风' and '刺' not in c and '长枪' not in c and '挺枪' not in c):
     if slot=='枪尖破风' and not hit('刺入|刺中|穿透|贯穿'):
      q[:]=[e for e in q if not (e[0]=='SFX' and e[1]=='长枪突刺' and auto(e[2]) and e[2].get('锚','') in c)]
     add(slot,m,-.125,-6,direction,1,'前景',MOTION|{'连斩','剑气'})
     if i-cloth_at>=2 and not re.search('瞬发|无声',c) and not any(k in ('甲片轻响','震袖','衣料轻动','衣袍摆动','抢步突进','侧闪掠身','袖口轻擦') for b,k,o in q):
      cloth_at=i
      add('甲片轻响' if re.search('甲胄|披甲|铠甲|铁甲',p) else '震袖',m,-.31,-12,'-18',2,'前景',{'震袖','衣袍摆动','甲片轻响','袖口轻擦','衣料轻动','布衣摩擦'})
     if i-step_at>=2 and (start+m.start())>=3 and not re.search('凌空|空中|半空|飞身|侧闪|闪开|滑步|蹬地',p) and hit('重|猛|全力|抡|劈|横扫|踏|冲|进步|迈步|抢攻'):
      if add('蹬地发力',m,-.46,-12,'-25',3,'中景',{'抢步突进','急停擦地','凌空落步'}):step_at=i
   # A landed cut through rigid metal needs an edge, body and short reflected tail.
   sever=hit('(?:斩断|砍断|劈断|劈碎|斩碎|斩开)(?:了)?(?:那|这|一条|粗重的|粗大的|整条|面前的|巨大的|漆黑的|沉重的){0,3}(?:铁链|锁链|铁索|镣铐|铁门|铁盾|铁甲|钢索|精铁|钢板|钢链|铁栅|铁栏|重甲)')
   if sever and not hit('试图|企图|想要|准备|难以|不能|无法|未曾|未能|要斩断|欲斩|仿佛|似乎|好像'):
    add('破铁重斩',sever,-.035,-2,'9',1,'前景',{'金属断裂','心理·Hit重击','重型武器碰撞','破势爆发'})
   guard=hit('格挡|格开|架住|招架|挡住|挡下|架开|挡开|交击|双剑相交|双剑相撞|兵刃相撞|刀剑相撞|刀剑相交|两剑相撞|刀剑相击|剑刃相撞|撞在盾|斩在盾|劈在盾')
   if guard and not hit('没能|未能|没挡住|来不及|挡住去路|挡住视线|挡住阳光|挡住了?风'):
    k='盾牌格挡' if '盾' in c else '拳脚截挡' if re.search('拳|掌|肘|踢|腿',weapon+c) else '棍棒碰撞' if '棍' in weapon+c else '并刃架招' if re.search('剑|刀|刃|枪|斧|锤',weapon+c) else ''
    if k in ('并刃架招','盾牌格挡') and hit('巨斧|重斧|战斧|大斧|巨锤|大锤|重锤|狼牙棒|巨剑|重剑|重刀|重戟') and not hit('试图|企图|想要|准备|难以|不能|无法|未能|仿佛|似乎|好像') and available('重兵硬架'):
     k='重兵硬架'
    if k:
     add(k,guard,.025,-2 if k=='重兵硬架' else -5,'14',1,'前景',PARRY)
     if k=='并刃架招':add('剑身颤鸣',guard,.14,-12,'18',2,'中景',{'剑鸣','金属余震'})
     if '枪' in weapon+c:add('枪杆震颤',guard,.13,-11,'-12',2)
   slide=hit('刃口相擦|剑锋相擦|双刃交错|贴着剑刃|沿着剑身|贴着刀背|剑刃擦过')
   if slide:add('刃口滑擦',slide,.02,-9,'-20>29',1,'前景',{'锋刃刮甲','刃擦盾面'})
   impact=hit('击中|击在|砸中|砸在|打在|打中|轰在|撞上|踢中|踢在|命中|正中|打得|击得|撞在')
   if impact and not DEF.search(c) and not re.search('盔甲|板甲|胸甲|铠甲|锁子甲|护甲',c) and re.search('拳|踢|腿|肘|掌',weapon+c) and hit('胸|腹|下巴|肩|肋|背|脸|腰|对手|敌人|身上|面门|躯干'):
    add('拳掌闷击',impact,.04,-5,'9',1,'前景',{'拳击','踢击','冲撞','肩靠重击','重甲对撞'})
   if impact and hit('盔甲|板甲|胸甲|铠甲|锁子甲|护甲') and not DEF.search(c):add('铠甲撞击',impact,.035,-6,'16',1,'前景',PARRY|{'铠甲撞击','刺穿板甲','箭击板甲','箭击锁甲'})
   ground=hit('大地震动|地面震颤|地面炸裂|地面龟裂|砸在地面|震裂地面|轰击地面|砸中石板|震碎石板|地面塌陷|地动山摇')
   if ground and not hit('砸向地面却'):
    add('震地余波',ground,.14,-9,'0',1,'中景',{'地震','巨锤落地'})
   m=hit('碎石落|石屑纷飞|碎石纷纷|石屑落|碎屑落|石屑飞溅|砂石簌簌|碎石滚落')
   if m:add('碎屑回落',m,.15,-11,'-30>38',2,'中景',{'碎石飞溅'})
  if any(b=='SFX' and k=='剑鸣' for b,k,o in q):
   q[:]=[e for e in q if not(e[0]=='SFX' and e[1]=='金属余震' and auto(e[2]) and any(k=='剑鸣' and o.get('锚')==e[2].get('锚') for b,k,o in q))]
  if any(k in FAR for b,k,o in q):
   q[:]=[e for e in q if not (e[0]=='SFX' and auto(e[2]) and e[1] in ('树枝折落','山谷余响') and not re.search('树枝|枝条|回声|回响|余响',p))]
  if q:out[str(i)]=q



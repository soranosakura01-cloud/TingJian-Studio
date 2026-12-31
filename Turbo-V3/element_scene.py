"""Material, scale and phase for ice and secondary elemental cues."""
import re
GROUPS={'冰系小招': '指尖凝霜 冰针破空 冰针命中 冰刃快斩 薄冰蔓延 冰屑散落', '冰系中招': '冰枪贯风 冰枪重击 冰墙拔起 冰盾成形 冰棱突刺 冰锥连射 寒气冻结 冰牢合拢', '冰系大招': '极寒聚势 万里冰封 冰陨天降 暴雪风域 冰龙咆哮 冰爆震域', '元素补充': '火弹命中 雷弧跳跃 风盾成形 岩刺破土 荆棘缠缚 毒雾喷溢'}
ALL=set(' '.join(GROUPS.values()).split())
BIG=set(GROUPS.get('冰系大招','').split())
DENY=re.compile('未能|没有|并未|还没|尚未|险些|差点|未曾|不曾|想起|回忆|梦见|如果|假如|仿佛|犹如|好似|好像|宛如|如同|听说|想象|提起|说起|传闻|正要|打算|本想|准备|打断|中断|取消|失败|未及|不敢|并非|将要|即将|招式名|无声|练习|凝而不发|没来得及')
RULES=[
('极寒聚势','(?:极寒之力|无尽寒气|冰系禁咒|万载寒气|冰霜之力).{0,8}(?:凝聚|汇聚|蓄势|积蓄|酝酿)|(?:凝聚|汇聚|积蓄).{0,5}(?:极寒之力|冰系禁咒|无尽寒气)'),
('万里冰封','(?:冰封千里|万里冰封|千里冰封)|(?:冰封|冻结|冻住)了?(?:整座|整片|整个|万里|千里|方圆|整条)|(?:整座|整片|整个|方圆|千里|万里|整条).{0,10}(?:冻结|冰封|化为冰原|冻成冰原)'),
('冰陨天降','(?:巨大冰锥|冰陨|冰山|万千冰锥|漫天冰锥|无数冰锥|巨大冰块|巨型冰锥|冰陨石|百丈冰锥).{0,10}(?:落下|坠落|砸下|砸落|砸向|倾泻|降下|从天而降|轰下|呼啸而下)'),
('暴雪风域','(?:暴风雪|冰雪风暴|极寒风暴|暴雪|寒潮|冰风暴).{0,9}(?:席卷|吞没|爆发|肆虐|笼罩|横扫)|(?:召来|释放|唤起|掀起).{0,5}(?:冰雪风暴|暴风雪|极寒风暴)'),
('冰龙咆哮','(?:冰龙|霜龙|冰霜巨龙|寒冰巨龙).{0,8}(?:咆哮|怒吼|长吟|嘶吼|龙吟)'),
('冰爆震域','(?:冰爆|冰核|冰狱|冰莲|冰晶|冰球|冰山|寒冰领域).{0,6}(?:轰然炸开|引爆|轰然爆裂|轰然炸裂|爆散开来)|引爆.{0,5}(?:冰核|冰狱|冰莲|寒冰领域)'),
('冰墙拔起','冰墙|冰壁|冰墙术'),('冰盾成形','冰盾|寒冰护盾|冰晶盾|玄冰盾'),('冰牢合拢','冰牢|冰狱|寒冰囚笼|冰笼'),
('冰棱突刺','(?:冰刺|冰棱|冰锥|冰柱).{0,9}(?:破土|刺出|突起|窜出|拔地|钻出|冒出|冲天而起)'),
('冰锥连射','(?:数枚|数道|数十|一排|一片|几根|三枚|十几|成排|一连串|数根|十枚|多枚|数百).{0,4}(?:冰针|冰锥|冰箭|冰棱).{0,7}(?:射|飞出|掠|扑向|划破|袭来)|(?:冰针|冰锥|冰箭|冰棱).{0,6}(?:连射|齐射|齐发|连发|接连射出)'),
('指尖凝霜','(?:指尖|掌心|手心|剑尖|指间|掌中).{0,8}(?:凝霜|凝出|结霜|凝聚|凝成|浮现|凝结|结出).{0,5}(?:冰|霜)|(?:指尖|剑尖|掌心).{0,4}(?:凝霜|结霜)|(?:冰针|冰晶|冰锥|寒霜).{0,8}(?:凝结|凝聚|成形|凝成)'),
('冰刃快斩','(?:冰刃|冰剑|霜刃|寒冰剑|冰刀).{0,8}(?:挥|斩|劈|掠|划破|扫|切|破空)|(?:挥|斩|劈|甩).{0,5}(?:冰刃|冰剑|霜刃|冰刀)'),
('薄冰蔓延','(?:薄冰|霜花|寒霜|冰霜|冰纹|白霜).{0,8}(?:蔓延|爬上|爬满|覆盖|扩散|铺开|凝结)|(?:结出|覆上|凝出).{0,5}(?:薄冰|白霜|霜花)'),
('冰屑散落','(?:冰屑|冰渣|碎冰|冰晶碎片).{0,8}(?:飞溅|落|散|四溅|纷飞|迸)'),
('寒气冻结','(?:寒气|寒流|冰霜|寒冰|冰雾).{0,10}(?:冻住|冻结|冰封|封住|冻成)|(?:双腿|双脚|脚踝|手臂|水面|湖面|河面|地面).{0,7}(?:被冻住|冻结|冰封|结冰)'),
('火弹命中','(?:火球|火弹|焰弹).{0,8}(?:击中|命中|撞上|炸开|炸裂|砸中)'),
('雷弧跳跃','(?:电弧|雷弧|电火花).{0,5}(?:跳动|跳跃|闪烁|窜动|游走|迸射)'),
('风盾成形','(?:风盾|风墙|风之屏障).{0,6}(?:升起|成形|展开|凝成|浮现)|(?:撑起|展开|凝出).{0,4}(?:风盾|风墙)'),
('岩刺破土','(?:岩刺|石刺|地刺|石锥).{0,8}(?:钻出|刺出|拔地|破土|窜出|冒出|突起)'),
('荆棘缠缚','(?:荆棘|藤蔓|树藤).{0,8}(?:缠住|缠绕|捆住|束缚|绞紧|缠上)'),
('毒雾喷溢','(?:毒雾|毒气|毒烟).{0,7}(?:喷出|喷涌|溢出|逸出|喷薄)|(?:喷出|释放).{0,4}(?:毒雾|毒气)')]
RULES=[(k,re.compile(rx)) for k,rx in RULES]
PROJECT=re.compile('冰枪|冰矛|冰戟|冰锥|冰针|冰箭|冰弹|冰刺|冰棱|霜箭')
FLY=re.compile('射出|甩出|掷出|掷向|刺向|射向|破空|飞向|飞出|掠过|呼啸|激射|疾射|飞射|袭来|打出|弹出|脱手|穿空')
HIT=re.compile('击中|命中|撞上|撞在|击穿|贯穿|刺入|扎进|钉入|钉在|扎入|刺中|砸中|洞穿|打在|撞碎|击碎')
CONFLICT=set('暗器飞出 内劲提气 爆炸 巨爆震天 冰裂 冰冻 冰锥 冰霜凝结 冰剑破空 霜箭疾射 借声·冰晶穿风 冰川断崩 法盾升起 魔法冲击 破势爆发 灵压震荡 震地余波 低频冲击 法力残响 箭矢破空 极寒冰崩 极寒冰崩·蓄势 飓风吞天 飓风吞天·蓄势 地脉崩裂 地脉崩裂·蓄势 洪涛覆海 洪涛覆海·蓄势 禁咒爆发 禁咒爆发·蓄势 蓄力中断'.split())
def route(out,parts,ids,amount,available):
 if amount<1:return
 for i,p in enumerate(parts):
  if ids[i] or not re.search('冰|寒|冻|霜|雪|火球|焰弹|火弹|雷弧|电弧|电火花|风墙|风盾|风之屏障|岩刺|石刺|地刺|石锥|藤蔓|荆棘|树藤|毒雾|毒气|毒烟',p):continue
  q=out.get(str(i),[])
  if any(b=='MIX' and (o.get('动作')=='关闭' or o.get('静默') or o.get('距离') in ('心声','隔门')) for b,k,o in q):continue
  def auto(o):return (o.get('_model') or o.get('_f6') or o.get('_detail')) and not any(z in o for z in ('_desk','_manual_edit','取样','印记','_region'))
  raw=re.sub('“[^”]*”|「[^」]*」|『[^』]*』',lambda m:' '*len(m[0]),p)
  # Generated labels only survive if backed by an action. Preserve manual labels.
  q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in ALL and auto(e[2]))]
  hits=[];last='';prior=0
  for cm in re.finditer('[一-龥]+',raw):
   line=cm[0]
   if DENY.search(line) or re.search('未发|未出|并没|还未|来不及|差一点|无法|回想|提到|试图|不曾|未曾|没能|尚在|传说|喊道|说道|提议',line):last='';continue
   def record(k,m):
    if not available(k):return
    a=m[0];pos=cm.start()+m.start()
    if len(a)>24 or p.count(a)!=1:return
    hits.append((k,a,pos,line))
   found=False
   cracked=re.search('(?:冰墙|冰壁|冰盾|冰牢|冰层|冰川|冰山).{0,5}?(轰然破碎|崩塌|彻底碎裂|破碎|崩碎|粉碎|裂开|碎裂|崩裂|裂纹|裂缝)',line)
   if cracked and not re.search('没有|未破|不曾|未能|未碎|不碎|没碎|并未|未曾|未见|毫无|并没|完好|未被',line):
    small=re.search('一丝|裂纹|裂缝|细微|一角|细小|一小块|仅仅|只裂|一道缝',line) or cracked[1]=='裂开' and not re.search('轰然|整面|彻底|两半',line)
    name='灵壁细裂' if small else '冰川断崩' if re.search('冰山|冰川|整面|整座|轰然|整片|百丈|巨大|巨型|地动山摇',line) else '冰裂'
    record(name,cracked)
    continue
   for k,rx in RULES:
    m=rx.search(line)
    if not m:continue
    if k in ('冰墙拔起','冰盾成形','冰牢合拢'):
     rise=re.search('升起|隆起|立起|撑起|升腾|拔地|凝出|凝成|成形|竖起|筑起|展开|浮现|结成|合拢|闭合|围住|升了起来|凝成|召出|唤出|竖立起来|拔起',line)
     if not rise:continue
     m=rise
    if k in BIG and re.search('尝试|预备|尚在|蓄势待发|欲要|蓄力中',line):continue
    if k=='万里冰封' and line in ('万里冰封','冰封千里','千里冰封'):continue
    record(k,m);found=True;break
   subj=PROJECT.search(line)
   if subj:last=subj[0]
   if (not found or k=="指尖凝霜") and last and (subj or re.match('^(?:随即|随后|旋即|径直|狠狠|瞬间|猛然|直直|准确地|正中|直接|又)?(?:击中|命中|撞在|钉在|贯穿|破空|刺入|扎进|射出|飞出|射向|洞穿)',line) and not re.search('[。！？；]',raw[prior:cm.start()])):
    heavy=last in ('冰枪','冰矛','冰戟')
    fly=FLY.search(line);hit=HIT.search(line)
    if fly:record('冰枪贯风' if heavy else '冰针破空',fly)
    if hit and not re.search('落空|擦过|躲开|避开|没能|未击中|未命中|未曾|未能|不曾|未打中|险险',line):record('冰枪重击' if heavy else '冰针命中',hit)
   prior=cm.end()
   if not subj:last=''
  used=set()
  for k,a,pos,line in hits:
   if len(used)>=(3 if amount>=70 else 2) or k in used:continue
   conflicts=CONFLICT if k not in GROUPS['元素补充'].split() else set('火球 火焰 焰弹飞袭 雷击 电流 闪电 风刃 旋风 土墙升起 岩爆冲击 藤蔓生长 毒雾 爆炸'.split())
   def related(e):
    b,name,o=e
    if b!='SFX' or name not in conflicts|ALL|{"灵壁细裂"}:return False
    if name in used:return False
    anchor=o.get('锚','')
    return not anchor or anchor in line or a in anchor
   if any(related(e) and not auto(e[2]) for e in q):
    q[:]=[e for e in q if not (related(e) and auto(e[2]))]
    continue
   if sum(o.get('连击',1) for b,n,o in q if b=='SFX')>=15:break
   q[:]=[e for e in q if not (related(e) and auto(e[2]))]
   opts={'锚':a,'切片':'原样','增益':-6 if k in ('灵壁细裂','冰屑散落','薄冰蔓延','指尖凝霜','极寒聚势') else -2,'_f6':'元素'}
   if k not in ('冰针命中','冰枪重击','冰针破空','冰枪贯风'):
    moment=re.search('凝出|结霜|凝霜|挥出|横斩|拔地|刺出|蔓延|散落|飞溅|合拢|齐射|冻结|冻住|汇聚|冰封|从天而降|席卷|咆哮|轰然|击中|跳跃|展开|破土|缠住|喷出',a)
    if moment and p.count(moment[0])==1:opts['锚']=moment[0]
   if k in BIG and k!='极寒聚势' or k=='冰川断崩':opts['规模']='大'
   if k=='冰裂':opts.update(规模='小',时长=.54)
   if k in ('冰枪贯风','冰针破空','冰刃快斩'):opts['声像']='-42>38'
   q.append(['SFX',k,opts]);used.add(k)
  if q:out[str(i)]=q


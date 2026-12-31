"""Text-only second pass. No audio I/O apart from the caller's lazy availability check."""
import re,hashlib
from footstage import neg,generic
CLOTH={'震袖','袖口轻擦','衣袍摆动','衣料轻动','衣料摩擦','布衣摩擦','转身'}
BELLS={'银铃','金铃','琉璃铃','水晶铃','陶瓷风铃','小铜铃','铜风铃','铝风铃','铃铛','黄铜手铃'}
# Lower rank wins. Manual, S (story), A (signature), B (contact), C (response), D (decoration).
DENY=re.compile(neg.pattern+'|未能|即将|将要|好像|宛如|犹如|本想|似乎|假装|假设|本可以|若是|从来没|没来得及|不曾|并没有|还未|并非|并无|没有|毫无|如同|听不到|没响|不响|无声|禁止')
WIND=re.compile(r'(?:寒风|狂风|阵风|冷风|一阵风|夜风|风声|微风|疾风|朔风|暖风|风|箭矢|羽箭|利箭|箭光|剑气|剑光|目光|视线|气流|阳光|光线|月光|水流|声音|幽灵|幽魂|灵体|思绪|影子|光束|闪电|雨滴|泪水)(?:忽然|轻轻|迅速|呼啸着?|悄然|从.{0,5})?(?:穿[过透]|掠过|划过|吹过|扫过|拂过|越过|落地)')
MOTION=re.compile('奔跑|冲向|起身|疾奔|快步|急停|转身|回身|转过身|跃起|落地|跳下|迈步|踏上|走进|走过|走出|走上|走来|走去|走向|跑[来去]|举手|挥手|抬手|抬起手|摇头')
# Material sound rather than a generic impact. Patterns require a transition or a real sound.
FX={
'暗影侵蚀':'暗影侵蚀|黑暗吞噬|黑雾侵蚀','深渊低鸣':'深渊.{0,5}(?:低鸣|低吼|轰鸣)','空间腐化':'空间.{0,3}腐化','圣光降临':'圣光(?:降临|落下|洒下|迸发)','圣印激活':'圣印.{0,3}(?:激活|亮起|闪耀)','空灵共鸣':'圣光共鸣|空灵.{0,2}共鸣',
'水柱升腾':'水柱(?:封死|喷涌|升腾|冲天|冲起|腾起|升起|暴起)|(?:腾起|喷出|升起).{0,6}水柱','水墙推进':'水墙.{0,5}(?:推进|压来|涌来|拍下|扑来|碾压|横扫)|水墙逼近','水流旋转':'(?:漩涡|水流).{0,4}(?:形成|旋转|卷起|盘旋)|水涡骤起','水压爆裂':'水(?:压|柱|球|墙|面).{0,4}(?:爆裂|炸开|炸裂|爆开)','魔力涟漪':'魔力涟漪|法阵荡开',
'空间撕裂':'撕裂空间|空间撕裂|虚空裂开|撕开虚空','空间扭曲':'空间扭曲|空间畸变|虚空扭曲','空间折叠':'折叠空间|空间折叠','裂缝闭合':'裂(?:缝|隙).{0,3}(?:弥合|闭合|合拢)','意识入侵':'意识入侵|侵入.{0,4}识海','精神震荡':'精神震荡|神魂剧震|识海震荡','眩晕':'天旋地转|一阵眩晕','幻觉':'陷入幻觉|幻境降临|幻象浮现',
'丝线缠绕':'(?:丝线|细索|细线).{0,3}(?:缠住|缠绕|卷住|勒紧)','锁链收紧':'(?:锁链|铁链).{0,4}(?:收紧|绷紧|勒紧)','能量禁锢':'能量禁锢|禁锢生效|封印落下','魔力过载':'魔力过载|能量失控|魔力失控','魔力耗尽':'(?:魔力|灵力).{0,4}(?:耗尽|枯竭)','魔力消散':'(?:魔力|法阵|灵光|法术|魔法).{0,4}(?:消散|散去|熄灭)','巨兽脚步':'巨兽.{0,4}(?:踏下|落脚|迈步|踩下)|巨兽的?脚步','巨翼振风':'巨翼.{0,3}(?:展开|扇动|拍打)|振动巨翼|巨龙振翅',
'水晶碎裂':'水晶.{0,4}(?:破碎|碎裂|炸裂)|打碎水晶','瓷器碎裂':'(?:瓷器|瓷瓶|瓷碗|瓷杯).{0,4}(?:碎裂|摔碎|破碎)|摔碎瓷','玉石碎裂':'(?:玉佩|玉石|玉镯).{0,4}(?:粉碎|碎裂|断裂|破碎)',
'重链拖动':'拖动铁链|拖着锁链|铁链拖地','细链轻响':'细链.{0,3}(?:碰撞|轻响|晃动)','羽毛轻抖':'羽毛.{0,3}(?:抖动|轻颤)|抖了抖羽毛','尾巴扫过':'尾巴.{0,3}(?:甩动|拂过|扫过|摇晃)|甩了甩尾巴','裙摆扫地':'裙摆.{0,3}(?:扫过|拖地|拂过)','杖底点地':'(?:手杖|法杖|杖底).{0,3}(?:敲地|点地|落地|顿地)','树枝折落':'树枝.{0,3}(?:折断|断裂|折落)|踩断树枝','泥沼冒泡':'(?:淤泥|沼泽|泥沼).{0,4}(?:冒泡|翻腾|咕嘟|冒出气泡)','泥浆溅起':'(?:栽进|跌进|掉进|落入|扑进).{0,10}淤泥|泥浆四溅|泥水飞溅|溅起泥浆|砸进淤泥',
'弦线绷紧':'绷紧.{0,4}琴弦|琴弦.{0,3}绷紧','琴弦断裂':'琴弦.{0,3}(?:崩断|断裂|绷断)|扯断琴弦|断弦声','琴弦共振':'(?:掠过|拂过|拨动|风吹|触动|震动|拨响).{0,3}琴弦|琴弦.{0,4}(?:颤鸣|震动|振动|嗡鸣|颤动)|轰鸣的.{0,3}琴弦','幽弦震鸣':'琴音.{0,3}(?:响起|再起|骤变|陡转|大作)|琴声.{0,3}(?:传来|响起|骤起)|弦音响起','声波扩散':'声波.{0,3}(?:扩散|荡开|袭来)|音浪.{0,3}(?:炸开|袭来|横扫)',
'冰剑破空':'(?:挥动|挥舞|挥出|挥起)冰剑|冰剑破空','木剑挥动':'挥动木剑|木剑挥出|挥起木剑','能量剑挥动':'(?:光剑|能量剑).{0,2}(?:斩下|挥出|破空)|挥动光剑',
'握紧剑柄':'握紧.{0,2}剑柄|紧握剑柄','蹬地发力':'猛蹬|蹬地|脚下一蹬','急停擦地':'急停|刹住脚步|猛地站住','拖步摩擦':'拖着脚步|拖着双脚|拖步|脚步拖沓'}
PAT=[(k,re.compile(rx)) for k,rx in FX.items()]
CARRY=[('玉佩|玉坠','玉佩轻碰'),('首饰|耳坠|发簪|手镯','首饰轻响'),('箭袋|箭囊','弓箭袋轻晃'),('皮带|皮甲','腰带皮革'),('长裙|裙摆','裙摆扫地'),('法杖|手杖','杖底点地'),('羽翼|翅膀','羽毛轻抖'),('尾巴|长尾','尾巴扫过'),('水晶.{0,2}铃','水晶铃'),('琉璃.{0,2}铃','琉璃铃'),('银铃','银铃'),('金铃','金铃'),('铜铃','小铜铃'),('长剑|佩剑','剑鞘轻碰')]
def generated(o):return o.get('_f6') or o.get('_model') or o.get('_detail')
def rank(k,o):
 if not generated(o):return -1
 if '_tier' in o:return o['_tier']
 if k in CLOTH:return 2 if o.get('锚') else 4
 if k.startswith('赤足·') or k in BELLS:return 1
 if k.startswith('NSFW/'):return 1
 if k in generic:return 2
 if o.get('_detail')=='life' or o.get('_f6') in ('生态','街景'):return 3
 return 1 if o.get('锚') else 3
def unique(p,clause,m):
 a,b=m.span()
 for r in (0,1,2,4,7):
  key=clause[max(0,a-r):b+r]
  if len(key)<=24 and re.fullmatch(r'\w+',key) and p.count(key)==1:return key
 return ''
class Scene:
 def __init__(self,amount,flags,available):
  self.amount=amount;self.animals,self.life,_,self.space,self.drama=flags
  self.available=available;self.last={};self.at=0;self.place='';self.recent=-999
 def line(self,q,p,speaker,st,identity,pan,room,quiet):
  self.at+=len(p);level=self.amount
  if level<=0:
   q[:]=[e for e in q if not (e[0]=='SFX' and e[2].get('_f6') and e[2].get('_f6')!='明确接触')]
   return
  if room and getattr(self,'room',None)!=room:self.place=room;self.room=room;self.last={}
  for b,k,o in q:
   if b=='AMB':self.place=k
  if not speaker:
   if re.search('走进|进入|来到|身处|置身',p):
    m=re.search('酒馆|客栈|森林|密林|树林|山谷|沼泽|山洞|街市',p)
    if m:self.place=m[0]
  bag=st.setdefault('gear',[]) if identity else []
  def has(k):return any(b=='SFX' and name==k for b,name,o in q)
  def remove(keys):
   q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in keys and generated(e[2]))]
  def add(k,a,tier=1,dt=0,db=-7,side=None,**opt):
   if a and has(k) and opt.get('听感') in ('震后','水下','肃静','失焦'):
    for b,key,existing in q:
     if self.space and b=='SFX' and key==k and generated(existing):existing.setdefault('听感',opt['听感'])
   if not a or has(k) or not self.available(k) or level<(1,15,40,62,85)[tier]:return
   if tier>=2 and (quiet or self.at-self.last.get(k,-999)<(65 if level<85 else 32)):return
   if k in ('琴弦共振','幽弦震鸣','弦线绷紧') and self.at-self.last.get(k,-999)<75:return
   if not self.space:opt.pop('听感',None);side='0'
   o={'_f6':'拟音2','_tier':tier,'锚':a,'偏移':dt,'增益':db,'声像':str(side if side is not None else pan),**opt}
   q.append(['SFX',k,o]);self.last[k]=self.at
  def sign(k):
   return hashlib.blake2s((identity+'|'+k).encode(),digest_size=6).hexdigest()
  def stamp(k):return {'印记':sign(k)} if identity else {}
  def at(rx):return re.search(rx,c)
  def anchor(rx):
   m=at(rx)
   return unique(p,c,m) if m and not DENY.search(c[:m.start()]) else ''
  if not speaker:
   for seg in re.finditer(r'[\w]+',p):
    c=seg[0]
    no=DENY.search(c)
    air=WIND.search(c)
    for e in q[:]:
     if e[0]!='SFX' or not generated(e[2]):continue
     k,o=e[1:];a=o.get('锚','')
     if a and a not in c:continue
     if a and DENY.search(c[:c.find(a)]) and not k.startswith('NSFW/'):q.remove(e);continue
     if (k in generic or k.startswith('赤足·') or k=='落地') and (air and (not a or a in air[0]) or ('利落地' in c or '落地窗' in c) and a=='落地'):q.remove(e)
    if no:continue
    if at('(?:枯叶|落叶|树叶|碎片|石子|石块|水珠|花瓣|硬币|钱币|泪珠|雨点|羽毛|茶杯|杯子|瓷瓶|书本|纸张|钥匙|武器|长剑|刀剑|匕首|玻璃).{0,4}落地'):
     for e in q[:]:
      if e[0]=='SFX' and generated(e[2]) and (e[1] in generic or e[1].startswith('赤足·') or e[1]=='落地') and e[2].get('锚','') in c:q.remove(e)
    if at('撕裂声|笑声|喊声|吼声|水面轰然炸开') and not re.search('爆炸|轰然爆裂|轰然炸裂',p):remove({'爆炸'})
    if air and self.life:
     a=unique(p,c,air)
     if re.search('箭矢|利箭|羽箭',air[0]):add('箭矢破空',a,1,0,-7,'-65>55')
     elif re.search('幽灵|幽魂|灵体',air[0]):add('空间扭曲',a,2,0,-13,'38>-42')
     elif '风' in air[0] and at('树林|树梢|林间|枝叶|树叶'):add('枝叶擦身',a,2,.09,-12,'-48>35')
     elif '风' in air[0] and at('水面|湖面|水波'):add('水波轻漾' if self.available('水波轻漾') else '水滴',a,3,.18,-16,'-40>27',时长=.68)
    if self.life:
     for k,rx in PAT:
      m=rx.search(c)
      if not m:continue
      if k=='弦线绷紧' and at('绷紧的'):continue
      a=unique(p,c,m)
      if k in ('水晶碎裂','瓷器碎裂','玉石碎裂'):remove({'玻璃破碎','咔嚓'})
      if k.endswith('剑挥动') or k=='冰剑破空':remove({'刀锋破空'})
      if k in ('水柱升腾','水墙推进','水压爆裂'):remove({'水浪'})
      category=0 if k.startswith(('琴弦','幽弦','水压','空间撕','巨兽','巨翼')) or '碎裂' in k else 1
      add(k,a,category,0,-11 if k.startswith(('水','泥','眩','幻','魔力','羽','深渊')) else -7,听感='内听' if self.drama and k in ('意识入侵','眩晕','精神震荡') else '自然')
     a=anchor('拔出长剑|拔剑|拔刀|长剑出鞘|利剑出鞘|抽出长剑')
     if a:
      add('握紧剑柄',a,3,-.29,-13);add('剑鞘轻碰',a,2,-.10,-11);add('拔刀',a,0,.025,-5);add('金属余震',a,4,.37,-16)
     a=anchor('收剑入鞘|收刀入鞘|还剑入鞘|收剑|收刀')
     if a:
      add('收刀' if '鞘' in c else '剑锋回转',a,1,0,-7);add('衣袍摆动',a,3,.25,-13)
      if '回气' in c:add('呼吸',anchor('回气'),2,.08,-12,时长=.75)
     a=anchor('刀剑相撞|剑刃相击|刀剑碰撞|剑锋相撞|双剑相交|双剑交击')
     if a:add('刀剑碰撞',a,0);add('金属余震',a,2,.22,-12)
     a=anchor('冲向|扑向|疾冲|猛扑')
     if a and not air and not at('电流|快感|热流|暖流|心头|血流|脊髓|意识|思绪|目光|灵力|魔力|火光|水柱|巨浪|剑光|箭矢|气流|光束|水墙|火球'):
      if not at('半空|空中|飞行|飞扑|水偶') and st.get('pose') not in ('空','骑'):add('蹬地发力',a,2,-.08,-10)
      add('刀锋破空' if at('持剑|挥刀|举剑|拔剑') else '衣袍摆动',a,3,.14,-12,'-32>35')
     if '水柱' in c and re.search('水柱[，、]?轰然砸向|水柱[，、]?猛地冲向',p):add('水墙推进',anchor('水柱'),1,.16,-10,'-40>22')
     if '撕裂声' in c and at('绸缎|衣|布|丝绸'):add('布帛撕裂',anchor('撕裂声'),1,0,-9)
     a=anchor('(?:高空|百尺|悬崖|塔顶|半空|云端).{0,8}(?:坠落|跌落|坠下|摔下)')
     if a:add('高空坠风',a,0,-.22,-9,'-34>25');add('摔落',anchor('坠落|跌落|坠下|摔下'),1,.6,-6)
     a=anchor('山崩(?!于前|而色|地裂般|地裂似)|崩塌|坍塌|倒塌|崩落')
     if at('泰山崩于前|山崩于前|山崩而色|山崩地裂般|山崩地裂似'):
      a=''
      q[:]=[e for e in q if not (e[0]=='SFX' and e[1] in ('建筑坍塌','碎石滚落') and generated(e[2]) and e[2].get('锚','') in c)]
     if a and at('塔|墙|石|山|殿|建筑|房屋|大楼|桥|城楼'):
      if self.at-self.last.get('建筑坍塌',-999)>110:add('建筑坍塌',a,0)
      add('碎石滚落',a,2,.41,-10,'28>-46')
     if at('穿过树林|穿过灌木|穿过树丛') and not air:add('枝叶擦身',anchor('穿过'),2,.16,-10)
     if identity and (identity in c or not re.search('[他她]的',c) or c.startswith(('她的','他的'))):
      for rx,k in CARRY:
       if not at(rx):continue
       if at('摘下|解下|放下|脱下|卸下|丢掉|收起|取下|摘掉|斩断|丢弃|扔下'):
        if k in bag:bag.remove(k)
       elif at(r'腰间|佩戴|戴着|挂着|背着|背负|持着|手握|系着|穿着|身穿|身披|身后|佩着|她的|他的|挂上|戴上|穿上|背上|系上|腰上|手腕|脚踝') and k not in bag:bag.append(k)
     a=anchor('急促轻响|叮铃+|骤然轻响|发出轻响|轻响|响个不停|响起|摇响|摇晃|碰响|震响|狂响|作响|一响|叮当|叮咚|缠绕')
     if a and re.search('铃',p) and not re.search('铃声般|银铃般|如银铃|像银铃|手机铃|电话铃|门铃',p):
      target=next((k for rx,k in CARRY if k in BELLS and re.search(rx,p)),None)
      if target and not has(target):
       remove(BELLS)
       manual=any(has(k) for k in BELLS)
       fast=bool(re.search('急促|狂响|一连串|叮铃铃|连续',p))
       add(target,a,1,.06,-14 if manual else -8,连击=(4 if level>=80 else 3) if fast else 1,间隔=.145 if fast else .38,**stamp(target))
     for key,rx in [('玉佩轻碰','玉佩|玉坠'),('首饰轻响','首饰|耳坠|手镯'),('晶石共鸣','晶石|水晶球')]:
      if at(rx) and at('轻碰|碰撞|相碰|叮当|共鸣|颤鸣|作响'):add(key,anchor('轻碰|碰撞|相碰|叮当|共鸣|颤鸣|作响'),1,0,-9,**stamp(key))
     m=MOTION.search(c)
     if m and bag and not air and not at('利落地|落地窗|无声|轻手轻脚'):
      for k in reversed(bag):
       if k=='杖底点地' and not re.search('走|迈步|踏上|落地',m[0]):continue
       if self.at-self.last.get(k,-999)<75 or (k in BELLS and any(has(z) for z in BELLS)):continue
       if level<62 or quiet:break
       if k in BELLS or k in ('玉佩轻碰','首饰轻响','弓箭袋轻晃'):
        remove({'转身'})
        add(k,unique(p,c,m),1,.16,-12,**stamp(k))
       else:add(k,unique(p,c,m),3,.16,-15,**stamp(k))
       break
     if at('施法|法杖一挥|法阵亮起|法阵启动|凝聚魔力|凝聚灵力|吟唱咒语'):
      a=anchor('施法|法杖一挥|法阵亮起|法阵启动|凝聚魔力|凝聚灵力|吟唱咒语')
      add('灵力汇聚',a,2,-.29,-12)
      if not has('法阵展开'):add('施法',a,1,.1,-8)
     a=anchor('魔法命中|法球击中|魔法击中|魔力轰击')
     if a:add('魔法冲击',a,0);add('魔力消散',a,3,.64,-14)
    if self.drama:
     a=anchor('爆炸(?!性?的?大?(?:消息|新闻|情报|八卦|头条|传闻|内幕|数据|增长|效果图))|轰然炸开|轰然炸裂|轰然爆裂|炸响')
     if not a and at('爆炸性?的?大?(?:消息|新闻|情报|八卦|头条|传闻|内幕|数据|增长|效果图)'):
      q[:]=[e for e in q if not (e[0]=='SFX' and e[1]=='爆炸' and generated(e[2]) and e[2].get('锚','') in c)]
     if a and not at('脑海|耳边|心中|脑子|怒火|声音|撕裂声|雷声|笑声|话音|喊声|吼声|尖啸|沼泽|水面|水花|水柱|水墙'):
      remove({'鸟鸣','暮虫短鸣','翅膀拍动'})
      add('爆炸',a,0,0,-6,听感='震后')
      if re.search('山林|林间|山谷|森林|密林|树林|鸟鸣|树梢',self.place+p):
       if self.animals and not re.search('无鸟|没有鸟',p):add('鸟群惊飞',a,2,.52,-11,'-20>72',听感='自然' if any(n=='爆炸' and o.get('听感')=='震后' for b,n,o in q) else '震后')
       if self.life:add('树枝折落',a,3,1.3,-14,'-35')
       if self.space:add('山谷余响',a,2,.35,-12,'42',听感='震后' if not self.animals else '自然')
     a=anchor('拔剑|拔刀|拔出长剑|利剑出鞘|长剑出鞘')
     if a and re.search('酒馆|客栈|酒楼|茶馆',self.place+p) and not re.search('空无一人|空荡|无人|打烊',p):
      remove({'酒杯轻碰','碗筷','茶杯轻放','猫叫'})
      add('人群退避',a,2,.34,-13,'27>62',听感='肃静')
      if self.life:add('椅子移动',a,3,.67,-14,'-38',时长=1.1)
     for rx,k,mode in [('潜入水中|沉入水底|潜入湖底|没入水下|潜到水下','水下气泡','水下'),('意识模糊|意识渐渐模糊|昏了过去|失去意识','眩晕','失焦'),('头部遭到重击|被击中头部|眼冒金星','耳鸣','震后'),('屏住呼吸|凝神细听|屏息凝神','心跳','聚焦'),('猛地回头|突然回头','心理·Whoosh急转','聚焦')]:
      a=anchor(rx)
      if a:add(k,a,1,-.06,-14,'-48>42' if '回头' in a else '0',听感=mode)
  if self.drama and level>=62 and self.at-self.recent>110 and not quiet and not DENY.search(p.replace("时间仿佛冻结","时间冻结")) and not re.search('玩笑|假装|[?？]',p):
   for rx,k,mode in [('恍然大悟|豁然开朗|忽然明白','顿悟','聚焦'),('危险正在逼近|杀意逼近|危机逼近','危机逼近','内听'),('最后一丝希望.{0,3}破灭|希望破灭','希望破灭','抽离'),('目光骤然锁定|视线骤然聚焦','视线聚焦','聚焦'),('时间仿佛冻结|空气凝固|如遭雷击|时间凝固|真相是|凶手就是','冻结','抽离'),('猛然惊醒|从梦中醒来|从噩梦中惊醒','梦醒','失焦')]:
    m=re.search(rx,p)
    if not m or p.count(m[0])!=1 or any(b=='SFX' and n.startswith('心理·') and not generated(o) for b,n,o in q):continue
    remove({n for b,n,o in q if n.startswith('心理·')})
    add('心理·'+k,m[0],1,-.35 if k=='冻结' else -.14,-14,'0',听感=mode);break
  if any(k.startswith('心理·') for b,k,o in q):self.recent=self.at
  if not speaker:
   import battle_foley
   battle_foley.apply(q,p,level,quiet,self.space,self.available)
  self.balance(q,p,quiet)
 def balance(self,q,p,quiet):
  level=self.amount
  rows=[e for e in q if e[0]=='SFX']
  rows.sort(key=lambda e:rank(e[1],e[2]))
  slots=0;near=[];clothes=False;effects=0
  for e in rows:
   b,k,o=e;tier=rank(k,o);hits=o.get('连击',1)
   at=p.find(o['锚'])*.175 if o.get('锚') else 0
   at+=o.get('偏移',0)
   clash=sum(abs(a-at)<.33 for a in near)
   if tier>=0:
    if slots+hits>16 or (tier>1 and (effects>=2+level//26+(2 if len(p)>12 and level>=90 else 0) or clash>=2 or quiet)) or (k in CLOTH and (clothes or (not o.get('锚') and self.at-self.last.get('_cloth',-999)<(46 if level>85 else 84)))):q.remove(e);continue
    if tier>1 and clash and o.get("_base_db") is None:o["_base_db"]=o.get("增益",0);o['增益']=max(-24,o.get('增益',0)-min(6,clash*3))
    if tier>1 and k in CLOTH and '取样' in o and k!='震袖':o.pop('取样')
   if tier>=0 and k in ('衣料轻动','袖口轻擦','布衣摩擦','衣袍摆动','震袖') and not o.get('锚') and any(key in p for key in ('巨浪','冲击波','爆炸','山崩','地裂','法阵展开','雷霆')):
    q.remove(e);continue
   if k in CLOTH:clothes=True;self.last['_cloth']=self.at
   if k=='建筑坍塌':self.last[k]=self.at
   slots+=hits;effects+=1;near.append(at)


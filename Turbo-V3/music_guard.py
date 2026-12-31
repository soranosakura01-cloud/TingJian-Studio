"""BGM-only policy. No audio decoding or network calls at selection time."""
import re,hashlib
def reason(k,name):
 world,_,slot=k.rpartition('/')
 if 'CC0_Sparklin' in name:return '通用占位'
 if world=='西方幻想' and re.search('科幻|古风|国风|仙侠|民乐',name) or world=='现代' and re.search('古风|国风|仙侠|民乐',name) or world=='古代' and re.search('科幻|异世界',name):return '题材不符'
 if re.search('大国崛起|宣传感动|颁奖表彰|商务|数码科技轻快|春节|元旦',name):return '节庆或商业'
 if slot in ('仙侠空灵','热血战斗','逆转高燃','史诗决战','紧张追逐','暗黑史诗','悬疑','阴谋暗涌','神秘探索','恐怖压迫','庄严肃穆','暗巷追踪','暗黑中世纪','哥特幽影','圣堂祈愿','悲壮牺牲') and re.search('童话|精灵|萌系|公主|舞会|圆舞曲|科幻|池塘柳|雨前龙井|晨阳之光|盛世 光明|欢快|诙谐|轻快|八音盒|喜庆|俏皮|儿歌|儿童|搞笑|喜剧|饮酒|庆典|欢乐|悠闲|可爱|派对|治愈|卖萌|浪漫',name):return '严肃槽风格冲突'
 if slot in ('奇幻梦境','温暖治愈','甜蜜心动','青春元气') and re.search('童话|儿童|魔法丛林|邪恶魔法师|异世界|精灵|公主的梦幻城堡|白雪公主|钢琴 弦乐 夏天 青春',name):return '儿童或情绪冲突'
 if slot=='奇幻梦境' and world=='古代' and '魔法森林' in name:return '西式魔法'
 if slot=='悬疑' and not world and '古风悬疑' in name:return '通用槽地域过强'
 return ''


FIGHT='热血战斗|逆转高燃|紧张追逐|暗黑史诗|史诗决战|暗巷追踪'
SOFT='王庭舞会|青春元气|奇幻梦境|仙侠空灵|温暖治愈|甜蜜心动|平静日常|俏皮喜剧|中世纪市集|中世纪酒馆|中世纪田园|吟游抒情|神秘探索'
def direct(events,parts,root):
 import cue_sheet as cue
 for ix,seq in events.items():
  i=int(ix)
  if not any(b=='BGM' for b,k,o in seq):continue
  end=next((j for j in range(i+1,min(i+12,len(parts))) if any(e[0]=='BGM' for e in events.get(str(j),[]))),min(i+12,len(parts)))
  window=''.join(parts[i:end])[:650]
  text='，'.join(a for a in re.split('[。！？，；]',window[:330]) if not re.search('如果|假如|梦见|听说|回忆起|传说中|并未|未曾|并没有|没有发生|仿佛|演练|排练',a))
  reveal=re.search('格格不入|心头.{0,4}一跳|看不透|看不穿|异样|奇怪的是|反常|可疑',text) and re.search('寒意|危险|恐惧|惊恐|异常|异常的|异象|冷汗|背脊|魂飞魄散|毛骨悚然|不对劲|高阶存在',window)
  danger=re.search('魔窟|潜[入行伏]|暗杀|埋伏|危机|卧底|阴谋|暴露身份|敌营|杀机|刺杀|步步紧逼|倒悬|杀气|血月|血腥|凶险|夺命|深渊|魂飞魄散|邪神|阴森|威压|恐惧|压迫|冷汗|战栗',text)
  battle=re.search('厮杀|激战|交锋|血战|鏖战|冲杀|扑杀|搏杀|斩杀|拔剑|迎战|杀阵|反杀|开战|战场|挥剑|一剑斩|决战|掀翻|狂兽|战斗爆发|轰然爆碎|动手[！!]|崩塌|坍塌|大主教.{0,50}暴怒',text)
  divine=re.search('神明|神祇|圣女|神女|天门|神威|神临|星穹|浩瀚|位面|神殿|神谕|降临|神战|神罚|至高|高阶|神圣',text)
  for j,(bus,k,o) in enumerate(seq):
   if bus!='BGM' or k=='停':continue
   o=dict(o) if isinstance(o,dict) else {}
   if any(x in o for x in ('起点','终点','段','_manual_edit','_region','_desk','取样')):continue
   world,_,slot=k.rpartition('/')
   west=world=='西方幻想'
   soft=re.fullmatch(SOFT,slot)
   new=None
   peak=o.get('选段',o.get('_score'))=='高潮' or o.get('_turn')=='压迫'
   if slot=='恐怖压迫' and (peak or battle):new='暗黑史诗' if west else '紧张追逐'
   elif soft and battle:new='暗黑史诗' if west and danger else '史诗决战' if divine or peak or re.search('崩塌|坍塌|神战|决战',text) else '热血战斗'
   elif soft and reveal:new='悬疑'
   elif soft and divine and (slot in ('仙侠空灵','奇幻梦境') or danger):new='庄严肃穆'
   elif soft and slot=='仙侠空灵' and west and re.search('圣女|神女|神明|神使|天使|神光|神威',text):new='庄严肃穆'
   elif soft and danger:new=('暗黑中世纪' if i==0 or '魔窟' in text else '阴谋暗涌') if west else '悬疑'
   elif slot=='王庭舞会' and not re.search('跳舞|宴会|舞会|舞曲|起舞|舞池|欢宴|舞步|庆典|宴席|共舞|饮酒|欢庆|舞伴',text):new='哥特幽影' if west else '悬疑'
   if new:
    dest=(world+'/' if world else '')+new
    if ('BGM',dest) in cue.SLOTS and cue.files('BGM',dest,root):
     o['_route']=k;k=dest
     stage='高潮' if re.fullmatch(FIGHT,new) else '推进' if divine else '铺垫'
     o['选段']=o['_score']=stage
   if not o.get('选段') and not o.get('_score'):
    o['_score']='高潮' if re.fullmatch(FIGHT,k.split('/')[-1]) else '叙事'
   seq[j]=[bus,k,o]
def ranked(pool,root,k,opt,preferred,previous=None):
 import score_cache as sc
 stage=opt.get('选段') or opt.get('_score','叙事')
 attack=bool(re.search(FIGHT,k))
 tense=bool(re.search('悬疑|阴谋|暗黑|恐怖|暗巷|哥特',k))
 seed=str((opt.get('_book',''),opt.get('主题',''),k,opt.get('_phrase','')))
 def cost(p):
  d=sc.info(p,root)
  z=sc.pick(p,root,opt)
  value=.52*max(-.25,min(.5,z[0])) if z else .17
  if not d:value+=.12
  if attack or tense:
   value+=.06*max(0,min(2,(d.get('centroid',1200)-1500)/900))
   value-=.065*min(1,d.get('bass',0)/.34)
  if attack:
   value-=.13*min(1,d.get('attacks',0)/4)
   value+=.07*max(0,min(1,(-23-d.get('rms_db',-18))/10))
   if re.search('战斗|战争|激烈|紧迫|决战|冲锋|危机|交锋|逆袭|热血',p.name):value-=.1
   if re.search('缓慢|舒缓|寂静|希望|悲伤|抒情|片尾',p.name):value+=.34
  if k.endswith('哥特幽影') and stage in ('推进','高潮') and re.search('孤独|悲伤|舒缓',p.name):value+=.38
  if k.endswith('热血战斗') and stage=='高潮' and re.search('在即|前奏|序曲',p.name):value+=.27
  if tense and re.search('阴谋|暗黑|悬疑|危机|紧张|哥特|压迫',p.name):value-=.08
  if any(p.name.endswith(n) for n in preferred):value-=.085
  if p==previous and not opt.get('主题'):value+=.18
  return round(value,5),hashlib.sha256((seed+p.name).encode()).digest()
 return sorted(pool,key=cost)
def preview(plan):
 lines=['BGM 选曲预览  ·  段号从 1 开始，起点为合成前估计']
 for ix,q in sorted(plan.get('events',{}).items(),key=lambda kv:int(kv[0])):
  for b,k,f,o in q:
   if b!='BGM':continue
   if not isinstance(o,dict):o={}
   warn=reason(k,f) if f else ('缺少可用曲目' if k!='停' else '')
   if not warn and re.search('童话|精灵|舞会|圆舞曲|科幻|颁奖|元旦|春节|商务',f or ''):warn='核对场景'
   if o.get('_route'):warn+=' 已改选自'+o['_route']
   if o.get('_blocked'):warn+=' 已跳过'+str(o['_blocked'])+'首冲突曲'
   lines.append(f"段{int(ix)+1} | {k} | {f or ('停' if k=='停' else '缺曲')} | {o.get('选段') or o.get('_score','')} | 起点 {o.get('起点',0)}s | 空拍 {o.get('空拍',0)}s"+(' | [WARN] '+warn if warn else ''))
 return '\n'.join(lines) if len(lines)>1 else 'BGM 选曲预览 · 无配乐事件'


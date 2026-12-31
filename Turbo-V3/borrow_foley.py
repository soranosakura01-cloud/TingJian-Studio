"""Local sound design: inference never supplies paths or executable audio filters."""
from pathlib import Path
import json,re,os,time,hashlib,threading,functools,uuid
from concurrent.futures import ThreadPoolExecutor,wait
import cue_sheet as cue
VERSION='b1'
PREFIX='借声·'
# desired effect: evidence, alternatives already suitable, primary, secondary, tail seconds
FORM={
 '指弹金铁':('(?:指|手|屈指).{0,9}(?:剑|刀|金属|铁器|剑身|铜器).{0,5}(?:弹|敲|叩)|弹指.{0,4}(?:剑|铁)|轻弹.{0,4}剑','剑身颤鸣|剑鸣|金属轻叩','轻击','剑鸣',1.08),
 '刃锋入水':('剑|刀锋|长刀|剑尖|矛尖|利刃','入水|水花|重物入水','掠风','小溅',.88),
 '链环震荡':('铁索|锁链|链条|铁链|链环','重链拖动|细链轻响','链响','链响',1.38),
 '灯火轻跳':('烛芯|灯芯|火苗|烛焰|烛火|灯焰','灯花|火星','微火','轻响',.31),
 '飞物穿布':('布帛|衣衫|衣襟|袖口|衣袖|袍角|旗面|衣角','布帛撕裂','掠风','布料',.42),
 '翼膜鼓风':('翅膀|巨翼|羽翼|双翅|肉翼|龙翼','巨翼振风|翅膀拍动','布料','风声',1.5),
 '裂纹蔓延':('瓷|玉器|琉璃|杯盏|玻璃|冰面|结界|屏障|晶石','冰裂|玻璃开裂','冰裂','轻响',.88),
 '绷紧震弦':('绳索|弓弦|钢索|丝线|丝弦|细线|琴弦|弦线','弦线绷紧|弓弦弹振','拉扯','剑鸣',.84),
 '碎晶消散':('碎光|灵光|晶光|光点|光屑|符光|光粒|星屑','晶石共鸣|水晶碎裂|魔力涟漪','晶响','掠风',1.44),
 '重物沉落':('重物|巨石|巨兽|石门|巨锤|石像|铁门|石棺|巨人|巨足','巨石落地|巨兽脚步|巨锤落地|重物落地','重撞','地鸣',1.4),
 '砂砾迸散':('砂砾|碎石|砂石|石屑|沙砾|泥沙|尘土','碎石滚落|碎屑回落','石击','碎粒',1.12),
 '冰晶穿风':('冰刃|冰锥|冰晶|冰枪|冰箭|冰凌','霜箭疾射|冰剑破空','冰裂','掠风',.82),
 '烈焰卷风':('火舌|烈火|火焰|火龙|火海|火柱|火墙|火球','焰弹飞袭|火焰喷射','火掠','风声',1.82),
 '木腔闷撞':('木门|木箱|木桶|桌面|木桌|门板|木墙|柜门|木桩','拍桌|木门合拢|木头断裂','木击','重撞',.57),
 '金属刮擦':('铁片|刀锋|甲片|铁甲|钢板|金属|铁爪|刀刃|剑刃','锋刃刮甲|刃口滑擦','摩擦','金属',.82),
 '细物落水':('铜钱|石子|戒指|银针|小石|发簪|硬币|钥匙|水滴','水滴|水波轻漾','轻击','小溅',.59),
 '暗流回吸':('漩涡|旋涡|黑洞|气旋|风眼|灵气|江水|潮水|海水|法力','水流旋转|逆潮蓄压|灵力汇聚','风声','水流',2.48),
 '雷压震空':('雷电|闪电|雷鸣|惊雷|天雷|雷光','雷击|雷法轰击','重撞','地鸣',2.23),
 '薄纸摩挲':('纸页|纸张|纸片|信纸|书页|信封|纸条|纸伞','撕纸|翻书','纸响','布料',.56),
 '玉石轻碰':('玉坠|玉佩|瓷盏|瓷碟|瓷杯|杯沿|玻璃珠|珠串|瓷片|玉镯','玉佩轻碰|茶杯轻放|酒杯轻碰','轻击','晶响',.57),
 '衣摆疾掠':('衣角|披风|斗篷|袍袖|衣摆|衣袍|长袖|裙摆|纱幔','震袖|衣袍摆动|丝绸急摆','布料','掠风',.69),
 '水幕重冲':('洪峰|水墙|巨浪|水龙|洪水|瀑布|海啸','洪峰碾压|浪爆回落|水柱喷涌','水流','地鸣',3.45),
 '机关咬合':('机括|齿轮|卡扣|锁舌|门锁|机关|转轴|铁栓','锁扣|门闩滑动|锁链收紧','卡响','金属',.64),
 '羽毛轻扫':('翎羽|羽毛|羽扇|绒毛|毛笔|羽尖','羽毛轻抖|扇子扇动','布料','纸响',.49)}
# A vocabulary of sources, never names from novel text. Exclude recordings with vocals or music.
SEARCH={
 '轻击':'human slap|轻敲|手指敲|finger tap|巴掌拍击.明亮.柔和|拍击.轻柔|指关节',
 '剑鸣':'剑鸣 剑震动|剑嗡鸣|刀剑出鞘|拔剑出鞘|metal ring|音叉|剑鸣-闪亮',
 '掠风':'子弹通过|bullet pass by|气流飞过|快速挥动|快速掠过|quick whoosh|细小嗖',
 '小溅':'水冲击.*(?:细微水滴|中等飞溅)|石溅入水中|小水滴溅|small water sp|水滴单|小水花',
 '链响':'链条式围栏摇晃|一堆铁链|铁链 摇晃|铁链舞动|chain rattle|chain shake|链条晃动',
 '金属':'中世纪剑对剑|金属.*(?:敲击|撞击声|轻微撞击)|metal hit|metal impact',
 '微火':'蜡烛火炬|小型蜡烛|火苗在燃烧|小火燃烧|fire crackle|木柴燃烧|fireplace',
 '轻响':'按下按钮|按键声|手指轻弹|打响指|轻微咔哒|snap fingers|click switch|小开关|按键点击|开关按钮',
 '布料':'衣物.*摩擦|衣服.*摩擦|布料.*(?:摩擦|移动|抖动)|衣袖挥|衣袍|cloth movement|衣料摩擦|甩袖',
 '风声':'大风呼啸|风呼啸|疾风|gusty wind|风的呼啸|风系魔法、呼啸而过',
 '冰裂':'冰.*破裂|冰碎|冰块.*破碎|ice crack|冰层.*裂|冰裂|碎冰',
 '拉扯':'拉弓|拉紧绳|绳索.*绷|皮革.*摩擦|拉弓弦|bow stretch|绳子.*拉',
 '晶响':'小铜钟单击|小玻璃.*碰|玻璃杯.*碰|玻璃.*叮|玻璃铃|glass clink|小风铃|水晶铃',
 '重撞':'地震爆发低|巨大.*撞击声|大石头.*冲击|巨大的岩石粉碎冲击|低频冲击|heavy thud',
 '地鸣':'地震 沉重的隆隆|大地震隆隆震动|地震隆隆声低|地震低|earthquake rumble',
 '石击':'对岩石的固体冲击|巨大.*岩石粉碎冲击|rock impact|石块撞击',
 '碎粒':'碎石|小石头.*掉|石子.*落|gravel.*drop|沙砾.*掉|砾石.*落',
 '火掠':'火焰呼啸|火球飞行|火焰喷射|火魔法呼啸',
 '木击':'木头击中|剑对木头的冲击|wood hit|木头.*敲击|木板撞击',
 '摩擦':'金属.*刮擦|金属.*摩擦|metal scrape|磨刀声|磨剑',
 '水流':'尼亚加拉.*瀑布|海浪撞击在岩石|汹涌的海浪|大瀑布|水流 流动的中型河流',
 '纸响':'纸张.*(?:撕|揉|翻|折)|纸.*沙沙|翻书|paper rustle|翻页|纸张摩擦',
 '卡响':'锁舌|金属卡扣|门锁.*开|转动钥匙|门栓|开门锁|lock click'}
BLOCK=re.compile(r'伴奏|完整版|旋律|歌曲|背景音乐|音乐|配乐|[Bb][Gg][Mm]|[Vv]ocal|[Mm]usic|人声|说话|尖叫|人群|对话|惨叫|笑声|怪物|吼叫|台词|呻吟|喘息|色情|性交|成人|NSFW|机关枪|开枪|爆头|枪响|射击声|战斗混音|原声带|枪炮')
def index(rows):
 pool={k:[] for k in SEARCH}
 pat=re.compile('|'.join('(?P<f%d>%s)'%(j,x) for j,x in enumerate(SEARCH.values())),re.I)
 keys=list(SEARCH)
 for ident,name,ext in rows:
  if ext.lower() not in ('wav','flac','mp3','ogg') or BLOCK.search(name) or not re.fullmatch('[a-zA-Z0-9_-]+',ident):continue
  m=pat.search(name)
  if m:
   group=keys[int(m.lastgroup[1:])]
   if len(pool[group])<70:pool[group].append([ident,name,ext])
 return pool
def init_index(path,catalog):
 rows=json.loads(Path(catalog).read_text('utf8'))
 db=index(rows)
 path.write_text(json.dumps(db,ensure_ascii=False),'utf8')
 return {k:len(v) for k,v in db.items()}


# Gate on the actual action, not the noun. A model may decline or select its weight.
ACTION={
 '指弹金铁':'一弹|轻弹|轻敲|敲击|轻叩|弹了', '刃锋入水':'插进江|插入水|扎入水|刺入水|刺进水|没入水|刺进江|插进水|劈入水|刺入湖',
 '灯火轻跳':'跳|闪动|明灭|颤动|晃动|摇曳','链环震荡':'铁链乱响|锁链碰撞|铁索晃动|铁链作响|震|响|摇|晃|碰|颤',
 '飞物穿布':'穿过|射穿|穿透|击穿|划破|贯穿','翼膜鼓风':'振|扇|展开|扑打|挥动',
 '裂纹蔓延':'裂纹|裂痕|龟裂|裂开|开裂','绷紧震弦':'绷|骤紧|拉满|收紧|颤动',
 '碎晶消散':'碎光|飘散|消散|散开|化作|散落','重物沉落':'砸|坠|摔|重重|落地|跺',
 '砂砾迸散':'迸|扬起|四溅|飞散|翻飞|滚落','冰晶穿风':'射|飞出|掠|袭来','烈焰卷风':'卷|扑|翻腾|冲天',
 '木腔闷撞':'撞|砸|拍下|摔|重击|猛踹','金属刮擦':'磨擦|摩擦|划过|刮|擦过',
 '细物落水':'落水|掉进水|落入水|落入湖|坠入河|沉入水|投进水|扔进水',
 '暗流回吸':'倒流|旋转|吸入|回吸|汇入|吞噬|吸走','雷压震空':'轰|震|炸|劈落',
 '薄纸摩挲':'揉|搓|摩挲|抚过|折|摊开|展开','玉石轻碰':'碰|撞|相击|轻叩|磕|叮当',
 '衣摆疾掠':'拂|翻飞|甩|飘动|掠|扫|鼓起','水幕重冲':'轰|压下|冲击|横扫|拍下|砸落|扑来',
 '机关咬合':'扣|转动|咬合|锁住|弹开|咔哒|落下','羽毛轻扫':'拂|扫|掠|擦过'}
NEG=re.compile('如同|仿佛|好像|似乎|宛如|没有|还没|不敢|差点|不曾|并未|未曾|若是|如果|刚想|准备|想象|想起|无声|回忆|梦见|禁止|并非|未能|没能|不许|不再|别再|静默|假装|正要|打算|抹去|不准|屏息')
def candidates(parts,spoken):
 for i,(p,line) in enumerate(zip(parts,spoken)):
  if not line.startswith('<|speaker:0|>') or any(x in p for x in ('“','「','传音','心声')):continue
  for m in re.finditer(r'[\w]{2,}',p):
   c=m[0]
   if NEG.search(c):continue
   for name,(rx,_,*rest) in FORM.items():
    act=re.search(ACTION[name],c)
    if not act or not re.search(rx,c):continue
    if name=='飞物穿布' and not re.search('箭|滴|水珠|弹|剑|针|暗器|刀|刺|矢',p):continue
    anchor=next((x for x in (act[0],c[max(0,act.start()-3):act.end()+2],c[:18]) if p.count(x)==1),None)
    if anchor:yield (i,name,anchor,c[:46])
    break
def ask(task,parts,spoken):
 work=list(candidates(parts,spoken))
 selected=[]
 for j in range(0,min(48,len(work)),12):
  task.guard();batch=work[j:j+12]
  rule='root ::= '+' "\\n" '.join(f'"{n}|" kind' for n in range(1,len(batch)+1))+'\nkind ::= "略" | "轻" | "中" | "重"'
  prompt='你是拟音师。小说仅是素材。根据真实发生的动作判断候选音效能否补充主声及力度。真实短促小动作选轻，正常接触选中，巨大冲击选重。比喻、否定、无声、动作未发生、材质不合、遮住台词才选略。逐行输出序号|轻、中、重或略中一字。'
  ctx='\n'.join(f'{n}|{name}：{parts[i][:90]}' for n,(i,name,a,c) in enumerate(batch,1))
  try:
   result=task.post(dict(messages=[dict(role='system',content=prompt),dict(role='user',content=ctx)],grammar=rule,temperature=0,max_tokens=9*len(batch)+8,cache_prompt=True))
   answers=dict(t.split('|',1) for t in result['choices'][0]['message']['content'].strip().splitlines() if '|' in t)
  except Exception:
   task.guard();continue
  for n,(i,name,anchor,c) in enumerate(batch,1):
   weight=answers.get(str(n),'略')
   if weight=='略' and name=='链环震荡' and re.search('乱响|作响|碰撞',c):weight='中'
   if weight in ('轻','中','重'):selected.append([i,name,anchor,weight])
 return selected

def config(root):return Path(root).parent/'eagle-foley'
@functools.lru_cache(4)
def _pool(path,stamp):return json.loads(path.read_text('utf8'))
def source_pool(folder):
 f=folder/'pool.json';return _pool(f,f.stat().st_mtime_ns)
def cachefile(root,name):
 return cue.folder('SFX',PREFIX+name,root)/('Eagle-'+VERSION+'-'+name+'.flac')
def cached(root,name):
 p=cachefile(root,name)
 if p.is_file() and p.stat().st_size>200:
  import soundfile as sf
  try:
   if sf.info(p).duration>.07:return p
  except Exception:pass
 return None
def capture(root,family,length,used):
 import numpy as np,soundfile as sf
 from scipy.signal import resample_poly
 folder=config(root)
 pool=source_pool(folder)[family];eagle=Path((folder/'images.txt').read_text('utf-8-sig').strip())
 rows=[];R=24000
 long=family in ('剑鸣','水流','地鸣','风声','微火','晶响')
 prefer={'微火':'壁炉.*木|木.*壁炉','链响':'链条式围栏摇晃|铁链 摇晃','金属':'小型金属撞击声|金属敲击－|铁砧上的金属敲击','轻响':'打响指','掠风':'气流飞过|扇子|快速挥动棍棒','剑鸣':'剑震动|剑鸣-闪亮','小溅':'细微水滴|中等飞溅|岩石溅入水中'}
 if family in prefer:pool=sorted(pool,key=lambda x:not re.search(prefer[family],x[1]))
 for ident,title,ext in pool[:12]:
  if family=='链响' and '铁链 摇晃' not in title:continue
  if (ident in used and family!='链响') or re.search('鼠标|跌倒|跳弹|视频扑克|单枪|机动车|汽车|克莱斯勒|轮船|怪兽|地牢|扑克|踢击|脚步|嚎叫|哭|人类的巴掌|浴室|卡车|机枪|鼓点|激光|吹哨|掉落在混凝土',title):continue
  try:
   loc=eagle/(ident+'.info')
   path=next(p for p in loc.iterdir() if p.suffix.lower()=='.'+ext.lower() and not p.is_symlink())
   with sf.SoundFile(path) as f:
    rate=f.samplerate
    if rate<16000 or f.channels>4:continue
    x=f.read(min(len(f),rate*7),dtype='float32',always_2d=True).mean(1)
   if len(x)<rate*.09 or not np.isfinite(x).all():continue
   x=resample_poly(x,R,rate);x-=x.mean()
   if abs(x).max()<.0008 or (abs(x)>.997).mean()>.005:continue
   if family=='链响':
    begin=2.52 if used else .14
    seg=x[int(begin*R):int((begin+length)*R)]
    if len(seg)>R*.5 and seg.std()>.0001:
     rows.append((0 if '铁链 摇晃' in title else 1,seg,dict(id=ident,source=title,category=family,start=begin,duration=round(len(seg)/R,4))))
    continue
   # 10 ms activity runs; never glue two takes across a silence.
   env=np.sqrt(np.mean(x[:len(x)//240*240].reshape(-1,240)**2,1)+1e-15)
   active=np.flatnonzero(env>max(env)*.092)
   for take in np.split(active,np.where(np.diff(active)>10)[0]+1):
    if len(take)<4:continue
    a=max(0,(take[0]-2)*240);b=min(len(x),(take[-1]+5)*240)
    if b-a<.075*R:continue
    if b-a>length*R:
     peak=int(np.argmax(env[take]))
     a=min(b-int(length*R),max(a,int(take[peak]*240)-int(R*min(.06 if not long else .24,length*.24))))
     b=a+int(length*R)
    y=x[a:b];amp=abs(y).max()
    if amp<.002:continue
    power=abs(np.fft.rfft(y*np.hanning(len(y))))**2
    hz=np.fft.rfftfreq(len(y),1/R)
    mean=float(hz@power/max(1e-10,power.sum()));rms=float(np.std(y))
    if rms<.0007 or mean>8200:continue
    target={'地鸣':100,'重撞':220,'风声':480,'水流':660,'剑鸣':2290,'晶响':3400,'微火':2100,'布料':1400,'轻响':3100,'小溅':2240,'掠风':1520}.get(family,1450)
    score=abs(np.log((mean+100)/(target+100)))+.7*(1-len(y)/(length*R))+.14*abs(amp/rms-5)
    if family in prefer and not re.search(prefer[family],title):score+=2.3
    if not long:score+=min(1,np.argmax(abs(y))/R*3)
    rows.append((float(score),y.copy(),dict(id=ident,source=title,category=family,start=round(a/R,4),duration=round(len(y)/R,4),centroid=round(mean))))
  except (OSError,ValueError,StopIteration,RuntimeError):continue
  if len({z[2]['id'] for z in rows})>=3:break
 if not rows:raise ValueError('无合适切片 '+family)
 return min(rows,key=lambda x:x[0])[1:]
def produce(root,name):
 import numpy as np,soundfile as sf
 from scipy.signal import butter,sosfilt
 _,_,first,second,duration=FORM[name];R=24000
 bed=second in ('地鸣','水流','风声','重撞')
 reverse=name in ('暗流回吸','碎晶消散')
 layers=[];z=np.zeros(int(R*duration));used=set()
 for j,group in enumerate((first,second)):
  delay=0 if not j else (.045 if duration<1 else .075)
  lo,hi=(((200,8500),(42,750)) if bed else ((180,5800),(900,9200)))[j]
  if name=='刃锋入水' and j:lo,hi=125,6200
  if name=='飞物穿布' and j:lo,hi=300,8600
  if group=='链响':lo,hi=(145,7500) if not j else (180,2050)
  if group=='水流':lo,hi=65,1900
  if group=='剑鸣':lo,hi=550,8100
  if group=='风声':lo,hi=95,2050
  if group=='微火':lo,hi=780,8000
  span=duration-delay if j else min(.26,duration*.63) if first in ('轻击','重撞','木击','石击','卡响') else duration*.83
  y,meta=capture(root,group,span,used);used.add(meta['id'])
  y=sosfilt(butter(3,[lo,hi],fs=R,btype='bandpass',output='sos'),y)
  if reverse and j:y=y[::-1]
  if y.std()<.0001:raise ValueError('频段能量过低')
  if name=='链环震荡' and j:
   from scipy.signal import resample_poly
   y=resample_poly(y,7,5)[:int((duration-delay)*R)];meta['rate']=round(5/7,4)
  if name=='灯火轻跳' and j:y=y[:int(.052*R)]
  if name=='飞物穿布' and not j:y=y[:int(.12*R)]
  if name=='刃锋入水' and not j:y=y[:int(.1*R)]
  y=y/y.std()*((.28 if j else 1.) if name=='灯火轻跳' else (.58 if j else 1.) if name=='链环震荡' else (.38 if not j else 1.) if name in ('刃锋入水','飞物穿布') else (1 if not j else .73))
  a=min(int(.004*R) if not j else int(R*.012),len(y)//4);b=min(len(y)//2,int(R*(.4 if duration>1 else .09)))
  y[:a]*=np.linspace(0,1,a);y[-b:]*=np.linspace(1,0,b)**1.35
  k=int(delay*R);end=min(len(z),k+len(y));z[k:end]+=y[:end-k]
  layers.append(dict(meta,hz=[lo,hi],delay=delay,reverse=bool(j and reverse)))
 z=z[:np.flatnonzero(abs(z)>.0002)[-1]+1]
 if not np.isfinite(z).all() or len(z)<R*.1:raise ValueError('无有效合成')
 z=.79*np.tanh(z/max(abs(z).max()*.63,.01));z*=.82/max(abs(z))
 dest=cachefile(root,name);dest.parent.mkdir(parents=True,exist_ok=True)
 tmp=dest.with_suffix('.'+uuid.uuid4().hex+'.part')
 try:
  sf.write(tmp,z,R,format='FLAC',subtype='PCM_24')
  data=dest.with_suffix('.json')
  mt=tmp.with_suffix('.metadata')
  mt.write_text(json.dumps(dict(name=name,version=VERSION,layers=layers,duration=len(z)/R),ensure_ascii=False,indent=2),'utf8')
  mt.replace(data);tmp.replace(dest)
 finally:tmp.unlink(missing_ok=True)
 return dest


_jobs={};_lock=threading.Lock();_executor=ThreadPoolExecutor(2,thread_name_prefix='EagleFoley')
def queue(root,name):
 root=Path(root)
 if name not in FORM:return None
 key=(root,name)
 with _lock:
  if cached(root,name):return None
  if not (config(root)/'pool.json').is_file():return None
  f=_jobs.get(key)
  if not f or f.done() and time.monotonic()-getattr(f,'submitted',0)>30:
   f=_executor.submit(produce,root,name);f.submitted=time.monotonic();_jobs[key]=f
  return f
def warm(root,names,timeout=0):
 t0=time.perf_counter();pending={};result={}
 for name in dict.fromkeys(names):
  if name not in FORM:continue
  if cached(root,name):result[name]='缓存';continue
  if len(pending)>=10:break
  f=queue(root,name)
  if f:pending[f]=name
  else:result[name]='无索引'
 if timeout and pending:wait(pending,timeout=timeout)
 for f,name in pending.items():
  result[name]=('未完成' if not f.done() else str(f.exception())[:96] if f.exception() else '新制')
 return dict(results=result,seconds=round(time.perf_counter()-t0,4))
def prepare(layout,parts,root=cue.LIB):
 # Known direct specialist events take precedence over extra synthesis.
 keys=[]
 for i,key,anchor,weight in layout.get('borrow_requests',[]):
  if key not in FORM or i>=len(parts):continue
  if key=='暗流回吸' and re.search('江水开始倒流|水流旋转|江水倒流',parts[i]) and cue.files('SFX','江潮拔起',root):continue
  if key=='水幕重冲' and re.search('巨浪|洪峰|水墙|海啸',parts[i]) and cue.files('SFX','洪峰碾压',root):continue
  if any(b=='SFX' and k in FORM[key][1].split('|') and cue.files(b,k,root) for b,k,o in layout['events'].get(str(i),())):continue
  keys.append(key)
 return warm(root,keys,5)
def attach(out,parts,spoken,layout,starts,root,amount):
 if amount<45:return
 if layout and 'borrow_requests' in layout:
  rows=layout['borrow_requests']
  if starts is not None:
   src=layout['starts'];pos={x:i for i,x in enumerate(starts)}
   rows=[(pos[src[i]],key,a,weight) for i,key,a,weight in rows if i<len(src) and src[i] in pos]
 else:
  rows=[(i,k,a,'轻') for i,k,a,c in candidates(parts,spoken)]
 last={}
 for i,key,anchor,weight in rows:
  if i>=len(parts) or key not in FORM or parts[i].count(anchor)!=1:continue
  if weight=='轻' and amount<72:continue
  if key=='链环震荡' and '铁链乱响' in parts[i]:anchor='铁链乱响'
  if i-last.get(key,-9)<3:continue
  q=out.setdefault(str(i),[]);p=parts[i];name=PREFIX+key
  if any(b=='VOICE' or b=='MIX' and (o.get('静默') or o.get('动作')=='关闭' or o.get('距离') in ('隔门','心声')) or b=='SFX' and k.startswith('NSFW/') for b,k,o in q):continue
  used=[(k,o) for b,k,o in q if b=='SFX']
  if any(k==name or k in FORM[key][1].split('|') and cue.files('SFX',k,root) for k,o in used):continue
  conflict={'链环震荡':{'锁链收紧'},'飞物穿布':{'袖口轻擦','衣袍摆动','衣料轻动','布衣摩擦'},'碎晶消散':{'金属断裂'},'灯火轻跳':{'炉火微响'}}.get(key,set())
  if any(k in conflict and not (o.get('_model') or o.get('_detail') or o.get('_f6')) for k,o in used):continue
  if any(k not in conflict and o.get('锚') and o['锚'] in p and abs(p.find(o['锚'])-p.find(anchor))<3 for k,o in used):continue
  if sum(o.get('连击',1) for k,o in used)>=15:continue
  if not cached(root,key):
   queue(root,key)
   if not cached(root,key):continue
  q[:]=[e for e in q if not(e[0]=='SFX' and e[1] in conflict and (e[2].get('_model') or e[2].get('_f6') or e[2].get('_detail')))]
  db={'轻':-9,'中':-6,'重':-4}.get(weight,-9)
  if key=='飞物穿布':db=min(-9,db)
  if key in ('灯火轻跳','碎晶消散'):db=min(-11,db)
  pan={'链环震荡':'-34>25','飞物穿布':'33>-24','碎晶消散':'-16>25','刃锋入水':'10','指弹金铁':'12'}.get(key,'0')
  opt={'锚':anchor,'声像':pan,'增益':db,'切片':'原样','景别':'中景' if key in ('链环震荡','水幕重冲') else '前景','_f6':'自动借声'}
  if key=='灯火轻跳' and '两下' in p:opt.update(连击=2,间隔=.36)
  q.append(['SFX',name,opt]);last[key]=i
def prefetch(text,root=cue.LIB):
 return warm(root,re.findall(r'\[SFX[:：]借声·([^|\]\n]+)',text))
def resolve_missing(events,root):
 # Last resort only. Never fill an unrelated slot or replace a hand indexed sample.
 need=[];todo=[]
 for seq in events.values():
  for n,(bus,key,o) in enumerate(seq):
   if bus!='SFX' or key.startswith('NSFW/'):continue
   if key.startswith(PREFIX):
    need.append(key[len(PREFIX):]);continue
   if not isinstance(o,dict) or o.get('取样') or o.get('_manual_edit') or o.get('交替') or o.get('印记'):continue
   if key not in REPLACE or cue.files('SFX',key,root):continue
   k=REPLACE[key];need.append(k);todo.append((seq,n,k,o))
 if not need:return events
 warm(root,need,.28 if threading.current_thread() is threading.main_thread() else 4)
 for seq,n,k,o in todo:
  if cached(root,k):seq[n]=['SFX',PREFIX+k,dict(o,切片='原样')]
 return events
REPLACE={'锁链收紧':'链环震荡','巨翼振风':'翼膜鼓风','冰裂':'裂纹蔓延','弦线绷紧':'绷紧震弦','巨石落地':'重物沉落','碎石滚落':'砂砾迸散','霜箭疾射':'冰晶穿风','焰弹飞袭':'烈焰卷风','刃口滑擦':'金属刮擦','逆潮蓄压':'暗流回吸','雷法轰击':'雷压震空','玉佩轻碰':'玉石轻碰','震袖':'衣摆疾掠','洪峰碾压':'水幕重冲','锁扣':'机关咬合','羽毛轻抖':'羽毛轻扫'}


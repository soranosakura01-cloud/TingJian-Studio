"""Open-ended, local-only Eagle Foley. Never execute model text or use it as a path."""
from pathlib import Path
import re,json,hashlib,sqlite3,time,os,threading,contextlib,functools
import cue_sheet as cue,borrow_foley as bf
SLOT='智能拟音'
WORD=r'[\u4e00-\u9fff]{2,8}'
KEY=WORD+'-[0-9a-f]{16}'
LAYER=WORD+'[低中高][沉原亮][01234]'
SPEC=WORD+'(?:·'+LAYER+'){2,3}'
DENY=re.compile('音乐|乐曲|钢琴|歌曲|唱歌|节奏乐|歌声|配音|语音|说话|男人|女人|儿童|人体|色情|性爱|喘息|叫声|呻吟|成人|恐怖笑|人声|旁白|对白|声乐|演奏|口播|\\b(song|singing|voice|music|vocal|moan|human|speech|melody|nsfw|sex|loop music)\\b',re.I)
def tokens(t):
 return {m[1] for m in re.finditer(r'(?=([一-龥]{2}))',t)}
def build_index(rows,root):
 dst=bf.config(root)/'open.sqlite'
 dst.parent.mkdir(exist_ok=True,parents=True)
 tmp=dst.with_suffix('.'+str(os.getpid())+'.tmp')
 with contextlib.closing(sqlite3.connect(tmp)) as db:
  db.execute('drop table if exists clips')
  db.execute("create virtual table clips using fts5(words, ident unindexed, title unindexed, ext unindexed)")
  def stream():
   for ident,title,ext in rows:
    if ext.lower() not in ('wav','flac','ogg','aif','aiff') or not re.fullmatch('[a-zA-Z0-9_-]+',ident):continue
    if re.search(r'演唱|专辑|歌曲|主题曲|片头曲|片尾曲|钢琴|乐器|吉他|小提琴|管弦|架子鼓|乐队|交响|鼓点|贝斯|电子琴|乐团|乐章|乐谱|OST|MIDI|BPM|instrumental|soundtrack|choir|remix|piano|melodic|guitar|orchestra',title,re.I):continue
    if bf.BLOCK.search(title) or DENY.search(title):continue
    keys=tokens(title)
    if keys:yield ' '.join(sorted(keys)),ident,title,ext.lower()
  db.executemany('insert into clips values(?,?,?,?)',stream())
  n=db.execute('select count(*) from clips').fetchone()[0];db.commit()
 if n:tmp.replace(dst)
 return n
def folder(root):return cue.folder('SFX',SLOT,root)
def lookup(root,key):
 if not isinstance(key,str) or not re.fullmatch(KEY,key):return
 p=folder(root)/(key+'.flac')
 with contextlib.suppress(OSError):
  if p.is_file() and not p.is_symlink() and p.stat().st_size>256:return p
def digest(t):return hashlib.sha256(t.encode()).hexdigest()[:16]
def keyfor(spec):return spec.split('·')[0]+'-'+digest('open1:'+spec)
def fits(title,word):
 for pat in ('铃|钟声|钟鸣|响钟','玻璃破|破碎|打碎|碎裂|击碎|砸碎|打破|摔碎|撞碎','爆炸|引爆','警报|警笛','哨|吹奏','汽车|卡车|火车|引擎|摩托|货车|雪佛兰|轿车','动物|吠|狗|猫|鸟|鸣叫|兽|马叫|狼|怪叫','发射|激光|科幻|魔法|法力','门铃|电话|来电|铃声','掌声|笑|哭泣|欢呼|尖叫|大叫','战争|射击|枪|子弹','脚步|走路','游戏|卡通|搞笑','风暴|海浪|雷暴'):
  if re.search(pat,title) and not re.search(pat,word):return False
 return True
def query(db,word):
 keys=tokens(word)
 if not keys:return []
 exp=' OR '.join(sorted(keys))
 rows=db.execute('select ident,title,ext from clips where clips match ? order by rank limit 90',(exp,))
 def score(t):
  return 4*(word in t)+len(tokens(t)&keys)/len(keys)-min(.45,len(t)*.003)+.25*bool(re.search('单一|单次|单个|短促|单独|单发',t))
 return sorted((r for r in rows if fits(r[1],word) and (word in r[1] or len(word)>3 and len(tokens(r[1])&keys)>=max(1,(len(keys)+1)//2) and (tokens(r[1])&keys)-{'声音','音效','声响','声效','发出','物体','细微','快速','轻微','短促','移动','摩擦' if len(word)>2 else ''})),key=lambda r:-score(r[1]))
def extract(base,row,code):
 import numpy as np,soundfile as sf
 from scipy.signal import resample_poly,butter,sosfilt
 ident,title,ext=row
 loc=base/(ident+'.info')
 if not loc.resolve().is_relative_to(base):return
 path=next(p for p in loc.iterdir() if p.suffix.lower()=='.'+ext and not p.is_symlink())
 with sf.SoundFile(path) as f:
  rate=f.samplerate
  if not 16000<=rate<=192000 or f.channels>4 or f.frames/rate>28:return
  raw=f.read(rate*6,dtype='float32',always_2d=True).mean(1)
 if len(raw)<rate*.09 or not np.isfinite(raw).all() or (abs(raw)>.997).mean()>.003:return
 R=24000
 x=resample_poly(raw,R,rate);x-=x.mean()
 env=np.sqrt((x[:len(x)//240*240].reshape(-1,240)**2).mean(1))
 if env.max()<.0007:return
 peak=np.argmax(env);thr=env.max()*.075
 gaps=np.flatnonzero(np.convolve((env<thr).astype(int),[1]*5,'same')>=5)
 start=max(peak-70,max(gaps[gaps<peak],default=0))
 end=min(len(env),start+125,min(gaps[gaps>peak+4],default=len(env)))
 if end-start<8:return
 x=x[start*240:end*240]
 band,pitch,lag=code
 x=resample_poly(x,100,{'沉':82,'原':100,'亮':117}[pitch])
 lo,hi={'低':(48,720),'中':(230,4200),'高':(1850,10200)}[band]
 y=sosfilt(butter(2,[lo,hi],fs=R,btype='bandpass',output='sos'),x)
 share=y.std()/(1e-9+x.std())
 if share<.085 or y.std()<.00008:return
 y[:60]*=np.linspace(0,1,60);n=min(len(y)//3,1450);y[-n:]*=np.linspace(1,0,n)**2
 crest=abs(y).max()/y.std()
 if not 1.75<crest<29:return
 return y/y.std(),dict(id=ident,title=title,start=start/100,end=end/100,band=band,pitch=pitch,delay=int(lag)*.045,share=round(float(share),3))
def create(root,spec):
 import numpy as np,soundfile as sf
 if not re.fullmatch(SPEC,spec) or len(set(u[-3] for u in spec.split('·')[1:]))<2:return
 key=keyfor(spec)
 if lookup(root,key):return key
 cfg=bf.config(root)
 base=Path((cfg/'images.txt').read_text('utf-8-sig').strip()).resolve()
 if base.name!='images' or not base.is_dir():return
 layers=[];used=set();bands=set()
 with contextlib.closing(sqlite3.connect((cfg/'open.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
  for item in spec.split('·')[1:]:
   word,code=item[:-3],item[-3:]
   if DENY.search(word) or bf.BLOCK.search(word):return
   options=[]
   grain=spec.startswith(('密落','散落'))
   for row in [r for r in query(db,word) if r[0] not in used][:5]:
    if grain and re.search('水管|喷水|滑行|大木箱|身体|跌倒|手推车|独轮车|破碎机',row[1]):continue
    try:pair=extract(base,row,code)
    except (OSError,RuntimeError,ValueError,StopIteration):continue
    if pair:
     a,m=pair;m['query']=word
     if digest(a[:6000].astype('f4').tobytes().hex()) in used:continue
     options.append((float(m['share'])+1.2*(word in row[1])-.1*len(options),a,m))
     if len(options)>=2:break
   if not options:
    if not layers:return
    continue
   _,a,m=max(options,key=lambda x:x[0])
   used.update([m['id'],digest(a[:6000].astype('f4').tobytes().hex())]);bands.add(code[0])
   layers.append((a,m))
 if len(layers)<2 or len(bands)<2:return
 zero=min(m['delay'] for a,m in layers)
 y=np.zeros(48000)
 for j,(a,m) in enumerate(layers):
  i=round(24000*(m['delay']-zero));m['gain_db']=[0,-4,-7][j]-(2 if m['band']=='高' else 0)
  y[i:i+len(a)]+=a*10**(m['gain_db']/20)
 if grain:
  # Roll a series of small impacts with a secondary resonator, not a heavy loop.
  from scipy.signal import resample
  y.fill(0);rng=np.random.default_rng(int(digest(spec),16));dense=spec.startswith('密落')
  count=15 if dense else 7;hits=np.cumsum(rng.uniform(.018,.076,count) if dense else rng.uniform(.042,.136,count));hits-=hits[0]
  hits*=np.linspace(.8,1.18,count)
  for j,(a,m) in enumerate(layers):
   m['events']=[];pos=max(0,int(np.argmax(abs(a)))-110)
   unit=a[pos:pos+(2000 if not j else 3300)].copy()
   if len(unit)<240:return
   unit*=np.exp(-np.arange(len(unit))/(600 if not j else 1080))
   unit/=max(.001,float(abs(unit).max()))
   for h in hits:
    pitch=rng.uniform(1.05,1.48) if dense else rng.uniform(.83,1.19)
    i=round((h+(m['delay']-zero)*.19)*24000);b=resample(unit,round(len(unit)/pitch))
    gain=rng.uniform(.46,1)*(1-.52*h/hits[-1])*(.51 if j else 1)
    y[i:i+len(b)]+=gain*b;m['events'].append([i,round(pitch,4),round(gain,4)])
 y=y[:np.flatnonzero(abs(y)>.001)[-1]+2]
 y*=min(.72/abs(y).max(),.107/y.std())
 if not np.isfinite(y).all() or y.std()<.025 or len(y)<2400:return
 dst=folder(root);dst.mkdir(exist_ok=True,parents=True)
 tmp=dst/(key+'.'+str(os.getpid())+'.'+str(threading.get_ident())+'.tmp')
 try:
  sf.write(tmp,y,24000,format='FLAC',subtype='PCM_16')
  if sf.info(tmp).frames!=len(y):return
  meta=dict(recipe=spec,layers=[m for a,m in layers],peak=float(abs(y).max()),rms=float(y.std()),duration=len(y)/24000)
  js=tmp.with_suffix('.tmpjson');js.write_text(json.dumps(meta,ensure_ascii=False,indent=2),'utf8');js.replace(dst/(key+'.json'))
  tmp.replace(dst/(key+'.flac'))
  return key
 finally:tmp.unlink(missing_ok=True)
def ensure(root,spec):
 try:return create(Path(root),spec)
 except (Exception,) as e:
  import logging
  logging.getLogger(__name__).warning('Eagle Foley %s: %s',spec,e)


from concurrent.futures import ThreadPoolExecutor
POOL=ThreadPoolExecutor(2,thread_name_prefix='EagleFoley')
ACTION=re.compile('作响|声|响|鸣|颤|弹|吱|噼啪|噗|吼|碾|咯|咔|嘶|嗡|剐|轧|刮|扭|爆|撞|崩|滴|鼓|震|敲|磕|滚|摩擦|撕|旋转|转动|拔出|抽出|拉开|挤出|冒出|断裂|绞|迸|迭|沸腾|崩|拍打|飞过|擦过|穿透|划过|喷出|滑过|摩挲|滑落|吹动|扯开|摇晃|碎开|啮合|剥开|拧|抖|溅|掀|掰|砸|抛|刺|坠|绽|轰|锵|哗|掠|压碎|震动')
NO=re.compile('笑声|声音|低声|轻声|大声|高声|出声|叫声|人声|说话|说着|喊声|脚步声|呼吸|叫喊|眼神|嗓音|没响|没有|无声|嗓子|动静也没|喃喃|未响|心里|心头|脑海|锁链|铁链|链条|琴声|乐声|歌声|钢琴|BGM|抹去|擦脸|擦去|擦掉|呻吟|喘息|并不|好似|犹如|就像|好像|默默|悄无|静音|寂静')
def candidates(parts,spoken,hits,novel=None):
 fixed={(i,c) for i,k,a,c in bf.candidates(parts,spoken)}
 for i,(p,line) in enumerate(zip(parts,spoken)):
  if not line.startswith('<|speaker:0|>') or re.search('[“「『]|心声|传音',p):continue
  for m in re.finditer('[一-龥]{4,}',p):
   c=m[0]
   if (i,c) in fixed or bf.NEG.search(c) or NO.search(c):continue
   a=ACTION.search(c)
   if not a and novel and (i,m.start()) in novel:a=re.search('.+',c)
   if not a:continue
   if any((rank>=2 or k in c) and m.start()<=pos<m.end() and cue.files('SFX',k) for pos,k,_,rank in hits.get(i,[])):continue
   begin=max(0,min(len(c)-8,a.start()-4));anchor=c[begin:begin+8]
   if p.count(anchor)==1:
    yield i,anchor,c
    break
PROMPT="""广播剧拟音。括号内实际发生的罕见动作才设计音效，普通动作、比喻、否定、无声、对话选略。每行独立，不得串用别行物件。格式为编号|略 或 编号|主体/频段音高延迟·细节/频段音高延迟。主体从该行提示里选最能代表实物的声源，细节自由选另一种现实中可录制的材料或动作（如砂砾、齿轮、硬币、玻璃、木块、冲击、气流、石子、摩擦），避开抽象词。两层频段不同。颗粒可借砂砾，旋转可借齿轮，弹开可借气流，避免复述同一材质。低中高为频段，沉原亮为音高，数字0至4为延迟档。例 1|石块/中原0·碎冰/高亮1。"""
def hints(db,c):
 words=[]
 for n in (4,3,2):
  for i in range(len(c)-n+1):
   word=c[i:i+n]
   if any(word in w for w in words) or re.search('突然|出来|里面|发出|飞快|倒扣|一把|柜台|一串|里的|一个|地上|转动|细碎|快速|飞出|滚过|碰到|进了|上面|慢慢|什么|重重|一下|周围|不知|地面|瞬间|开始|响起|物体|噼啪|声音|咔嗒|弹出|下来|起来|滑过|摩擦|移动|落下|掉落|爆出|敲击|打开|落地|推开|身体|穿过|经过|摇晃|撞击|飞过',word):continue
   if word.endswith(('里','上','了','着','中','下','的','进','声','地','一','在','飞')) or word.startswith(('里','了','在','把','的','噗','一')):continue
   if any(fits(r[0],word) for r in db.execute('select title from clips where clips match ? and instr(title,?) limit 10',(' AND '.join(sorted(tokens(word))),word))):words.append(word)
   if len(words)>=6:return words
 return words
def recent(cfg,ident):
 try:return (cfg/'actions'/(ident+'.skip')).stat().st_mtime>max(time.time()-86400,(cfg/'open.sqlite').stat().st_mtime)
 except OSError:return False
def plan(task,parts,spoken,hits,root=cue.LIB,novel=None):
 try:return _plan(task,parts,spoken,hits,root,novel)
 except (OSError,sqlite3.Error,ValueError):
  task.guard()
  return [],dict(reused=0,created=0,asked=0,skipped=0,index_error=True),{}, {},time.perf_counter()
def _plan(task,parts,spoken,hits,root,novel):
 t=time.perf_counter();root=Path(root);cfg=bf.config(root)
 rows=[];stats=dict(reused=0,created=0,asked=0,skipped=0)
 work={};pending={}
 for i,a,c in candidates(parts,spoken,hits,novel):
  ident=digest('ctx6:'+c)
  ref=cfg/'actions'/ident
  try:key=ref.read_text('utf8')
  except OSError:key=''
  if lookup(root,key):rows.append([i,key,a]);stats['reused']+=1
  elif (cfg/'open.sqlite').exists() and not recent(cfg,ident):work.setdefault(ident,[]).append((i,a,c))
 todo=sorted(work,key=lambda h:not(novel and any(i==work[h][0][0] for i,b in novel)))[:min(16,4+sum(map(len,parts))//650)]
 for j in range(0,len(todo),5):
  task.guard();batch=todo[j:j+5];stats['asked']+=len(batch)
  ctx=[];rules=[];options={}
  with contextlib.closing(sqlite3.connect((cfg/'open.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
   for n,h in enumerate(batch,1):
    i,a,c=work[h][0];pos=parts[i].find(c)
    choices=hints(db,c[:32]);options[n]=choices
    ctx.append(str(n)+'|'+parts[i][max(0,pos-15):pos]+'（'+c[:48]+'）'+parts[i][pos+len(c):pos+len(c)+12]+' 主体提示：'+('、'.join(choices) or '自选'))
    pick='('+' | '.join('"'+k+'"' for k in choices)+')' if choices else 'word'
    rules.append(f'item{chr(97+n)} ::= "略" | {pick} tone "·" word tone ("·" word tone)?')
  grammar='root ::= '+' "\\n" '.join(f'"{n}|" item{chr(97+n)}' for n in range(1,len(batch)+1))+'\n'+'\n'.join(rules)+'\nword ::= [一-龥]{2,3}\ntone ::= "/" [低中高] [沉原亮] [0-4]'
  try:
   msg=task.post(dict(messages=[dict(role='system',content=PROMPT),dict(role='user',content='\n'.join(ctx))],grammar=grammar,temperature=0,max_tokens=50*len(batch)+10,cache_prompt=True))['choices'][0]['message']['content']
   answers=dict(l.split('|',1) for l in msg.splitlines() if '|' in l)
  except Exception:
   task.guard();continue
  retry=[]
  for n,h in enumerate(batch,1):
   response=answers.get(str(n),'')
   if response=='略':
    with contextlib.suppress(OSError):
     (cfg/'actions').mkdir(exist_ok=True);(cfg/'actions'/(h+'.skip')).touch()
   units=response.split('·')
   spec=''.join(u.split('/')[0] for u in units[:2])+'·'+response.replace('/','')
   if not re.fullmatch(SPEC,spec):stats['skipped']+=1;continue
   with contextlib.closing(sqlite3.connect((cfg/'open.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
    found=[u for u in spec.split('·')[1:] if query(db,u[:-3])]
   if not found or found[0]!=spec.split('·')[1] or len({u[-3] for u in found})<2:
    retry.append((h,response));continue
   if spec not in pending:pending[spec]=(POOL.submit(ensure,root,spec),[],bool(lookup(root,keyfor(spec))))
   pending[spec][1].append(h)
  if retry and j==0:
   # Ground a second, short request in real indexed materials. Never random-fill.
   with contextlib.closing(sqlite3.connect((cfg/'open.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
    pool=[k for k in '砂砾 石子 碎石 玻璃 陶瓷 硬币 钢珠 铁桶 木块 金属 沙子 纸张 石头 泥土 水滴 布料 树枝 塑料 齿轮 发条 气流 摩擦 滚动 敲击 弹出 水花 碎冰 火焰 电流 水流 铜盆'.split() if query(db,k)]
    for h,resp in retry:
     for u in resp.split('·'):
      k=u.split('/')[0]
      if k not in pool and query(db,k):pool.append(k)
   if len(pool)>=2:
    rule='root ::= '+' "\\n" '.join(f'"{n}|" choice' for n in range(1,len(retry)+1))+'\nchoice ::= "略" | source "·" source\nsource ::= '+' | '.join('"'+k+'"' for k in pool)
    ask='\n'.join(f'{n}|{work[h][0][2][:50]}' for n,(h,r) in enumerate(retry,1))
    try:
     task.guard()
     result=task.post(dict(messages=[dict(role='system',content='拟音备选。原素材缺失，按听感挑两种不同的现成声源模拟括号内动作。第一种中低频主体，第二种高频细节。颗粒滚动可借石子，硬容器可借金属。逐行编号|主体·细节，无合适则略。可选：'+'、'.join(pool)),dict(role='user',content=ask)],grammar=rule,temperature=0,max_tokens=18*len(retry)+6,cache_prompt=True))
     alternatives=dict(l.split('|',1) for l in result['choices'][0]['message']['content'].splitlines() if '|' in l)
    except Exception:
     task.guard();alternatives={}
    for n,(h,old) in enumerate(retry,1):
     u,_,z=alternatives.get(str(n),'').partition('·')
     if u not in pool or z not in pool or u==z:stats['skipped']+=1;continue
     clause=work[h][0][2]
     solid=re.search('盆|碗|缸|铁桶|铜桶|金属桶|盘子|杯子|陶片|铜盘|锅|瓷器|铁盒',clause) and not re.search('水|湿|雨|酒|流体|液|汤|汁|泼|倒入|溅',clause)
     if solid:
      body=next((word for word in pool if word in clause and re.search('盆|碗|缸|桶|盘|杯|锅|盒',word)),'金属')
      if u in ('水滴','水花','水流',body):u=z
      if u in ('水滴','水花','水流',body):stats['skipped']+=1;continue
      z=body
     if solid and re.search('一把|一捧|细碎|颗粒|一串|一堆|纷纷|散落',clause):
      if u in ('砂砾','沙子','碎石','石子'):u='小石子'
      if z=='金属' and '桶' in clause:z='金属桶'
      spec=(('密落' if re.search('一把|一捧|一堆',clause) else '散落')+u+z)[:8]+'·'+u+'中亮0·'+z+'高原1'
     else:spec=u+z+'·'+u+'中原0·'+z+('低原1' if solid else '高原1')
     if spec not in pending:pending[spec]=(POOL.submit(ensure,root,spec),[],bool(lookup(root,keyfor(spec))))
     pending[spec][1].append(h)
  elif retry:stats['skipped']+=len(retry)
 return rows,stats,pending,work,t
def finish(bundle,root=cue.LIB):
 rows,stats,pending,work,t=bundle
 deadline=time.perf_counter()+2.5
 for spec,(future,ids,old) in pending.items():
  try:key=future.result(timeout=max(0,deadline-time.perf_counter()))
  except TimeoutError:key=None
  if not key:
   stats['skipped']+=1
   if future.done() and (bf.config(root)/'images.txt').exists():
    with contextlib.suppress(OSError):
     if Path((bf.config(root)/'images.txt').read_text('utf-8-sig').strip()).is_dir():
      for h in ids:
       d=bf.config(root)/'actions';d.mkdir(exist_ok=True);(d/(h+'.skip')).touch()
   continue
  stats['reused' if old else 'created']+=1
  for h in ids:
   try:
    d=bf.config(root)/'actions';d.mkdir(exist_ok=True)
    p=d/h;tmp=p.with_suffix('.tmp');tmp.write_text(key,'utf8');tmp.replace(p)
   except OSError:pass
   rows.extend([i,key,a] for i,a,c in work[h])
 stats['elapsed']=round(time.perf_counter()-t,4)
 return sorted(rows),stats
def attach(out,parts,spoken,layout,starts,root,amount):
 if not layout or amount<45:return
 pos={x:i for i,x in enumerate(starts)} if starts is not None else None
 last={}
 for i,key,a in layout.get('designs',[]):
  if pos is not None:i=pos.get(layout['starts'][i],-1)
  if not 0<=i<len(parts) or parts[i].count(a)!=1 or not lookup(root,key) or i-last.get(key,-4)<3:continue
  q=out.setdefault(str(i),[])
  if any(b=='VOICE' or b=='MIX' and (o.get('静默') or o.get('动作')=='关闭' or o.get('距离') in ('隔门','心声')) or b=='SFX' and (k.startswith('NSFW/') or k==SLOT or not o.get('锚') or abs(parts[i].find(o['锚'])-parts[i].find(a))<5) for b,k,o in q):continue
  if sum(o.get('连击',1) for b,k,o in q if b=='SFX')>=15:continue
  q.append(['SFX',SLOT,{'锚':a,'音型':key,'增益':-4,'偏移':-.05,'_f6':True}]);last[key]=i


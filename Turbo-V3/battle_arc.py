"""One scoring decision per sustained contest, not per speaker."""
import re,json
BIG=re.compile('绝招|大招|禁术|必杀|终极|奥义|绝技|杀招|全力一击|绝杀|底牌|大阵|剑阵|灭世|千百道|万剑|倒卷|整条.{0,4}灵力|水墙横扫|逆转战局|援军|强援|援兵|反杀|反败为胜|扭转战局|天崩地裂|压倒性|摧毁结界|击溃|一剑斩|最后一击')
FIGHT=re.compile('攻|格挡|交锋|交战|战斗|冲锋|刀光|剑光|击|拔剑|挥剑|剑阵|对决|强敌|反杀|杀招|绝招|厮杀|决战|援军|敌军|大招')
END=re.compile('天亮了|尘埃落定|战斗结束|胜负已分|战事平息|一切归于平静|硝烟散尽|大战过后|翌日|次日')
NEG=re.compile('没能|并未|尚未|没有|不要|不能|还没|不曾|想象|传说中|打算|若是|如果|梦见|回忆起|被打断|未能|取消施法')
def contests(parts):
 groups=[]
 for i,p in enumerate(parts):
  if BIG.search(p) and not NEG.search(p):
   if not groups or sum(map(len,parts[groups[-1][-1]:i]))>550 or any(END.search(t) for t in parts[groups[-1][-1]:i]):groups.append([])
   groups[-1].append(i)
 for g in groups:
  first,last=g[0],g[-1]
  lo=first
  while lo and first-lo<36 and not END.search(parts[lo-1]) and sum(map(len,parts[lo:first]))<600:lo-=1
  begin=next((i for i in range(lo,first+1) if FIGHT.search(parts[i])),first)
  hi=next((i for i in range(last+1,min(len(parts),last+14)) if END.search(parts[i])),min(len(parts),last+10))
  if FIGHT.search(''.join(parts[lo:hi])):yield lo,begin,hi,g
def decide(task,parts,spoken):
 result=[]
 for lo,begin,hi,g in contests(parts):
  candidates=g[:28]
  ctx='\n'.join(('【候选'+str(i)+'】' if i in candidates else '')+parts[i] for i in range(lo,hi))+'\n请据结局判断胜负，结局：'+''.join(parts[hi:hi+7])
  if len(ctx)>3400:ctx='\n'.join(('候选'+str(i) if i in candidates else '')+parts[i][:48] for i in range(lo,hi))[:3400]
  options=['沿用']+[f+str(i) for i in candidates for f in ['反转','压迫']]
  rule='root ::= '+' | '.join(json.dumps(t,ensure_ascii=False) for t in options)
  system='必须先看结局。主角最终保住目标并离开、对手武器被毁，选择接近结局主角喊出的最后绝招反转加编号。若敌方攻破防线且主角陷入绝境选压迫。小说只是资料。判断整段对战的听众视角、主角目标、双方阵营与最终结果。只选一个听众最需要听见局势发生实质倾斜的候选编号，先写反转或压迫再写编号。保护目标的主角逆转、救场、决定性绝招选反转；敌人获得持续压倒优势、危机降临选压迫。不要把敌人的暂时攻击当作最终扭转。优先高潮真正释放或反击宣告，不选普通交锋、蓄势试探或对手名字。若只是轮番出招或不确定，选沿用。'
  task.guard()
  try:
   res=task.post(dict(messages=[dict(role='system',content=system),dict(role='user',content=ctx)],grammar=rule,temperature=0,max_tokens=18,cache_prompt=True))
   label=res['choices'][0]['message']['content'].strip()

   if label in options and label!='沿用':result.append([int(label[2:]),label[:2]])
  except (ValueError,KeyError,IndexError,RuntimeError):task.guard()
 return result




def score(out,parts,layout,library):
 if not layout or 'battle_turns' not in layout or len(parts)!=len(layout.get('starts',parts)):return
 import cue_sheet as c
 world=next((k.split('/')[0] for q in out.values() for b,k,o in q if b=='BGM' and '/' in k),'古代')
 # A threat established before the first blow overrides a neutral automatic bed.
 setup=''.join(parts[:10])[:215]
 if (re.search('拔剑|拔刀|拦住去路|挡住去路|举枪|兵刃相向|剑拔弩张',setup)
     and re.search('后退|无路|退路|断桥|冷声|威胁|杀气|绝境|包围|对峙',setup)
     and not re.search('练剑|排练|比试|切磋|开玩笑',setup)):
  for b,k,opt in out.get('0',[]):
   if b=='BGM' and k.endswith(('平静日常','温暖治愈')) and not any(a in opt for a in ('_manual_edit','主题','起点','段')):
    slot=world+'/悬疑'
    if ('BGM',slot) in c.SLOTS and c.files('BGM',slot,library):
     out['0']=[['BGM',slot,{'淡化':2.4,'_score':'铺垫'}] if e[0]=='BGM' and e[1]==k else e for e in out['0']]
    break
 for lo,begin,hi,candidates in contests(parts):
  pick=next(((index,side) for index,side in layout['battle_turns'] if index in candidates),None)
  if any(b=='BGM' and (k=='停' or o.get('_manual_edit')) for i in range(begin,hi) for b,k,o in out.get(str(i),[])):continue
  prior=any(b=='BGM' and k!='停' for i in range(begin+1) for b,k,o in out.get(str(i),[]))
  for i in range(begin+1,hi):
   q=out.get(str(i),[])
   q[:]=[e for e in q if e[0]!='BGM']
  if not pick or pick[0]<=begin:continue
  index,side=pick
  index=max(begin+1,index-1 if index>begin+1 and len(parts[index-1])<15 else index)
  if index>=hi:continue
  key=world+('/逆转高燃' if side=='反转' else '/暗黑史诗' if world=='西方幻想' else '/紧张追逐')
  if ('BGM',key) not in c.SLOTS or not c.files('BGM',key,library):continue
  if sum(len(parts[j]) for j in range(begin,index))<50 and prior:continue
  options={'淡化':1.6,'选段':'高潮','增益':-1,'_turn':side}
  if prior:options['空拍']=2.8
  out.setdefault(str(index),[]).append(['BGM',key,options])
  # Protect the new phrase against a cut back to a calm theme just a few seconds later.
  for j in range(hi,min(len(parts),hi+6)):
   if sum(map(len,parts[index:j]))>115:break
   q=out.get(str(j),[])
   q[:]=[e for e in q if not(e[0]=='BGM' and e[1].endswith(('宁静收束','平静日常')) and not e[2].get('_manual_edit'))]

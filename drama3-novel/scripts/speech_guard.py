"""Drama 3 duration guard. Only the synthesis copy is normalized."""
import re
import numpy as np
def plain(s):return re.sub(r'<\|speaker:\d+\|>|\[[a-z_ ]+\]','',s).strip()
def normalize(s):
 if re.match(r'^(?:<\|speaker:\d+\|>)?(?:\[[a-z_ ]+\])?\s*[啊哈唔嗯哦呜哎呀哼噢唉诶]+[—…！？!~～]{3,}',s):
  return re.sub('[—…！？!~～]{2,}','，',s).strip('，')+'。'
 return s
def limits(s):
 text=plain(s);count=len(re.findall(r'[\u3400-\u9fff]|[0-9A-Za-z]+',text))
 pauses=len(re.findall('[，。！？；、…—,.!?]+',text))
 return max(4.2,min(49,2.3+.45*count+.26*min(10,pauses))),count
def abnormal(s,x,sr):
 cap,n=limits(s)
 if sr<=0 or not len(x):return True
 secs=len(x)/sr
 if secs>cap or secs<min(.073*n,4):return True
 if secs<7 or secs<.27*n:return False
 # A recurrent breath loop has almost identical short-time envelopes at regular intervals.
 hop=max(1,round(sr*.02))
 y=x[:len(x)//hop*hop].reshape(-1,hop)
 a=np.log(np.mean(y*y,axis=1)+1e-8);a-=a.mean()
 for j in range(22,min(116,len(a)//4)):
  b=a[:-j];c=a[j:]
  if np.dot(b,c)>.88*np.sqrt(np.dot(b,b)*np.dot(c,c))+1e-7:return True
 return False
def guarded(run,s,seed):
 limit,n=limits(s)
 for k in range(3):
  t=normalize(s)
  if k:t=re.sub(r'[，、…—。！？!?~～]{1,}','，',t).strip('，')+'。'
  x,sr=run(t,(seed+137*k)%2147483647,min(1200,max(140,round(22*(limit+1.5)))))
  if not abnormal(s,x,sr):return x,sr
 raise ValueError('本句合成时长或重复节奏异常，已重试两次。请在单句修正中检查连续拖音与标点。')

"""Bounded metering in the offline mix. No second decode."""
import numpy as np
def meter(q,i,y,voice,wet,seq,last):
 def warn(t):
    q['count']=q.get('count',0)+1
    if len(q.setdefault('notes',[]))<40:q['notes'].append(f'第 {i+1} 段 · '+t)
 if not len(y) or not np.isfinite(y).all():raise ValueError('混音包含空白或非有限值')
 pk=float(abs(y).max());q['peak']=max(q.get('peak',0),min(.86,pk));q['segments']=i+1
 if np.mean(abs(y)>.86)>.001:warn('限幅频繁，复核总增益')
 if q.get('end') is not None and np.max(abs(y[0]-q['end']))>.21:warn('段落接缝跳变')
 q['end']=y[-1].tolist()
 if last and np.max(abs(y[-1]))>.01:warn('结尾残留电平')
 n=len(y)//6000
 if n:
    a,b=[np.mean((z[:n*6000:4]**2).reshape(n,-1),axis=1) for z in (voice,wet)]
    speaking=a>.00035
    risk=(b>a*.8)&speaking
    if risk.sum()>=2 and risk.sum()>.23*speaking.sum():warn('背景接近人声响度，复听对白')
 files=[(e[1],e[2]) for e in seq if e[0]=='SFX' and e[2] and not e[-1].get('印记')]
 if len(files)!=len(set(files)):warn('同段重复音效素材')
 for b,k,f,o in seq:
    if b=='BGM' and o.get('_sync') and o.get('_auto_music') and not o.get('_accent'):warn('没有可靠重音，使用能量选段')
def summary(q):
 if not q:return '旧缓存没有质检记录。重新混音后可查看。'
 return '已保存混音 · %d 段 · 采样峰值 %.2f dBFS · %d 项提示\n'%(q.get('segments',0),20*np.log10(max(q.get('peak',0),1e-8)),q.get('count',0))+'\n'.join(q.get('notes',[])[:15])+'\n按短时能量筛查，非主观听感评分。'



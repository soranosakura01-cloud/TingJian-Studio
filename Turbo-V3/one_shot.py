"""Split repeated takes at quiet gaps. Times are always relative to native audio."""
import numpy as np
def ranges(x,sr):
    step=max(1,round(sr*.01))
    if x.ndim>1:x=x.mean(1)
    if len(x)<step*8:return [(0,len(x))]
    power=np.sqrt(np.mean(np.pad(x,(0,-len(x)%step)).reshape(-1,step)**2,axis=1))
    peak=power.max()
    threshold=max(.00003,peak*.032,min(peak*.16,np.percentile(power,14)*3))
    loud=np.flatnonzero(power>=threshold)
    hits=[]
    for chunk in np.split(loud,np.where(np.diff(loud)>11)[0]+1):
        if not len(chunk) or power[chunk].max()<peak*.13:continue
        a=max(0,(int(chunk[0])-3)*step);b=min(len(x),(int(chunk[-1])+9)*step)
        if b>a:hits.append((a,b))
    return hits or [(0,len(x))]
SHORT={'拍桌':.65,'震袖':.60,'甲片轻响':.65,'衣料轻动':.78,'劈柴':.88,'木轴吱呀':1.25,'拍肩':.68,'衣料摩擦':1.15,'转身':.95,'拍手':.64,'敲击':.85,'脚步':.86,'石板脚步':.86,'木地板脚步':.86,'雪地脚步':.9,'草地脚步':.9,'酒杯轻碰':1.4,'杯子落桌':.95,'铠甲撞击':1.2,'刀剑碰撞':1.65,'水滴':1.3,'水花':1.65,'挥棍':.82,'拳击':.65,'踢击':.7,'铁砧锻打':1.15,'拔刀':1.25,'收刀':1.25,'刀锋破空':.85,'耳光':.6,'吞咽':1.1,'开门':1.8,'关门':1.4,'翻书':1.4,'弩箭发射':1.1,'箭中目标':1.1,'格挡':1.1,'翅膀拍动':1.3,'落地':1.2,'椅子移动':1.4,'钥匙':1.2,'拍案':.66,'锁扣':.75,'枪响':1.9,'放箭':1.2,'剑鸣':2.3,'钱币落桌':1.45,'拍击':.72}
def window(src,slot,opt,index):
    sr=24000
    end=min(src.n,int(sr*opt.get('时长',12)))
    if opt.get('切片')=='原样' or (slot not in SHORT and opt.get('切片')!='单次'):return 0,end
    if not hasattr(src,'takes'):
        src.takes=ranges(src.read(0,min(src.n,sr*14)),sr)
    a,b=src.takes[index%len(src.takes)]
    return a,min(b,a+end,a+round(sr*SHORT.get(slot,2.5)))


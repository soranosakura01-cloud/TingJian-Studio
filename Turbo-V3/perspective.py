"""Event selection independent of speech generation. Dynamics run on existing buses."""
import re,hashlib
import numpy as np
from scipy.signal import butter,sosfilt
from functools import lru_cache
R=24000
OBJECTS={'小铜铃':'小铜铃|铜铃|铃铛','钥匙串':'钥匙串|一串钥匙','钱袋轻摇':'钱袋|钱囊','甲片轻响':'甲片|锁子甲|铠甲','木轴吱呀':'轮椅|木轮','敲击':'手杖|拐杖|拐棍'}
NEG='如果|并未|没有|没听|听不到|从未|不曾|想象|仿佛|好像|犹如|还没|打算|正要|准备|梦见|想起|早已消失|没响|不响'
DIST='楼上|楼下|头顶|天花板|隔壁|门外|门后|隔墙|墙那边|隔着门|隔着墙|屋里|窗外|远处|远方|巷口|走廊尽头'
SOUND='传来|响起|响了|响动|声音|听见|听到|听清|听出|声响|作响|声|动静|叮当|叮铃|咚咚'
def auto(o):return isinstance(o,dict) and (o.get('_model') or o.get('_detail') or o.get('_f6'))
def tie(q,p,st,people,aliases,mem,library,amount,life,space,drama,prev):
    import cue_sheet as cue
    opt=next((o for b,k,o in q if b=='MIX'),{})
    if opt.get('静默') or opt.get('动作')=='关闭':return
    # A unique anchor and a bounded number of shots keep schedules stable on re-import.
    def place(key,word,db,pan='0',lag=0,**params):
        if not word or p.count(word)!=1 or not re.fullmatch(r'\w{1,24}',word):return
        old=[e for e in q if e[0]=='SFX' and e[1]==key]
        if any(not auto(e[-1]) for e in old):return
        if any(e[-1].get('_f6')=='听觉叙事' for e in old):return
        if not cue.files('SFX',key,library):return
        rest=[e for e in q if e[0]=='SFX' and e not in old]
        if len(rest)>=6 or sum(e[-1].get('连击',1) for e in rest)+params.get('连击',1)>16:return
        for e in old:q.remove(e)
        q.append(['SFX',key,dict(锚=word,增益=db,声像=pan,偏移=lag,_f6='听觉叙事',**params)])
    for e in q[:]:
        b,k,o=e
        if b!='SFX' or not auto(o):continue
        need={'小铜铃':'铃','黄铜手铃':'铃','铜风铃':'铃','风刃':'风刃|风刀|法术','收刀':'刀|入鞘','拍手':'拍手|鼓掌|拍掌|掌声','门闩滑动':'门闩|插销','震袖':'甩|袖|猛然|挥|惊|怒|喝道|袍','水滴':'水滴|滴落|雨滴|滴答|水珠|滴下','木轴吱呀':'木轴|吱呀|辘轳|车轴','电流':'电击|电弧|放电|电流窜|触电|闪电'}
        if o.get('_model') and k in need and not re.search(need[k],p):q.remove(e)
    if not amount:return
    for m in re.finditer('[^，。！？；：…]+',p):
        c=m[0]
        if re.search(NEG,c):continue
        around=p[max(0,m.start()-17):m.end()]
        def word(rx):
            return next((z[0] for z in re.finditer(rx,c) if p.count(z[0])==1),None)
        if life:
            for key,rx in OBJECTS.items():
                hit=re.search(rx,c)
                if not hit:continue
                who=[(c.rfind(a),a) for a in aliases if a in c[:hit.start()]]
                carry=re.search('腰间|身上|手里|随身|挂着|戴着|总带|拄着|系着|别着|佩着|拴着|常带',c)
                owner=max(who)[1] if who else ''
                if owner and re.search('交给|取下|摘下|丢掉|解下|扔掉|放下',c):
                    mem.setdefault(owner,{}).pop('signature',None);continue
                if owner and carry:
                    files=cue.files('SFX',key,library)
                    if files:
                        num=2 if key=='小铜铃' and len(files)>1 else 1+int(hashlib.sha256((owner+key).encode()).hexdigest()[:6],16)%min(len(files),99)
                        mem.setdefault(owner,{})['signature']=[key,num]
                known={a:info['signature'] for a,info in mem.items() if isinstance(info,dict) and info.get('signature',[None])[0]==key}
                if not owner and len(known)==1 and re.search('熟悉|认得|听出|又响|那枚|那串|那个|那根|那只|老样子',c):owner=next(iter(known))
                if owner not in known:
                    if re.search('攥着|握着|静静|躺着|看见|放着',c) and not re.search(SOUND,c):
                        for e in q[:]:
                            if e[0]=='SFX' and e[1]==key and auto(e[-1]):q.remove(e)
                    continue
                audible=re.search(SOUND+'|晃|撞|走|跑|摇|擦|轻碰|敲|杵|落地',c)
                if not audible and not carry:continue
                if not audible and not re.search('总|常|每当|习惯',c):continue
                for e in q[:]:
                    if e[0]=='SFX' and e[1] in ('铃铛','黄铜手铃','小铜铃') and '铃' in key and auto(e[-1]):q.remove(e)
                place(key,word(rx),-9 if audible else -14,'30>10' if audible else '14',.04,印记=owner,取样=known[owner][1],听感='聚焦' if audible else '自然',时长=1.55)
        if space and amount>=35 and re.search(DIST,around) and re.search(SOUND,c):
            for rx,key in [('椅子|桌椅|挪椅|拖椅','椅子移动'),('敲门|叩门|敲了敲门|叩响','敲门'),('脚步|踏步','木地板脚步' if re.search('楼上|木板',around) else '脚步'),('马车','马车驶过'),('狗叫|犬吠','狗叫'),('关门|摔门','关门'),('玻璃破碎','玻璃破碎')]:
                if not re.search(rx,c):continue
                focus=bool(re.search('侧耳|凝神|竖起耳|屏息|仔细听|注意|听清|仔细辨|循声|细听',p+prev[-10:]))
                block='楼上' if re.search('楼上|头顶|天花板',around) else '隔墙' if re.search('隔|门|墙|屋里',around) else '远景'
                side='-45' if '左' in around else '45' if '右' in around else '16' if block=='楼上' else '-32'
                if '脚步' in key:
                    for e in q[:]:
                        if e[0]=='SFX' and e[1] in ('脚步','木地板脚步','石板脚步') and auto(e[-1]):q.remove(e)
                repeat=2 if re.search('两下|两声|一串|接连|一阵脚步',c) else 1
                place(key,word(rx),-6 if focus else -9,side,0,听感='聚焦' if focus else '自然',遮挡=block,切片='单次',连击=repeat,间隔=.39,时长=1.35)
                break
        if not drama:continue
        if re.search('心跳|心脏.{0,4}(?:狂跳|砰砰|猛跳)',c) and re.search('自己|只听|耳边|心跳加|心跳声|狂跳|如鼓|砰砰|剧烈',around):
            place('心跳',word('心跳|心脏'),-8,听感='内听',时长=2.6,取样=2)
        elif re.search('耳鸣|耳中嗡|耳朵嗡',c):
            place('耳鸣',word('耳鸣|耳中|耳朵'),-17,听感='内听',时长=1.7)
        if re.search('只剩|只听|仅剩|唯有|唯独',around) and re.search('呼吸|喘息',c) and not re.search('屏住|停住|停止',c):
            place('呼吸',word('呼吸|喘息'),-9,lag=-.38,听感='抽离',时长=1.85,取样=1)
        elif re.search('万籁俱寂|四周突然安静|世界仿佛静止|所有的声音都退去|周围的声音消失',c) and not re.search('呼吸|喘息',p):
            place('心跳',word('万籁俱寂|四周|声音|世界'),-18,听感='抽离',时长=1.3)
    if drama and re.search('侧耳|凝神细听|竖起耳朵|循声|注意到|听清',p):
        for e in q:
            if e[0]=='SFX' and auto(e[-1]) and e[1] in ('钥匙串','敲门','脚步','马车驶过','小铜铃','猫叫','椅子移动','门闩滑动','狗叫','木地板脚步'):
                e[-1]['听感']='聚焦';break

@lru_cache(None)
def filt(freq):return butter(2,freq,fs=R,output='sos').astype('f')
def process(shots,bed,lead,n):
    if not shots:return
    for start,mode in shots:
        if mode not in ('内听','聚焦','抽离','水下','震后','失焦','肃静'):continue
        lo=max(0,start-int(.58*R));end=min(n,start+int((3.1 if mode!='聚焦' else 2.2)*R))
        if end<=lo:continue
        t=(np.arange(lo,end,dtype='f')-start)/R
        a=np.minimum(np.clip((t+.58)/.68,0,1),np.clip(((2.2 if mode=='聚焦' else 3.1)-t)/.92,0,1))
        a=(a*a*(3-2*a))[:,None]
        x=bed[lo:end]
        if mode=='聚焦':x*=1-.53*a
        elif mode=='抽离':x*=1-.975*a
        elif mode=='肃静':x*=1-.84*a
        else:
            hz,amp=FILTER.get(mode,(900,.31))
            x+=a*(amp*sosfilt(filt(hz),x,axis=0)-x)
def shade(t,y):
    block=t['opt'].get('遮挡')
    if block in ('隔墙','楼上','远景'):
        hz={'隔墙':1450,'楼上':900,'远景':2850}[block]
        y,zi=sosfilt(filt(hz),y,axis=0,zi=t.get('_zi',np.zeros((1,2,2),'f')))
        # Short sources can cross a sentence. Checkpoints stay JSON compatible.
        t['_zi']=zi.tolist()
    if t['opt'].get('听感')=='聚焦':y=y*1.18
    return y


FILTER={'水下':(510,.59),'震后':(715,.19),'失焦':(1250,.38),'内听':(900,.31)}

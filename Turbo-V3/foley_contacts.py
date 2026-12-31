"""Contextual contact sounds. Restrict guesses to narrated actions."""
import re
from foley_v2 import DENY,generated
RULES="""
丝绸轻擦 绸缎?|丝袍|丝裙|纱衣 轻擦|擦过|窸窣|拂过|摩挲 衣料摩擦,衣料轻动,衣袍摆动,袖口轻擦
丝绸急摆 绸缎?|丝袍|丝裙|纱衣 甩袖|猛甩|急摆|猛地一甩|猛地转身|一挥 震袖,衣袍摆动,衣料摩擦
挽袖 衣袖|袖子|袖口|袍袖|挽袖 挽起|卷起|撸起|挽了挽|挽袖 袖口轻擦,衣料摩擦,衣料轻动
系腰带 腰带|腰封|束带 系好|系上|系紧|勒紧|束紧|扎紧|扣紧 衣料摩擦
包袱开合 包袱|荷包|布袋 翻开|打开|探入|探向|疾探|解开|翻找|伸进|掏出 布衣摩擦
背包起落 背包|书包 放下|背起|卸下|甩下|扔下|拎起|摘下 衣料摩擦
取放手机 手机 掏出|取出|摸出|塞回|揣进|揣回 衣料轻动
掰指节 指关节|指节|手指 掰响|捏得咔|捏响|掰得咔|掰了掰 -
指尖搓动 指尖|手指|指腹|指头 搓了搓|轻搓|搓动|捻动|互搓 搓手
翻找零钱 零钱|铜板|铜钱|硬币 翻找|数了数|掏出|摸出|翻出|掏了掏 钱币落桌
钱袋落桌 (?:钱袋|钱囊|钱袋子).{0,10}(?:桌|案|柜台) 落在|砸在|丢在|扔在|搁在|放在|一扔|一丢|一放 钱币落桌
门把转动 门把|门柄|门扶手 转动|一拧|一扭|拧动|扭动|按下|压下|拧开 锁扣
门锁解开 门锁|锁孔|钥匙|开锁 开锁|拧开|转动|解开|打开门锁|旋开|插入锁孔 锁扣,钥匙
木门合拢 木门|柴门|板门 合上|合拢|关上|关紧|掩上|闭合|带上|关了|关住|摔上 关门
铁门合拢 铁门|钢门|金属门 合上|合拢|关上|关紧|闭合|带上|关了|砰然关闭|摔上 关门
滑窗开启 滑窗|推拉窗|窗户|玻璃窗 拉开|推开|滑开|移开 窗户
车门闭合 车门 合上|关上|关紧|关闭|摔上|甩上|带上|砰地关 关门
书本合拢 书本|书册|书页|书卷|典籍|日记本|本子|合上书 合上|合拢|阖上|啪地合|啪的一合 翻书
解开卷轴绑带 (?:卷轴|画轴|画卷).{0,6}(?:丝带|绑带|细绳|绳结) 解开|扯开|松开 -
折扇展开 折扇|纸扇|扇面 展开|打开|甩开|一展|啪地一开|抖开 扇子扇动
拔出瓶塞 瓶塞|软木塞|酒塞 拔出|拔开|拔掉|一拔|啵地 -
撑开雨伞 雨伞|纸伞|油伞|长伞|撑开伞 撑开|撑起|打开|一撑 -
大旗猎猎 旗帜|旌旗|大旗|战旗|军旗 猎猎|翻飞|招展|被风扯|迎风飘 -
马打响鼻 马|坐骑|骏驹|白驹 响鼻|喷鼻 -
绳索绷紧 绳索|绳子|细索|缆绳|麻绳|绳结|绳头 绷紧|拉紧|一拉|猛拉|收紧|扯紧|拽紧 -
绳索断开 绳索|绳子|细索|缆绳|麻绳|绳结|绳头 崩断|绷断|拉断|断开|断裂|扯断|割断|斩断 绳索绷紧
重物入水 石块|巨石|重物|大石|尸体|整个人|砸进|坠入|栽进 (?:砸进|落入|坠入|跌进|栽进|掉进|落进|扑通掉进|摔进)(?:了|一片|冰冷的|漆黑的)?(?:黑水|水里|水中|水面|池中|湖|河|海里|江中|深潭) 落水,水花,水波轻漾
鸟翼扑棱 鸽子|鸽群|飞鸟|乌鸦|麻雀|小鸟|群鸟|雀鸟|鸟儿 扑棱|振翅|拍打翅膀|扑扇|扑腾|展翅|拍翅 鸟群惊飞,翅膀拍动
琴弦断裂 琴弦|筝弦 斩断|崩断|绷断|断裂|断了|割断|扯断 琴弦共振,弦线绷紧
"""
PAT=[(k,re.compile(a),re.compile(b),set(c.split(','))) for k,a,b,c in (r.split() for r in RULES.strip().splitlines())]
SHOE=re.compile('皮靴|长靴|战靴|短靴|靴子|高跟鞋|皮鞋|布鞋')
STEP=re.compile('走近|走远|走过|走上|走向|走来|走去|跑来|跑过|跑远|奔来|奔去|奔过|冲过|经过|踏上|踏住|踏过|踩上|踩在|踩住|踩过|迈上|迈步|远去|走在|踏在|脚步声')
FLOOR=[('木板','木板|木楼梯|木地板|栈桥|木阶|甲板|木桥'),('地毯','地毯|厚毯'),('草地','草地|草坪|草丛|草甸'),('金属','铁板|钢板|钢梯|铁梯|金属板'),('砖地','青砖|砖地|砖路|地砖'),('硬地','石阶|石板|石路|石面|硬地|水泥|大理石|石砖|柏油')]
KEYS={k for k,*_ in PAT[:-1]}|set('皮靴·木板 皮靴·硬地 皮靴·草地 皮鞋·木板 皮鞋·地毯 高跟鞋·硬地 高跟鞋·金属 布鞋·砖地'.split())
FEET=set('脚步 奔跑 草地脚步 石板脚步 木地板脚步'.split())|{k for k in KEYS if '·' in k}
class Track:
 def __init__(self,amount,available,space):
    self.level=amount;self.available=available;self.space=space
 def apply(self,q,p,st,pan,quiet,animals):
    if not self.level or quiet:return
    count=0
    def add(k,m,conf,db,**extra):
        nonlocal count
        a=m[0]
        if p.count(a)!=1 or not self.available(k):return
        prior=[e for e in q if e[0]=='SFX' and (e[1]==k or e[1] in conf)]
        if any(not generated(e[2]) or e[1]==k for e in prior):return
        if sum(e[2].get('连击',1) for e in q if e[0]=='SFX' and e not in prior)+extra.get('连击',1)>16:return
        for e in prior:q.remove(e)
        q.append(['SFX',k,dict(锚=a,偏移=.03,增益=db,声像=pan,切片='原样',_f6='现场拟音',_tier=1,**extra)])
        count+=1
    for c in re.findall(r'\w+',p.translate(str.maketrans('','','「」『』'))):
        if count>=1+(self.level>=50)+(self.level>=90):break
        if DENY.search(c) or re.search('如果|假如|差点|险些|正要|准备|仿佛|好似|别再|不要|欲要|不敢|不曾|没能|悄无声息|纹丝不动',c):continue
        fall=re.search(r'(?:砸进|坠入|栽进|跌进)\w{1,22}?(黑水里|湖水中|池水里|河水中|海水里)',c)
        if fall and fall[1] in p:
            add('重物入水',re.search(fall[1],p),{'落水','水花','水波轻漾'},-8)
        m=STEP.search(c);shoe=SHOE.search(c) or SHOE.search(st.get('shoes',''))
        if m and shoe and not re.search('赤足|光脚|赤脚|脱下|手里|提着|拎着',c) and not any(e[1].startswith('赤足·') for e in q):
            kind='皮靴' if '靴' in shoe[0] else shoe[0]
            ground=next((a for a,b in FLOOR if re.search(b,c)),'')
            if ground=='砖地' and kind!='布鞋':ground='硬地'
            k=kind+'·'+ground
            if k in KEYS:
                run=bool(re.search('跑|奔|冲|急促',c))
                n=1 if re.search('住|一步|一脚|一下',c) else 2 if '两步' in c else 4 if run else 3
                extra=dict(连击=n,间隔=.285 if run else .51)
                if self.space and n>1:
                    for motion,rx in [('走近','走近|走来|跑来|奔来|由远及近'),('远离','走远|跑远|远去|由近及远'),('经过','走过|跑过|奔过|冲过|经过')]:
                        if re.search(rx,c):extra['移动']=motion;break
                add(k,m,FEET,-5,**extra)
        for k,obj,action,conf in PAT:
            if count>=1+(self.level>=50)+(self.level>=90):break
            if k in ('马打响鼻','鸟翼扑棱') and not animals:continue
            if k in ('指尖搓动','丝绸轻擦','取放手机') and self.level<50:continue
            if obj.search(c) and (hit:=action.search(c)):
                if k=='绳索绷紧' and re.search('崩断|绷断|拉断|断开|断裂|扯断|割断|斩断',c):continue
                add(k,hit,conf,-8 if k in ('铁门合拢','车门闭合','重物入水','大旗猎猎') else -6)



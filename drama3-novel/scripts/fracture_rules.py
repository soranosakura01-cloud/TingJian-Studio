import re
PATTERNS={
 '结界破碎':'结界|屏障|护城大阵|护宗大阵|护山阵|防御大阵|护法大阵|剑阵屏障|阵壁|壁障|护壁|防护罩|能量罩|光盾|护体罡气|魔法盾|防护大阵|防御阵|阵法|光墙|护盾|护罩|护山大阵|法阵|光幕|天幕',
 '建筑坍塌':'城墙|城楼|木屋|木桥|木楼|木塔|石桥|石塔|堡垒|神殿|城堡|宫殿|大殿|钟楼|高塔|大桥|大厦|建筑|楼房|城门|房屋',
 '岩石崩裂':'山体|山峰|山岳|山壁|山崖|山石|巨石|岩壁|石壁|地面|大地|岩石',
 '冰裂':'冰川|冰山|冰墙|冰面|冰层|冰封湖面|冰盖',
 '玻璃破碎':'玻璃幕墙|落地窗|玻璃穹顶|玻璃',
 '金属断裂':'钢桥|铁塔|钢架|钢索桥|钢铁巨门|巨型锁链|钢梁|巨剑',
 '木头断裂':'巨木|巨树|古树|大梁|桅杆'}
VERB=r'(?:上|表面)?(?:被(?:一剑|一掌|一拳|一道剑气|一击|当场|生生|硬生生){0,2})?(?:只|只是|仅仅|轻微|仅|轰然|层层|相继|逐层|接二连三|应声|瞬间|彻底|猛然|突然|寸寸|陡然|接连|纷纷|轰隆一声|同时|骤然|竟然|开始|终于|整个|直接|轰地|被击|被震|被撞|被轰|被打){0,3}(?:(?:斩|击|打|震|撞|劈|砸|轰|撕)(?:碎|裂|破|塌|断|开)|(?:出现|浮现|绽开|生出|多出)了?(?:一条|一道|几道)?(?:细小的|细密的|蛛网般的|细微的)?(?:裂纹|裂痕|裂缝)|破碎|尽碎|碎裂|爆碎|崩毁|崩散|土崩瓦解|破开|炸碎|溃灭|溃散|崩溃|崩坏|碎成齑粉|裂出|出现一道裂纹|绽开一道裂纹|崩裂|崩碎|崩解|破裂|粉碎|轰塌|坍塌|倒塌|垮塌|崩塌|炸裂|爆裂|断裂|折断|裂开|开裂|碎成|碎了|裂了|塌了|炸开|一分为二|分崩离析|四分五裂|瓦解|破灭|化作碎片|碎|裂出一道缝)'
SMALL=r'裂痕|裂隙|裂缝|缺口|细微|细小|细细|轻微|小裂|细裂|细缝|小缝|发丝|裂纹|一角|一小|仅仅|只(?:是|有|裂|破|碎|开|出现)|(?:一|几)(?:道|条)[^，。；！？]{0,4}(?:裂|缝)|小块|杯子|酒杯|玻璃瓶'
BIG=r'轰然|大片|巨型|整个|整座|整面|整片|巨大|粉碎|崩塌|坍塌|倒塌|分崩离析|漫天|四分五裂|彻底|寸寸'
def scale(slot,body,opt):
    if slot not in PATTERNS:return ''
    if opt.get('规模'):return opt['规模']
    a=opt.get('锚','')
    clause=next((p for p in re.split('[，。！？；]',body) if a and a in p),body)
    if re.search('整(?:座|面|片|个)|彻底|完全|轰然|寸寸',clause) and re.search('尽碎|崩塌|粉碎|炸碎|瓦解|化作碎片|崩解|破碎|崩碎',clause):return '大'
    if re.search(SMALL,clause):return '小'
    if re.search('开裂|裂开',clause) and not re.search(BIG+'|两半|两截',clause):return '小'
    if slot in ('结界破碎','建筑坍塌') or re.search(BIG,clause) or re.search(PATTERNS[slot].removesuffix('|玻璃').removesuffix('|岩石'),clause):return '大'
    return ''

# Pre-rendered material-specific collapse tails. Keep manual takes and edits.
WIDE=set("结界溃灭 护阵连崩 虚空撕裂 城垣倾覆 山体垮塌 冰川断崩 钢架撕断 巨木倾折 穹顶碎雨 气浪冲荡 法盾升起 灵壁细裂".split())
MAP={'结界破碎':'结界溃灭','城墙崩塌':'城垣倾覆','建筑坍塌':'城垣倾覆','岩石崩裂':'山体垮塌','冰裂':'冰川断崩','金属断裂':'钢架撕断','木头断裂':'巨木倾折','玻璃破碎':'穹顶碎雨'}
VOID=r'(?:虚空|空间壁垒|空间壁障|空间裂隙|空间|苍穹)(?:被|让)?(?:一剑|生生|硬生生|彻底|轰然|骤然|从中|猛然|寸寸){0,3}(?:撕裂|撕开|崩塌|崩碎|破碎|坍缩|塌陷|裂开一道巨缝)'
def route(k,body,opt):
    if k in WIDE or any(x in opt for x in ('取样','_desk','交替','_manual_edit')) or opt.get('连击',1)>1:return k
    a=opt.get('锚','')
    line=next((p for p in re.split('[，。！？；]',body) if a and a in p),body or a)
    if k=='冲击波':return '气浪冲荡'
    if k=='结界展开':return '法盾升起'
    if k not in MAP:return k
    size=scale(k,line,opt)
    if k=='结界破碎' and size=='小':return '灵壁细裂'
    if size!='大' and not (k=='城墙崩塌' and not re.search(SMALL,line)):return k
    if k=='结界破碎' and re.search('一层层|一重重|层层|重重|接连|逐层|[二三四五六七八九十百千数多几两万0-9]+[层重道]',line):return '护阵连崩'
    if k=='建筑坍塌':
        if re.search('木屋|木楼|木桥|木塔|木门|木制|木质|木结构',line):return '巨木倾折'
        if '城门' in line:return '城门崩裂'
    if k=='岩石崩裂' and re.search('石子|小石|拳头大|脚下的石板',line):return k
    if k=='金属断裂' and re.search('巨剑|巨型锁链',line):return k
    return MAP[k]

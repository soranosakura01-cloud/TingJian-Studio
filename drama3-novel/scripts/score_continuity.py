"""Decide whether a proposed music stop is supported by the narrative."""
import re
_SOURCE=re.compile(r'(?:背景音乐|配乐|乐声|音乐|琴声|奏乐声|歌声|旋律)(?:也|就|却|突然|忽然|终于|随之|慢慢|渐渐|瞬间|彻底|在此刻|全部|同时|陡然|一下子|都|已|随即|猛地|便|骤然|悄然){0,4}(?:戛然而止|骤停|中断|停止|停了|停下|消失|消散|断了|断绝|止息|归于沉寂|被切断|渐止|落下最后一个音符)|(?:最后一个音符|最后一缕琴音)(?:落下|消散|消失)|(?:所有|一切|整个世界的|四周的所有)(?:的)?(?:声音|声响)(?:都|也|突然|瞬间|同时|彻底|一下子|骤然|全部){0,4}(?:消失|断绝|戛然而止|被吞没)|(?:什么|任何声音)(?:都|也)听不见了')
def justified(text):
    for clause in re.split(r'[，。！？；：\n]',re.sub('“[^”]*”','',text)):
        if re.search('仿佛|好像|似乎|宛如|假如|如果|倘若|似的|要是|并未|并没有|从未|不会|不曾|从来没|没有停止|没有消失|以为|想象|生怕|差点|险些|回想',clause):continue
        if _SOURCE.search(clause):return True
    return False

def protect(events,parts):
    # Preserve cue form: raw triples, or resolved quadruples for cached remixes.
    if not any(e[0]=='BGM' and e[1]=='停' for rows in events.values() for e in rows):return events
    out={k:list(seq) for k,seq in events.items()}
    active=None
    for i in range(len(parts)):
        key=str(i);rows=out.get(key,[])
        for e in list(rows):
            if e[0]!='BGM':continue
            if e[1]!='停':active=e;continue
            opt=e[-1] if isinstance(e[-1],dict) else {}
            if opt.get('强制')=='是':
                active=None;continue
            if not active or not justified(parts[i]) or any(x[0]=='BGM' and x[1]!='停' for x in rows):
                rows.remove(e);continue
            j=i+1
            while j<len(parts) and j<i+3 and justified(parts[j]) and not any(q[0]=='BGM' for q in out.get(str(j),[])):j+=1
            if j<len(parts) and not any(q[0]=='BGM' for q in out.get(str(j),[])):
                old=active[-1] if isinstance(active[-1],dict) else {}
                out.setdefault(str(j),[]).append([*active[:-1],dict(old,淡化=2.4)])
            active=None
    return dict(sorted(((k,rows) for k,rows in out.items() if rows),key=lambda z:int(z[0])))

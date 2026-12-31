"""Bind an SFX event to the final role map. No TTS or network on the playback path."""
import re
from pathlib import Path
import cast_audit as audit
import cue_sheet as cue

KINDS=('舒气','贴耳呼吸','轻喘','低吟','短促气声','急喘','极速短喘')
def kind(slot):
    if slot in ('NSFW/贴耳呼吸','NSFW/轻喘'):return slot[5:]
    m=re.fullmatch(r'NSFW/[男女]声·(.+)',slot)
    if m and m[1] in KINDS:return m[1]
def role(line):
    m=re.match(r'<\|speaker:(\d+)\|>',line)
    return int(m[1]) if m else 0
def named(names):
    ids={}
    for i,name in enumerate(names):
        if i:
            for a in audit.aliases(name):
                ids.setdefault(a,set()).add(i)
    return ids
def identify(i,slot,opt,lines,ids,ages):
    explicit=str(opt.get('角色',''))
    if explicit:
        if explicit.isdecimal():return int(explicit)
        hits=ids.get(explicit,set())
        return next(iter(hits)) if len(hits)==1 else 0
    if not 0<=i<len(lines):return 0
    body=lines[i].split('|>',1)[-1]
    anchor=opt.get('锚','')
    before=body.partition(anchor)[0] if anchor else body
    clause=re.split('[，。！？；：]',before)[-1]
    who=set()
    for name,roles in ids.items():
        if clause.startswith(name) and not re.search('听见|听到|听着|听出|察觉',clause):who.update(roles)
    if who:return next(iter(who)) if len(who)==1 else 0
    speaker=role(lines[i])
    if speaker:return speaker
    if re.search('听见|听到|听着|听出|察觉|他们|她们',clause):return 0
    g=2 if '女声·' in slot else 1 if '男声·' in slot else 0
    if not g:return 0
    nearby={role(t) for t in lines[max(i-4,0):i+5]}
    candidates=[j for j in nearby if j and j<len(ages) and audit.guard.sex(ages[j])==g]
    if len(candidates)==1 and not any(t for t in nearby if t and t<len(ages) and ages[t]=='未定') and re.match('她|妻子|女子|女人|女声' if g==2 else '他|丈夫|男子|男人|男声',clause):
        return candidates[0]
    return 0
def mark(events,lines,names,ages):
    ids=named(names)
    for key,seq in events.items():
        for b,k,o in seq:
            if b=='SFX' and not cue.muted_breath(k) and kind(k) and isinstance(o,dict) and '角色' not in o:
                r=identify(int(key),k,o,lines,ids,ages)
                if r:o['角色']=str(r)
def bind(plan,lines,names,voices,ages,root=cue.LIB,custom=False):
    if not plan:return []
    plan.pop('breath_hits',None);plan.pop('breath_missing',None)
    ids=named(names);pool={};missing=[];hits=0
    for key,seq in plan.get('events',{}).items():
        for e in seq:
            bus,k,old,opt=e
            sound=kind(k) if bus=='SFX' and not cue.muted_breath(k) else None
            if not sound:continue
            if not isinstance(opt,dict):opt=e[3]={'偏移':opt or 0}
            i=identify(int(key),k,opt,lines,ids,ages)
            e[2]=''
            if not i or not 0<i<min(len(voices),len(ages),16):
                missing.append(f'第{int(key)+1}段气声未确定发声人');continue
            opt['角色']=str(i)
            n=voices[i];age=ages[i];g=audit.guard.sex(age)
            if custom or age not in ('成年女','成年男','老年女','老年男') or n not in audit.POOLS[age] or ('男声·' in k and g!=1) or ('女声·' in k and g!=2):
                missing.append(f'{i}号气声待核对声龄或音色');continue
            slot='NSFW/'+('女' if g==2 else '男')+'声·'+sound
            e[1]=slot
            token=(slot,n)
            if token not in pool:
                pool[token]=cached(root,slot,n,sound)
            files=pool[token]
            if not files:
                missing.append(f'{i}号缺少音色{n}的{sound}');continue
            j=int(opt.get('取样',0) or 0)
            e[2]=files[(j-1)%len(files)] if j else files[int(key)%len(files)]
            opt['切片']='原样';hits+=1
    if hits or missing:plan['breath_hits']=hits;plan['breath_missing']=list(dict.fromkeys(missing))
    return list(dict.fromkeys(missing))
def refresh(d,voices=None):
    return bind(d.get('mix'),d.get('spoken',[]),d.get('names16') or ['']*16,voices if voices is not None else d.get('cast') or [],d.get('ages') or ['未定']*16)


def cached(root,slot,n,sound):
    try:
        folder=cue.folder('SFX',slot,Path(root))
        return [p.name for p in sorted(folder.glob(f'TJ-{n:02}-{sound}-*.wav')) if p.is_file() and not p.is_symlink() and p.stat().st_size>1000]
    except OSError:return []

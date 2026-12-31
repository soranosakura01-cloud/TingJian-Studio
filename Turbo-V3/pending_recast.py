"""Adopt a validated pending recast while holding the journal writer lock."""
def adopt(root,old):
    import os,re,json,bisect
    from role_patch import relocate
    f=root/(old['id']+'.recast.json')
    if not f.is_file():return old
    data=json.loads(f.read_text('utf8'))
    if data.get('source')!=old['id'] or not re.fullmatch('[0-9a-f]{32}',data.get('id','')):return old
    if any(data.get(k)!=old.get(k) for k in ('text','spoken','book','engine','parts','channels')):return old
    if data.pop('source_mix',None)!=old['mix']:return old
    if old.get('selection'):return old
    kind=data.pop('repair_type',None)
    if kind=='speech_loop':
        if data.pop('prior_bounds',None)!=old['bounds'] or data.pop('prior_dry_bounds',None)!=old['dry_bounds']:return old
        if any(data.get(k)!=old.get(k) for k in ('cast','ages','locks','names16','style','foley_state','decisions','spans','mode','mixstate_saved')):return old
        # Retain live metadata, only substitute the freshly mixed timeline and dry take.
        data={**old,**{k:data[k] for k in ('id','bounds','times','dry_bounds','mix','mixstate','material_notice')}}
    elif kind=='voice_gender':
        import voice_guard as guard,voice_bank as bank
        prior=data.pop('prior_cast',{})
        if any(old.get(k)!=prior.get(k) for k in ('cast','ages','names16','locks','bounds','dry_bounds')):return old
        changed=[i for i,(a,b) in enumerate(zip(old['cast'],data['cast'])) if a!=b]
        evidence=guard.from_text(old['text'])
        if not changed or len(data['cast'])!=16:return old
        for i in changed:
            if not i or i not in evidence or old['locks'][i]:return old
            label,g=evidence[i]
            if guard.matches(old['cast'][i],g) or not guard.matches(data['cast'][i],g):return old
            if label and data['names16'][i]!=label:return old
        data['voice_repaired']=True
    elif old.get('locks',[True]*16)[5] or old['cast'][5]!=18 or old['cast'][:5]+old['cast'][6:]!=data['cast'][:5]+data['cast'][6:]:return old
    for key,ext,mul in [('bounds','.pcm',4*old['channels']),('dry_bounds','.dry',4)]:
        path=root/(data['id']+ext)
        if not path.exists() or path.stat().st_size!=data[key][-1]*mul or len(data[key])!=len(old[key]):return old
    data['pos']=relocate(old['pos'],old['bounds'],data['bounds'])
    data['heard']=old['heard']
    tmp=root/(data['id']+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
    backup=root/(old['id']+'.before.json')
    if not backup.exists():backup.write_text(json.dumps(old,ensure_ascii=False),'utf8')
    os.replace(tmp,root/'last.json')
    return data

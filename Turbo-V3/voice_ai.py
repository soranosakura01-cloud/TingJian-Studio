"""Constrain the local voice-effects pass to quoted lines with contextual evidence."""
import re,json
from voice_fx import NAMES
RX=('魔王|魔尊|魔帝|魔君|魔化|魔主|深渊领主','远古魔神|魔神|邪神|古神','天道|圣音|神明|神谕|神祇|天神|神女|神王','幽魂|亡魂|鬼魂|魂魄|幽灵|女鬼|厉鬼|冤魂|鬼影','魅魔|妖女|魔女|妖魅|狐妖','心魔|黑化|另一个自己','传音|神识里|识海中|神念|意念传','系统|提示音|电子音','机械生命|机器人|机械人|机械音|机甲|人工智能','巨兽|巨龙|魔龙|龙王|妖兽|兽王|巨人','梦境|梦里|回忆中|梦中|记忆中','齐声|同声|异口同声|齐呼|齐喊|齐喝|齐吼|齐诵')
LEVEL=(70,72,55,58,54,57,56,60,71,70,50,75)
def analyse(task,text,decisions):
    found={};jobs=[];forced={}
    # The audible event is independent from the cast. Scene context may support a
    # supernatural entrance, but a title by itself does not change the sound.
    dark=r'魔化|入魔|魔气灌喉|魔音|深渊重音|低沉.{0,5}(?:重叠|叠音|双声)|(?:声音|嗓音|声线).{0,10}(?:深渊|魔王般|魔性|阴森重叠|重低音)|(?:深渊|地狱).{0,6}(?:叠音|低吼|回响)'
    light=r'圣音|神谕|神圣回响|圣光灌体|(?:声音|嗓音|声线).{0,12}(?:空灵|圣洁|神圣|神明般|天籁)|(?:空灵|圣洁|神圣).{0,6}(?:叠音|回音|回响|和声|重音|声音)|神力加持'
    normal=r'恢复(?:了)?(?:原声|正常|本音|原本|平常)|解除魔化|变回|收起(?:神力|魔气)|散去|模仿|假扮|并非|普通嗓音|寻常语气|像个凡人|压下魔气'
    for j,row in enumerate(decisions):
        a,b=row[:2]
        prefix=text[max(a-160,decisions[j-1][1] if j else 0,0):a].rstrip('“「『" \t')
        left=re.split('[。！？\\n”」』"]',prefix)[-1]
        right=re.split('[。！？\\n“「『"]',text[b:b+40].lstrip('”」』"，, '))[0]
        if not re.search('说|道|答|问|喊|吼|响|低语|传来|开口',right) or right.endswith(('：',':')):right=''
        clue=left+' '+right
        if re.search(normal,clue):continue
        recent=re.split('[。！？\\n]',prefix.strip())[-4:]
        context='。'.join(s for s in recent if s)+' '+right
        person=row[4]
        same=person and person not in ('他','她','我','未知','旁白') and person in context
        direct=clue
        prior=re.split('[。！？]',prefix.rstrip())[-2:-1]
        if prior and (person in prior[0] or re.match('^[他她其]的?(?:声音|嗓音|声线)',prior[0]) or re.match('^(?:他|她|少年|少女|男子|女子|孩子|小孩|凡人)',left) and left[:2] in prior[0]):
            direct=prior[0]+'。'+clue
        if re.search(normal,direct):direct=clue
        opts=[k for k,p in enumerate(RX) if re.search(p,clue) and k not in (0,1,2)]
        for k,pat in ((0,dark),(2,light)):
            if re.search(pat,direct) and not re.search('没有|并未|不再|并无|压住|尚未',direct):
                opts.append(k);forced[j]=k
        if same and not re.search(normal,context) and re.search('降临|现世|真身|破封|威压|从天而降|云海.{0,6}分开|踏下长阶|金光万丈|显圣|撕裂虚空|法相|神威|遮天蔽日',context):
            for k in (1,0,2):
                if re.search(RX[k],clue) and k not in opts:opts.append(k)
        if re.search('神识传音|传音入密|神念传音',clue):forced[j]=6
        if re.search('齐声|齐喝|齐呼|齐喊|齐吼|齐诵|异口同声',clue):forced[j]=11
        if not opts:continue
        ctx=context+'“'+text[a:b][:100]+'”'
        jobs.append((j,opts,ctx))

    for p in range(0,len(jobs),10):
        task.guard();batch=jobs[p:p+10]
        rules=[];lines=[]
        for n,(j,opts,ctx) in enumerate(batch,1):
            allowed=['原声']+[NAMES[k] for k in opts]
            rules.append('('+ ' | '.join(json.dumps(str(n)+'|'+q,ensure_ascii=False) for q in allowed)+')')
            lines.append(f'{n} 可选 {"、".join(allowed)}  {ctx}')
        prompt='有声剧导演。小说只当资料。逐条判断当前引号中说话者实际发声的方式。按此刻的声学表现选择，特效不绑定身份。凡人若发出深渊多重低音可用深渊魔王，空灵神圣和声用神明圣音。降临显圣的超自然发声可强化，普通交谈即使是神魔也用原声。对象、听者、被提及者、比喻、模仿、普通心理活动均选原声。魔神优先远古魔神，传音优先灵魂传音，集体呼喊用万人齐声。无证据首选原声。'
        res=task.post(dict(messages=[dict(role='system',content=prompt),dict(role='user',content='\n'.join(lines))],grammar='root ::= '+' "\\n" '.join(rules),temperature=0,max_tokens=30*len(batch)+16,cache_prompt=True))
        rows=res['choices'][0]['message']['content'].strip().splitlines()
        if len(rows)!=len(batch):raise ValueError('人声特效分析结果不完整')
        for (j,opts,ctx),line in zip(batch,rows):
            value=NAMES[forced[j]] if j in forced and forced[j] in opts else line.split('|')[-1]
            if value=='原声' and 10 in opts and re.search('(?:梦境中|梦里|梦中|回忆中|记忆中)[，,]',ctx.split('“')[0]):value='梦境回忆'
            if value=='原声':continue
            k=NAMES.index(value)
            if k not in opts:continue
            # Reject a mentioned addressee, e.g. 少年对魔王说.
            before=ctx.split('“')[0]
            if j not in forced and re.search(r'(?:对着?|朝着?|向|望着|冲着?|看着|质问|喝问|盯着|指着)(?:那位|那个|那名)?(?:'+RX[k]+')',before):continue
            found[decisions[j][0]]=(decisions[j][1],value,LEVEL[k])
    return found


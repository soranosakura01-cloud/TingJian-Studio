# Stable IDs. Reference transcripts must match the audio exactly.
import json
from pathlib import Path
TEXT={i:'晚风轻轻吹过窗边，街角的咖啡店亮起了灯。' for i in range(80,102)}
def reference_text(num, fallback):
    return _custom.get(str(num),TEXT.get(num,fallback))
_path=Path(__file__).resolve().parents[1 if Path(__file__).parent.name!='scripts' else 2]/'FishDrama3/CastV3/transcripts.json'
_custom=json.loads(_path.read_text('utf-8-sig')) if _path.is_file() else {}
for _n in TEXT:TEXT[_n]=_custom.get(str(_n),TEXT[_n])
LABELS={n:f'{n} 自备参考音 {n}' for n in TEXT}
POOLS={'成年女': [82, 83, 84, 85, 87, 95, 90, 92, 98, 96], '成年男': [89, 86], '少年女': [88, 80, 81, 93, 94, 97, 101, 91, 100], '女童': [99]}
import re
def preferred(kind,trait,label):
    opts=POOLS.get(kind,[])
    if re.search('系统|智能助理|人工智能|电子音',label) and kind=='成年女':return [96]
    if trait in ('粗犷','憨厚','沧桑','慈祥') or re.search('妈妈|阿姨|大娘|老兵|大叔|大婶|老匠|船夫|渔夫',label):return []
    top={'元气':[80,90,91,101],'文静':[88,84,93],'温和':[84,88,89],'清冷':[95,93,86],'神秘':[87,85],'飒爽':[85,86,81],'威严':[86,98,82],'直率':[90,80,86],'傲娇':[81,94],'软萌':[94,101,88],'沉稳':[89,83,82],'低哑':[98,86],'幽默':[80,90,89],'温吞':[88,84]}.get(trait,[])
    return [n for n in dict.fromkeys([*top,*opts]) if n in opts and n!=96]

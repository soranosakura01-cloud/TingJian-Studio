"""Validate a TingJian manuscript offline. Python 3.11, standard library only."""
import argparse
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Turbo-V3'))
import cue_sheet as cue
import sound_mode

def check(path):
    text, policy, density = sound_mode.unpack(path.read_text(encoding='utf-8-sig'))
    cues = cue.parse(text)
    roles = set()
    lines = 0
    for i, line in enumerate(cue.mask(text).splitlines(), 1):
        if not line.strip():
            continue
        match = re.fullmatch(r'<\|speaker:([0-9]|1[0-5])\|>\s*(?:\[(?:whisper|angry|laughing|sighs|laughs)\]\s*)*([^\[\]]+)', line.strip())
        if not match or '<|' in match[2] or not match[2].strip():
            raise ValueError(f'正文第 {i} 行：检查 speaker 编号、语气标签和正文')
        lines += 1
        roles.add(int(match[1]))
    if not lines:
        raise ValueError('没有可朗读的正文')
    table = path.with_suffix('.cast.json')
    if table.exists():
        cast = json.loads(table.read_text(encoding='utf-8-sig'))
        if not isinstance(cast, dict):
            raise ValueError('角色表应为 JSON 对象')
        for key in ('names', 'voices'):
            if not isinstance(cast.get(key), list) or len(cast[key]) != 16:
                raise ValueError(f'{key} 应为 16 项')
        if not all(isinstance(n,str) for n in cast['names']):
            raise ValueError('角色名必须是文本')
        if not all(type(n) is int and 0 <= n <= 101 and n != 79 for n in cast['voices']):
            raise ValueError('音色 ID 范围 0–101，79 已下架')
    return dict(mode=sound_mode.header(policy,density),lines=lines,speakers=sorted(roles),
                cues=len(cues),slots=len(cue.SLOTS),cast=table.is_file())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script',type=Path)
    try:
        print(json.dumps(check(parser.parse_args().script),ensure_ascii=False))
    except (ValueError,OSError) as error:
        parser.error(str(error))

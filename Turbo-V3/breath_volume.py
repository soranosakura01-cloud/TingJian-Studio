import os,uuid
from breath_cache import kind
from cue_sheet import muted_breath
def level(value):
    return max(0,min(400,round(float(value))))
def load(root):
    try:return level((root/'breath_volume.txt').read_text('ascii'))
    except (OSError,ValueError,OverflowError):return 100
def store(root,value):
    tmp=root/(uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(str(level(value)),'ascii')
        os.replace(tmp,root/'breath_volume.txt')
    finally:tmp.unlink(missing_ok=True)
def present(plan,count=None):
    if not plan or not plan.get('stereo') or plan.get('voice_only'):return False
    return any(b=='SFX' and f and not muted_breath(k) and kind(k) for j,q in plan.get('events',{}).items() if count is None or int(j)<count for b,k,f,o in q)

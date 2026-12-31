import sys,os,hashlib
from pathlib import Path
import soundfile as sf
import numpy as np
HOME=Path(__file__).resolve().parent
ROOT=(Path(__file__).resolve().parents[1]/'FishDrama3')
REF='晚风轻轻吹过窗边，街角的咖啡店亮起了灯。'
def path(voice,style):
    import saved_reader as r
    if voice=='Vivian' and style==r.STYLE:return ROOT/'Vivian.wav'
    ident=hashlib.sha256((voice+'\n'+style).encode()).hexdigest()
    return ROOT/'TingJianRoles'/(ident+'.wav')
def generate(model,voice,style):
    dst=path(voice,style)
    if dst.exists():return
    dst.parent.mkdir(exist_ok=True)
    x,sr=model.batch([REF],voice,style)[0]
    if not np.isfinite(x).all() or not 2<len(x)/sr<14 or abs(x).max()<.005:raise ValueError('参考音色生成失败')
    tmp=dst.with_suffix('.'+str(os.getpid())+'.wav')
    sf.write(tmp,x,sr);tmp.replace(dst)
if __name__=='__main__':
    import engines,saved_reader as r,json
    model=engines.Native()
    if len(sys.argv)>1:
        generate(model,*json.loads(sys.stdin.buffer.read()))
    else:
        for i,(_,voice,_) in enumerate(r.ROLES):
            style=r.role_style(i)
            generate(model,voice,style);print(i,path(voice,style),flush=True)

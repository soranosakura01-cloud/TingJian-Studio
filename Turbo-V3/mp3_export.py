"""Encode a fixed prefix of a TingJian Replay without moving its playhead."""
import os,tempfile
from pathlib import Path

def encode(tape,frames,rate,target,progress):
    import soundfile as sf
    import numpy as np
    target=Path(target)
    if target.suffix.lower()!='.mp3':raise ValueError('请选择 .mp3 文件名')
    if frames<=0:raise ValueError('暂无已合成音频')
    fd,tmp=tempfile.mkstemp(prefix='.tingjian-',suffix='.mp3',dir=target.parent)
    os.close(fd)
    try:
        with sf.SoundFile(tmp,'w',samplerate=rate,channels=getattr(tape,'channels',1),format='MP3',subtype='MPEG_LAYER_III',compression_level=0.22,bitrate_mode='CONSTANT') as dst:
            pos=0;last=-1
            while pos<frames:
                size=min(rate*10,frames-pos)
                x=tape.read(pos,size)
                if len(x)!=size or not np.isfinite(x).all():raise IOError('音频缓存读取不完整')
                dst.write(x)
                pos+=size
                pct=pos*99//frames
                if pct!=last:progress(pct);last=pct
        with sf.SoundFile(tmp) as check:
            if check.format!='MP3' or check.samplerate!=rate or abs(len(check)-frames)>rate//10 or not len(check.read(1024)):
                raise IOError('MP3 文件校验失败')
        os.replace(tmp,target)
    finally:
        Path(tmp).unlink(missing_ok=True)


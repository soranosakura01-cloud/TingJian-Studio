"""Bounded local float32 Drama takes. Never cache a manually regenerated take."""
import hashlib,json,os,time,uuid
from pathlib import Path
from functools import lru_cache
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE/'resume'/'TurboCache'
def stamp(p):
    a=p.stat()
    return (str(p),a.st_size,a.st_mtime_ns)
@lru_cache(maxsize=128)
def content(p,size,mtime):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
class Takes:
    def __init__(self,voice,style):
        from cast_bridge import ROOT as home,MODEL
        from cast_plan import ROOT as bank
        self.refs={}
        self.home=ROOT
        self.enabled=False
        if (self.home.parent/'cache.off').exists():return
        try:
            self.home.mkdir(parents=True,exist_ok=True)
            config=[stamp(MODEL),stamp(home/'settings.json'),stamp(home/'engine.py'),sorted(stamp(p) for p in (home/'bin').glob('*.dll'))]
            config.extend(stamp(HERE/(n+'.py')) for n in ('cast_bridge','speech_guard','new_voices','elder_voice'))
            if (bank/'transcripts.json').exists():config.append(stamp(bank/'transcripts.json'))
            self.signature=hashlib.sha256(json.dumps([config,style,123,'raw-v1']).encode()).digest()
            for num in set(voice):
                if (bank/f'{num}.wav').is_file():self.refs[num]=content(*stamp(bank/f'{num}.wav'))
            self.enabled=True
            self.prune()
        except (ValueError,TypeError,OSError):pass
    def key(self,voice,text):
        if not self.enabled:return None
        import voice_bank
        speaker=voice[voice_bank.who(text)]
        if speaker not in self.refs:return None
        return hashlib.blake2b(self.signature+json.dumps([speaker,self.refs[speaker],text.split('|>',1)[1]]).encode(),digest_size=24).hexdigest()
    def prune(self):
        files=[(p.stat().st_mtime,p.stat().st_size,p) for p in self.home.glob('*.take')]
        size=sum(x[1] for x in files)
        if size>8*1024**3:
            for _,n,p in sorted(files):
                p.unlink(missing_ok=True);size-=n
                if size<7*1024**3:break
    def read(self,key):
        if not key:return
        try:
            file=self.home/(key+'.take')
            if not 44<=file.stat().st_size<=32000000:return
            b=file.read_bytes()
            if b[:24]!=bytes.fromhex(key) or hashlib.blake2b(b[40:],digest_size=16).digest()!=b[24:40]:return
            sr=int.from_bytes(b[40:44],'little')
            x=np.frombuffer(b,dtype='<f4',offset=44).copy()
            if 8000<=sr<=192000 and x.size>sr*.04 and np.isfinite(x).all() and abs(x).max()>.0001:return x,sr
        except (ValueError,OSError):pass
    def write(self,key,pair):
        if not key:return
        file=self.home/(key+'.take')
        tmp=file.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        try:
            x,sr=pair
            payload=int(sr).to_bytes(4,'little')+np.asarray(x,dtype='<f4').tobytes()
            with tmp.open('xb') as f:
                f.write(bytes.fromhex(key)+hashlib.blake2b(payload,digest_size=16).digest()+payload)
            os.replace(tmp,file)
        except OSError:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass

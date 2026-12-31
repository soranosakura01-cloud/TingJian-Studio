import sys
from pathlib import Path
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'FishDrama3'))
from engine import *
import fish_roles,elder_voice,new_voices

import soundfile as sf,numpy as np
P,S,I=c.c_void_p,c.c_char_p,c.c_int
class Backend(c.Structure):
    _fields_=[('backend',S),('device',I),('threads',I)]
class Drama:
 def __init__(self,profile,layers,threads,reference):
    args=build(profile,layers,threads,reference=reference)
    self.directory=os.add_dll_directory(str(ROOT/'bin'))
    if layers>=0:self.gpu=c.CDLL(str(ROOT/'bin/ggml-cuda.dll'))
    self.gg=c.CDLL(str(ROOT/'bin/ggml.dll'))
    self.gg.ggml_backend_load_all_from_path(str(ROOT/'bin').encode())
    self.lib=c.CDLL(str(ROOT/'bin/audiocpp.dll'))
    def fn(n,ret,*a):
        f=getattr(self.lib,'audiocpp_'+n);f.restype=ret;f.argtypes=a;return f
    error=fn('last_error',S)
    def check(code):
        if code:raise RuntimeError((error() or b'audio.cpp error').decode('utf8','replace'))
    self.check=check
    self.reg=P();self.model=P();self.session=P()
    check(fn('registry_create',I,S,P)(None,c.byref(self.reg)))
    cfg=(S*4)(b'fish_drama3',None,None,None)
    check(fn('model_load',I,P,S,P,P,P)(self.reg,str(MODEL).encode(),cfg,None,c.byref(self.model)))
    op=fn('options_create',P)()
    for j,key in enumerate(args):
        if key=='--session-option':
            k,v=args[j+1].split('=',1)
            check(fn('options_set',I,P,S,S)(op,k.encode(),v.encode()))
    check(fn('session_create',I,P,S,S,P,P,P)(self.model,b'tts',b'offline',c.byref(Backend(b'cpu' if layers<0 else b'cuda',0,threads)),op,c.byref(self.session)))
    fn('options_free',None,P)(op)
    self.make=fn('request_create',P)
    self.text=fn('request_set_text',I,P,S,S)
    self.voice=fn('request_set_voice_audio',I,P,P,c.c_size_t,I,I)
    self.opt=fn('request_set_option',I,P,S,S)
    self.run=fn('session_run',I,P,P,P)
    self.samples=fn('result_audio',I,P,P,P,P,P)
    self.free=fn('result_free',None,P)
    self.drop=fn('request_free',None,P)
    self.ref=reference
 def say(self,txt,seed):
    from speech_guard import guarded
    return guarded(self._infer,txt,seed)
 def _infer(self,txt,seed,budget):
    q=self.make();out=P()
    try:
        self.check(self.text(q,txt.encode(),None))
        if isinstance(self.ref,bytes):
            self.check(self.opt(q,b'multi_reference_cond',self.ref))
        elif self.ref:
            x,sr=sf.read(self.ref,dtype='float32')
            self.check(self.voice(q,x.ctypes.data,len(x),sr,1))
            transcript=elder_voice.TEXT if self.ref.name in ('36.wav','37.wav') else elder_voice.GRANDMA if self.ref.name in ('38.wav','39.wav') else REF
            if self.ref.stem.isdigit():transcript=new_voices.reference_text(int(self.ref.stem),transcript)
            self.check(self.opt(q,b'reference_text',transcript.encode()))
        for k,v in [('seed',seed),('max_tokens',budget),('text_chunk_size',108)]:
            self.check(self.opt(q,k.encode(),str(v).encode()))
        self.check(self.run(self.session,q,c.byref(out)))
        buf=c.POINTER(c.c_float)();n=c.c_size_t();sr=I();ch=I()
        self.check(self.samples(out,c.byref(buf),c.byref(n),c.byref(sr),c.byref(ch)))
        if ch.value!=1 or n.value<100:raise ValueError('没有生成有效音频')
        a=np.ctypeslib.as_array(buf,shape=(n.value,)).copy()
        if not np.isfinite(a).all() or abs(a).max()<.001:raise ValueError('音频静音，请换种子再试')
        return a,sr.value
    finally:
        if out:self.free(out)
        self.drop(q)

class Fish:
    width=1
    model=None
    def prepare(self,voice,style):
        multi=isinstance(voice,tuple)
        if multi:
            from cast_plan import ROOT as folder
            refs=[]
            # Per-line inference only needs the actual speaker's reference.
            for i,num in enumerate(voice if len(voice)<=3 else ()):
                p=folder/f'{num}.wav'
                if not p.exists():raise ValueError(f'找不到样音 {p}')
                refs.append(dict(text=f'<|speaker:{i}|> '+new_voices.reference_text(num,REF),audio_path=p.as_posix()))
            ref=json.dumps(refs,ensure_ascii=False).encode()
        else:ref=fish_roles.path(voice,style)
        if not multi and not ref.exists():
            sp.run([sys.executable,'-E','-X','utf8',str(HOME/'fish_roles.py'),'single'],input=json.dumps([voice,style]).encode(),stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=FLAGS,timeout=120,check=True)
        if not self.model:
            layers=placement(free())
            key='gpu' if layers==0 else 'cpu' if layers<0 else 'mixed'
            profile,threads=json.loads((ROOT/'settings.json').read_text('utf-8-sig'))[key]
            self.label='Drama 3 · '+({'gpu':'全显卡','cpu':'纯 CPU','mixed':f'混合推理，CPU 分担 {layers} 层'}[key])+(' · 多角色' if multi else ' · 参考音色 '+voice)
            self.model=Drama(profile,layers,threads,not multi)
        self.model.ref=ref
        return self.label
    def batch(self,lines,voice,style,seed=123):
        if isinstance(voice,tuple) and (len(voice)>3 or any(n in new_voices.TEXT or n in elder_voice.STRENGTH for n in voice)):
            import voice_bank as bank
            result=[]
            for line in lines:
                num=voice[bank.who(line)]
                self.model.ref=bank.cp.ROOT/f'{num}.wav'
                if not self.model.ref.is_file():raise ValueError(f'请配置自己的授权样音 {self.model.ref}，参阅 docs/models.md')
                result.append(elder_voice.finish(num,*self.model.say(line.split('|>',1)[1],seed)))
            return result
        return [self.model.say(line,seed) for line in lines]

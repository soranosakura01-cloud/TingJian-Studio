import os,sys,ctypes as c
from pathlib import Path
import numpy as np
HOME=Path(__file__).resolve().parent
def select(parts,mode=0):
    if mode:return mode
    if not parts:return 2
    return 2 if len(parts)>=12 and sum(map(len,parts))>=480 else 1

class Native:
    width=1
    def __init__(self):
        self.directory=os.add_dll_directory(str(HOME/'native'))
        self.gpu=c.CDLL(str(HOME/'native/ggml-cuda.dll'))
        self.ggml=c.CDLL(str(HOME/'native/ggml.dll'))
        self.ggml.ggml_backend_load_all_from_path(str(HOME/'native').encode())
        lib=c.CDLL(str(HOME/'native/audiocpp.dll'))
        P,S,I=c.c_void_p,c.c_char_p,c.c_int
        class Backend(c.Structure):
            _fields_=[('backend',S),('device',I),('threads',I)]
        def fn(name,ret,*args):
            f=getattr(lib,'audiocpp_'+name);f.restype=ret;f.argtypes=args
            return f
        err=fn('last_error',S)
        def check(code):
            if code:raise RuntimeError((err() or b'audio.cpp error').decode('utf8','replace'))
        self.check=check
        self.registry=P();self.model=P();self.session=P()
        check(fn('registry_create',I,S,P)(None,c.byref(self.registry)))
        config=(S*4)(b'qwen3_tts',None,None,None)
        check(fn('model_load',I,P,S,P,P,P)(self.registry,str(HOME/'full.gguf').encode(),config,None,c.byref(self.model)))
        opts=fn('options_create',P)()
        check(fn('options_set',I,P,S,S)(opts,b'qwen3_tts.perf_mode',b'cuda_perf'))
        check(fn('session_create',I,P,S,S,P,P,P)(self.model,b'tts',b'offline',c.byref(Backend(b'cuda',0,4)),opts,c.byref(self.session)))
        fn('options_free',None,P)(opts)
        self.request=fn('request_create',P)
        self.text=fn('request_set_text',I,P,S,S)
        self.voice=fn('request_set_voice_id',I,P,S)
        self.option=fn('request_set_option',I,P,S,S)
        self.run=fn('session_run',I,P,P,P)
        self.get=fn('result_audio',I,P,P,P,P,P)
        self.free=fn('result_free',None,P)
        self.drop=fn('request_free',None,P)
    def batch(self,lines,voice,style):
        req=self.request();out=c.c_void_p()
        try:
            self.check(self.text(req,lines[0].encode(),b'zh'))
            self.check(self.voice(req,voice.encode()))
            self.check(self.option(req,b'instruct',style.encode()))
            self.check(self.option(req,b'max_tokens',b'1400'))
            self.check(self.run(self.session,req,c.byref(out)))
            buf=c.POINTER(c.c_float)();n=c.c_size_t();sr=c.c_int();ch=c.c_int()
            self.check(self.get(out,c.byref(buf),c.byref(n),c.byref(sr),c.byref(ch)))
            if ch.value!=1 or n.value<100:raise ValueError('无效音频')
            return [(np.ctypeslib.as_array(buf,shape=(n.value,)).copy(),sr.value)]
        finally:
            if out:self.free(out)
            self.drop(req)

class Parallel:
    width=8
    def __init__(self):
        pkg=HOME/'pkgs'
        sys.path.insert(0,str(pkg))
        os.environ.update(TRITON_HOME=str(HOME/'tc'),TRITON_CACHE_DIR=str(HOME/'tc/cache'),CC=str(pkg/'triton/runtime/tcc/tcc.exe'),CUDA_PATH=str(pkg/'triton/backends/nvidia'))
        from qwen3_tts_triton.models import TritonFasterRunner
        from qwen3_tts_triton.models.batched import BatchedEngine
        r=TritonFasterRunner(device='cuda:0',model_id=str(HOME.parent/'model'),enable_turboquant=False)
        r.load_model()
        self.engine=BatchedEngine(r,batch_size=8,temperature=.9,top_k=50,top_p=1.,max_seq_len=1536)
    def batch(self,lines,voice,style):
        self.engine.style=style
        padded=lines+['你好。']*(8-len(lines))
        res=self.engine.generate_batch(padded,language='zh',speaker=voice.lower(),max_new_tokens=1200,min_new_tokens=2,repetition_penalty=1.05,bucket=False)
        if any(x['codec_steps']>=1200 for x in res['results'][:len(lines)]):raise ValueError('段落过长，请缩短段落重试。')
        return [(x['audio'],x['sample_rate']) for x in res['results'][:len(lines)]]
class Original:
    width=1
    def __init__(self):
        import reader
        self.model=reader.load(False)
    def batch(self,lines,voice,style):
        import reader
        return [reader.synth(self.model,lines[0],voice,style)]
def create(kind):
    return {1:Native,2:Parallel,3:Original}[kind]()


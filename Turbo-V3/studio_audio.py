import os,sys,queue,threading,tempfile,bisect,difflib,time
from pathlib import Path
import numpy as np
HOME=Path(__file__).resolve().parent
RATE=24000
def marks(rec,text,x):
    total=len(x)
    anchors={0:0,len(text):total}
    if rec:
        stream=rec.create_stream()
        stream.accept_waveform(RATE,np.pad(x,(0,RATE)))
        stream.input_finished()
        while rec.is_ready(stream):rec.decode_stream(stream)
        heard=rec.get_result(stream).replace(' ','')
        times=[round(t*RATE) for token,t in zip(rec.tokens(stream),rec.timestamps(stream)) if token.startswith('▁')]
        if len(heard)==len(times):
            for i,j,k in difflib.SequenceMatcher(None,text,heard,autojunk=False).get_matching_blocks():
                for a in range(k):
                    if i+a and times[j+a]<total:anchors[i+a]=times[j+a]
    at=sorted(anchors)
    return np.interp(range(len(text)+1),at,[anchors[i] for i in at]).astype(int).tolist()

class Replay:
    def __init__(self,path=None,snapshot=None,parts=None,channels=1):
        self.channels=2 if (snapshot or {}).get("channels",channels)==2 else 1
        self.width=4*self.channels
        self.file=open(path,'r+b' if snapshot else 'x+b') if path else tempfile.TemporaryFile()
        self.lock=threading.Lock()
        self.events=queue.Queue()
        self.inputs=queue.Queue()
        self.commands=queue.Queue()
        self.bounds=[0];self.times=[];self.closed=False;self.complete=False
        if snapshot:
            size=self.file.seek(0,2)//self.width
            for i,(end,ts) in enumerate(zip(snapshot['bounds'][1:],snapshot['times'])):
                start=self.bounds[-1]
                if end<=start or end>size or i>=len(parts):break
                self.bounds.append(end);self.times.append(ts)
                if ts==marks(None,parts[i],range(end-start)):self.inputs.put((i,parts[i]))
            self.file.truncate(self.bounds[-1]*self.width)
        self.stems=None
        self.speakers=();self.baked=self.rates=(1.,)*17;self.factors=(1.,)*16
        self.thread=threading.Thread(target=self.play,daemon=True)
        self.thread.start()
        threading.Thread(target=self.align,daemon=True).start()
    def close(self):
        self.closed=True;self.inputs.put(None);self.commands.put(('stop',0))
        self.thread.join(.4)
        with self.lock:self.file.close()
    def add(self,text,x,clean=None):
        if x.ndim!=self.channels or x.ndim==2 and x.shape[1]!=2:raise IOError("音频通道数不匹配")
        i=len(self.times)
        with self.lock:
            self.file.seek(0,2);self.file.write(x.tobytes())
            self.times.append(marks(None,text,x))
            self.bounds.append(self.bounds[-1]+len(x))
        self.inputs.put((i,text,clean))
    def read(self,pos,n):
        with self.lock:
            if self.closed:return np.empty(0,'float32')
            self.file.seek(pos*self.width)
            data=np.frombuffer(self.file.read(n*self.width),dtype='float32')
            return data if self.channels==1 else data.reshape(-1,2)
    def align(self):
        try:
            sys.path.insert(0,str(HOME/'asr'))
            import sherpa_onnx
            rec=sherpa_onnx.OnlineRecognizer.from_zipformer2_ctc(tokens=str(HOME/'align/tokens.txt'),model=str(HOME/'align/model.int8.onnx'),num_threads=2)
        except Exception:
            self.events.put(('fallback',0));return
        while not self.closed:
            job=self.inputs.get()
            if job is None:return
            i,text=job[:2]
            try:
                x=job[2] if len(job)>2 and job[2] is not None else self.read(self.bounds[i],self.bounds[i+1]-self.bounds[i])
                if x.ndim>1:x=x.mean(1)
                if not self.closed:self.times[i]=marks(rec,text,x)
            except Exception:self.events.put(('fallback',0))
    def command(self,k,x=0):self.commands.put((k,x))
    def set_rates(self,rates):
        self.rates=tuple(rates)
        self.factors=tuple(round(rates[0]*r/(self.baked[0]*b),7) for r,b in zip(rates[1:],self.baked[1:]))
    def play(self):
        from live_tempo import Stretch
        dsp=Stretch()
        import sounddevice as sd
        pos=0;stream=None;running=False;waiting=False;rate=RATE
        def shut(abort=False):
            nonlocal stream
            if stream is not None:
                if abort:stream.abort()
                else:stream.stop()
                stream.close();stream=None
        while not self.closed:
            try:
                try:
                    cmd,value=self.commands.get(timeout=.035 if waiting or not running else 0)
                    if cmd=='stop':break
                    if cmd=='seek':
                        shut(True);dsp=Stretch();pos=value;running=True
                        if self.stems:self.stems.reset()
                        self.events.put(('located',pos))
                    elif cmd=='pause':shut();running=False
                    elif cmd=='resume':running=True
                    waiting=False
                    continue
                except queue.Empty:pass
                if not running:continue
                if pos>=self.bounds[-1]:
                    if self.complete:
                        shut();running=False;self.events.put(('end',pos))
                    elif not waiting:
                        waiting=True;self.events.put(('wait',pos))
                    continue
                waiting=False
                if stream is None:
                    channels=self.channels;rate=RATE
                    try:sd.check_output_settings(channels=channels,samplerate=RATE,dtype='float32')
                    except sd.PortAudioError:
                        device=sd.query_devices(kind='output');rate=int(device['default_samplerate'])
                        channels=min(channels,int(device['max_output_channels']))
                    stream=sd.OutputStream(samplerate=rate,channels=channels,dtype='float32',latency='low')
                    stream.start()
                i=bisect.bisect_right(self.bounds,pos)-1
                factor=self.factors[self.speakers[i]] if i<len(self.speakers) else 1.
                if self.stems:
                    x,consumed=self.stems.pull(i,pos,factor)
                else:x,consumed=dsp.pull(self,pos,self.bounds[i+1],factor)
                if not len(x):continue
                if rate!=RATE:
                    from scipy.signal import resample_poly
                    from math import gcd
                    g=gcd(rate,RATE)
                    y=resample_poly(x,rate//g,RATE//g).astype('float32')
                else:y=x
                if channels==1 and y.ndim>1:y=y.mean(1)
                stream.write(np.ascontiguousarray(y))
                self.events.put(('heard',(i,pos,pos+consumed)))
                pos+=consumed
            except Exception as exc:
                running=False
                self.events.put(('sound_error',str(exc)))
                try:shut(True)
                except Exception:stream=None
        shut(True)
        if self.stems:self.stems.close()

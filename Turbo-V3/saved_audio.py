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
    def __init__(self,path=None,snapshot=None,parts=None):
        self.file=open(path,'r+b' if snapshot else 'x+b') if path else tempfile.TemporaryFile()
        self.lock=threading.Lock()
        self.events=queue.Queue()
        self.inputs=queue.Queue()
        self.commands=queue.Queue()
        self.bounds=[0];self.times=[];self.closed=False;self.complete=False
        if snapshot:
            size=self.file.seek(0,2)//4
            for i,(end,ts) in enumerate(zip(snapshot['bounds'][1:],snapshot['times'])):
                start=self.bounds[-1]
                if end<=start or end>size or i>=len(parts):break
                self.bounds.append(end);self.times.append(ts)
                if ts==marks(None,parts[i],range(end-start)):self.inputs.put((i,parts[i]))
            self.file.truncate(self.bounds[-1]*4)
        self.thread=threading.Thread(target=self.play,daemon=True)
        self.thread.start()
        threading.Thread(target=self.align,daemon=True).start()
    def close(self):
        self.closed=True;self.inputs.put(None);self.commands.put(('stop',0))
        self.thread.join(.4)
        with self.lock:self.file.close()
    def add(self,text,x):
        i=len(self.times)
        with self.lock:
            self.file.seek(0,2);self.file.write(x.tobytes())
            self.times.append(marks(None,text,x))
            self.bounds.append(self.bounds[-1]+len(x))
        self.inputs.put((i,text))
    def read(self,pos,n):
        with self.lock:
            if self.closed:return np.empty(0,'float32')
            self.file.seek(pos*4)
            return np.frombuffer(self.file.read(n*4),dtype='float32')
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
            i,text=job
            try:
                x=self.read(self.bounds[i],self.bounds[i+1]-self.bounds[i])
                if not self.closed:self.times[i]=marks(rec,text,x)
            except Exception:self.events.put(('fallback',0))
    def command(self,k,x=0):self.commands.put((k,x))
    def play(self):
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
                        shut(True);pos=value;running=True;self.events.put(('located',pos))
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
                    try:sd.check_output_settings(channels=1,samplerate=RATE,dtype='float32')
                    except sd.PortAudioError:rate=int(sd.query_devices(kind='output')['default_samplerate'])
                    stream=sd.OutputStream(samplerate=rate,channels=1,dtype='float32',latency='low')
                    stream.start()
                i=bisect.bisect_right(self.bounds,pos)-1
                x=self.read(pos,min(960,self.bounds[i+1]-pos))
                if not len(x):continue
                if rate!=RATE:
                    from scipy.signal import resample_poly
                    from math import gcd
                    g=gcd(rate,RATE)
                    y=resample_poly(x,rate//g,RATE//g).astype('float32')
                else:y=x
                stream.write(y)
                self.events.put(('heard',(i,pos,pos+len(x))))
                pos+=len(x)
            except Exception as exc:
                running=False
                self.events.put(('sound_error',str(exc)))
                try:shut(True)
                except Exception:stream=None
        shut(True)


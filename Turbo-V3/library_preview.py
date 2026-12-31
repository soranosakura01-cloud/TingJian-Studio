"""Interruptible, single-owner sound-library preview, independent of the reader."""
import queue,threading,tkinter as tk
import numpy as np

class Preview:
    def __init__(self,parent,status):
        self.status=status
        self.canvas=c=tk.Canvas(parent,height=80,bg='#f1effb',highlightthickness=0,cursor='hand2')
        c.pack(fill='x',padx=8,pady=(2,0))
        self.generation=0;self.closed=False;self.active=False
        self.path=None;self.peaks=None;self.at=self.duration=self.total=0
        self.requests=queue.Queue();self.output=queue.Queue()
        c.bind('<Configure>',lambda e:self.draw())
        c.bind('<Button-1>',self.seek)
        c.bind('<Destroy>',self.close)
        threading.Thread(target=self.worker,daemon=True,name='library-preview').start()
        c.after(32,self.tick)
    def close(self,event):
        self.closed=True;self.generation+=1;self.requests.put(None)
    def clear(self):
        self.generation+=1;self.active=False;self.path=None;self.peaks=None;self.at=0;self.draw()
    def play(self,path,audible=True,pos=0.):
        self.generation+=1
        if self.path!=path:self.peaks=None
        self.path=path;self.active=audible;self.at=pos
        self.draw()
        self.requests.put((self.generation,path,audible,pos))
    def toggle(self,p):
        if not p:return
        if p==self.path and self.active:
            self.generation+=1;self.active=False;self.progress()
        else:self.play(p)
    def seek(self,e):
        if self.path and self.peaks is not None:
            self.play(self.path,True,self.duration*min(.999,max(0,e.x/max(1,self.canvas.winfo_width()))))
    def worker(self):
        import soundfile as sf
        cached=None
        while True:
            task=self.requests.get()
            if task is None:return
            n,path,audible,pos=task
            if n!=self.generation:continue
            try:
                key=(path,path.stat().st_mtime_ns,path.stat().st_size)
                if key!=cached:
                    with sf.SoundFile(path) as f:
                        rate=f.samplerate;total=len(f)/rate
                        x=f.read(rate*30,dtype='float32',always_2d=True)[:,:2].copy()
                    if not len(x):raise ValueError('素材为空')
                    np.nan_to_num(x,copy=False)
                    amp=np.max(np.abs(x),axis=1)
                    peaks=np.maximum.reduceat(amp,np.arange(0,len(amp),max(1,(len(x)+899)//900)))
                    peaks/=max(.001,float(peaks.max()))
                    x*=min(.56,.85/max(.001,float(amp.max())))
                    fade=min(len(x)//2,int(.06*rate))
                    if fade:x[-fade:]*=np.linspace(1,0,fade)[:,None]
                    cached=key
                self.output.put((n,'wave',(peaks,len(x)/rate,total)))
                if not audible or n!=self.generation:continue
                import sounddevice as sd
                out_rate=int(sd.query_devices(kind='output')['default_samplerate'])
                y=x[int(rate*pos):]
                if rate!=out_rate:
                    from scipy.signal import resample_poly
                    import math
                    g=math.gcd(rate,out_rate)
                    y=resample_poly(y,out_rate//g,rate//g,axis=0)
                if len(y)==0 or n!=self.generation:continue
                chunk=out_rate//40
                stream=sd.OutputStream(samplerate=out_rate,channels=y.shape[1],dtype='float32',latency='low')
                try:
                    stream.start()
                    for i in range(0,len(y),chunk):
                        if n!=self.generation:break
                        stream.write(y[i:i+chunk])
                        self.output.put((n,'time',pos+min(i+chunk,len(y))/out_rate))
                    if n==self.generation:stream.stop()
                    else:stream.abort()
                finally:stream.close()
                self.output.put((n,'done',None))
            except Exception as exc:self.output.put((n,'error',str(exc)))
    def tick(self):
        if self.closed:return
        while not self.output.empty():
            n,kind,value=self.output.get()
            if n!=self.generation:continue
            if kind=='wave':
                self.peaks,self.duration,self.total=value;self.draw()
            elif kind=='time':self.at=value
            else:
                self.active=False
                if kind=='error':self.status.set('试听失败 · '+value[:110])
            self.progress()
        self.canvas.after(32,self.tick)
    def draw(self):
        c=self.canvas;c.delete('all');w=max(1,c.winfo_width())
        if self.peaks is None:
            c.create_text(w/2,40,text='读取波形…' if self.path else '↑ ↓ 切换试听　·　空格播放或停止　·　Delete 移入回收站',fill='#574889')
            return
        step=max(1,int(np.ceil(len(self.peaks)/(max(1,w//2)))))
        peaks=np.maximum.reduceat(self.peaks,np.arange(0,len(self.peaks),step))
        for j,p in enumerate(peaks):
            x=(j+.5)*w/len(peaks);a=max(1,float(p)*25)
            c.create_line(x,28-a,x,28+a,fill='#6953bb',width=2)
        self.progress()
    def progress(self):
        if self.peaks is None:return
        c=self.canvas;c.delete('pos');x=c.winfo_width()*min(1,self.at/self.duration)
        c.create_line(x,0,x,56,fill='#db6532',width=2,tags='pos')
        suffix=' · 试听前 30 秒' if self.total>30 else ''
        c.create_text(7,68,anchor='w',fill='#483488',tags='pos',text=('播放中' if self.active else '试听')+f'   {self.at:.2f} / {self.total:.2f} 秒{suffix}    ·    点击波形跳转')


from pathlib import Path
import os,sys,json,subprocess as sp,time,math,re,ctypes as c,threading
ROOT=Path(__file__).resolve().parent
EXE=ROOT/'bin/audiocpp_cli.exe'
MODEL=ROOT/'models/drama-3-backbone-8bit-F32-routers-experts-Q4_K_S.gguf'
REF='晚风轻轻吹过窗边，街角的咖啡店亮起了灯。'
FLAGS=sp.CREATE_NO_WINDOW
def free():
 try:return int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],creationflags=FLAGS).splitlines()[0])
 except (OSError,sp.SubprocessError,ValueError,IndexError):return 0
def placement(mem):
 # Keep separate room for the runtime, codec and display
 if mem<9200:return -1
 if mem>=27700:return 0
 return min(40,math.ceil((27700-mem)/465))
def build(profile,layers,threads,seed=123,reference=True,stream=False,limit=650):
 if not MODEL.exists():raise RuntimeError('模型尚未下载或未校验。')
 cmd=[str(EXE),'--task','tts','--family','fish_drama3','--model',str(MODEL),'--backend','cpu' if layers<0 else 'cuda','--threads',str(threads),'--max-tokens',str(limit),'--seed',str(seed),'--mode','streaming' if stream else 'offline']
 if reference:cmd+=['--voice-ref',str(ROOT/'Vivian.wav'),'--request-option','reference_text='+REF]
 opts=dict(cpu_expert_layers=max(0,layers),context_length=2048)
 if profile!='base':
    if layers>=0:opts['perf_mode']='cuda_perf'
    else:opts.update(fused_moe='true',kv_cache_alignment=256)
 if profile in ('cache','overlap','fast','long'):
    opts.update(codec_encoder_chunk_samples=65536,reference_cache_dir=str(ROOT/'refcache'))
    if reference and not stream:opts.update(reuse_reference_prefill='true',prefill_cache_dir=str(ROOT/'prefix'))
 if profile in ('overlap','long','window'):
    opts.update(codec_window_frames=32,codec_overlap='true')
 if profile=='long':opts.update(kv_cache_alignment=128)
 if profile=='fast':opts.update(kv_cache_alignment=128)
 if profile=='compact':opts.update(codec_encoder_chunk_samples=65536,codec_window_frames=32,backbone_prefill_cache_mb=32,tower_prefill_cache_mb=32)
 if profile=='nofuse':opts['fused_moe']='false'
 if profile=='host':opts['device_sampling']='false'
 if profile=='128':opts['kv_cache_alignment']=128
 if stream:opts['codec_batch_frames']=8
 for k,v in opts.items():cmd+=['--session-option',f'fish_drama3.{k}={v}']
 return cmd



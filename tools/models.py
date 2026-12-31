"""Opt-in model downloads. List by default. No remote model code is executed."""
import argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    'director': ('Qwen/Qwen3-4B-GGUF','Qwen3-4B-Q4_K_M.gguf','FishDrama3/NovelLLM/qwen3-4b.gguf'),
    'qwen': ('Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice',None,'model'),
    'drama': ('Jmica/Drama-3-GGUF','drama-3-backbone-8bit-F32-routers-experts-Q4_K_S.gguf','FishDrama3/models/drama-3-backbone-8bit-F32-routers-experts-Q4_K_S.gguf'),
}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--download',choices=MODELS)
    p.add_argument('--revision',default='main',help='Use a reviewed Hugging Face commit to pin a revision')
    args=p.parse_args()
    if not args.download:
        for name,(repo,file,dest) in MODELS.items():
            print(name,'https://huggingface.co/'+repo,'->',dest)
        return
    from huggingface_hub import hf_hub_download,snapshot_download
    repo,filename,rel=MODELS[args.download]
    dest=ROOT/rel
    if filename:
        if dest.exists():
            p.error(f'{dest} already exists. Move it before replacing a model.')
        dest.parent.mkdir(parents=True,exist_ok=True)
        path=Path(hf_hub_download(repo,filename,revision=args.revision,local_dir=dest.parent))
        if path!=dest:
            path.rename(dest)
    else:
        if dest.exists() and any(dest.iterdir()):
            p.error('model/ is not empty. Move it before replacing a model.')
        snapshot_download(repo,revision=args.revision,local_dir=dest,ignore_patterns=['*.py','*.pkl','*.pt','*.bin'])
    print(dest)

if __name__=='__main__':
    main()

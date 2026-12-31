"""Create empty cue folders or print an inventory. No media is downloaded."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Turbo-V3'))
import cue_sheet as c
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--init',action='store_true')
p.add_argument('--find',default='')
args=p.parse_args()
if args.init:c.init()
for bus in ('BGM','AMB','SFX'):
    keys=[k for b,k in c.SLOTS if b==bus and args.find in k]
    if args.find:
        for k in keys:print(f'[{bus}:{k}]',c.folder(bus,k),len(c.files(bus,k)))
    print(bus,len(keys),'slots',sum(len(c.files(bus,k)) for k in keys),'files')

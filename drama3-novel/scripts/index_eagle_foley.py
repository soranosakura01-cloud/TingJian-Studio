from pathlib import Path
import sys,json,os
import borrow_foley
if len(sys.argv)!=3:raise SystemExit('index_eagle_foley.py <Eagle images> <听笺声音素材库>')
images,root=[Path(x).resolve() for x in sys.argv[1:]]
if images.name!='images' or not images.is_dir() or not (root/'SFX').is_dir():raise SystemExit('请核对两个目录')
def rows():
 for folder in images.glob('*.info'):
  try:
   obj=json.loads((folder/'metadata.json').read_text('utf-8-sig'))
   if not obj.get('isDeleted') and obj.get('name') and obj.get('ext'):yield (folder.stem,obj['name'],obj['ext'])
  except (OSError,ValueError):continue
data=list(rows());db=borrow_foley.index(data)
if not any(db.values()):raise SystemExit('未找到适用素材，沿用原索引。')
dst=borrow_foley.config(root);dst.mkdir(exist_ok=True)
for name,payload in [('pool.json',json.dumps(db,ensure_ascii=False)),('images.txt',str(images))]:
 p=dst/name;tmp=p.with_suffix('.tmp');tmp.write_text(payload,'utf8');tmp.replace(p)
import open_foley
print('开放拟音候选',open_foley.build_index(data,root))
print({k:len(v) for k,v in db.items()})

import sys,os
from pathlib import Path
if sys.stdout is None or sys.stderr is None:
    sys.stdout=sys.stderr=open(os.devnull,'w',encoding='utf8')
import studio_reader as reader
if __name__=='__main__':
    reader.mp.freeze_support()
    reader.main()





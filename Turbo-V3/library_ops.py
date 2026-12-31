"""Windows shell recycling and library change notifications. No direct deletion."""
import ctypes as c
from ctypes import wintypes as wt
import uuid,os,threading
from pathlib import Path
import cue_sheet as cue

def checked(root,pair,paths):
    root=Path(root).resolve(strict=True)
    folder=cue.folder(*pair,root)
    if folder.resolve(strict=True)!=folder:raise ValueError('不允许操作链接目录')
    files=[]
    for item in dict.fromkeys(paths):
        p=Path(item)
        if (p.parent!=folder or p.suffix.lower() not in cue.EXT or p.is_symlink()
            or p.resolve(strict=True)!=p or not p.is_file() or ':' in p.name):
            raise ValueError('仅允许选择当前槽内的普通音频文件')
        files.append(p)
    return files

def recycle(root,pair,paths):
    files=checked(root,pair,paths)
    if not files:return 0
    # IFileOperation in a dedicated STA. Require the recycle operation even on
    # systems where the default Explorer delete preference is permanent.
    ole=c.OleDLL('ole32');shell=c.OleDLL('shell32')
    ptr=c.c_void_p
    def guid(s):return c.create_string_buffer(uuid.UUID(s).bytes_le)
    def invoke(obj,n,*args):
        addr=c.cast(obj,c.POINTER(c.POINTER(ptr))).contents[n]
        method=c.WINFUNCTYPE(c.c_long,ptr,*[type(x) for x in args])(addr)
        hr=method(obj,*args)
        if hr<0:raise OSError('Windows 回收站操作失败 0x%08X'%(hr&0xffffffff))
    ole.CoInitializeEx(None,2)
    op=ptr()
    try:
        ole.CoCreateInstance(guid('3ad05575-8857-4850-9277-11b85bdb8e09'),None,1,
                             guid('947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8'),c.byref(op))
        # FOFX_RECYCLEONDELETE | EARLYFAILURE | FOF_ALLOWUNDO | SILENT | NOCONFIRMATION | NOERRORUI
        invoke(op,5,c.c_uint(0x180000|0x40|4|16|1024))
        for p in files:
            item=ptr()
            shell.SHCreateItemFromParsingName(c.c_wchar_p(str(p)),None,
                guid('43826d1e-e718-42ee-bc55-a1e261c37bfe'),c.byref(item))
            try:invoke(op,18,item,ptr())
            finally:invoke(item,2)
        invoke(op,21)
        aborted=wt.BOOL()
        invoke(op,22,c.pointer(aborted))
        if aborted.value or any(p.exists() for p in files):raise OSError('未全部移入回收站，请检查文件占用和回收站设置。')
        return len(files)
    finally:
        if op.value:invoke(op,2)
        c.windll.ole32.CoUninitialize()

def monitor(root,items,queue,stop):
    k=c.WinDLL('kernel32',use_last_error=True)
    first=k.FindFirstChangeNotificationW
    first.argtypes=[wt.LPCWSTR,wt.BOOL,wt.DWORD];first.restype=wt.HANDLE
    handle=first(str(root),True,3) # names and directories, not decoder reads
    if handle==c.c_void_p(-1).value:handle=None
    h=wt.HANDLE(handle)
    try:
        while not stop.is_set():
            if handle:
                result=k.WaitForSingleObject(h,400)
                if result==258:continue
                if result!=0 or not k.FindNextChangeNotification(h):
                    k.FindCloseChangeNotification(h);handle=None;continue
                if stop.wait(.35):return
            elif stop.wait(4):return
            queue.put({pair:cue.files(*pair,root) for pair in items})
    finally:
        if handle:k.FindCloseChangeNotification(h)


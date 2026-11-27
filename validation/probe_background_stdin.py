"""Reproduce the console -> CREATE_NO_WINDOW -> Bash -> PMTiles launch chain."""
from pathlib import Path
import ctypes,json,os,subprocess,sys
from ctypes import wintypes
from portable_env import ROOT
if sys.argv[1]=='run' and len(sys.argv)>2:os.environ['SEASCAPE_STDIN_PROBE_PHASE']=sys.argv[2]
out=ROOT/'validation/background-stdin'/os.environ.get('SEASCAPE_STDIN_PROBE_PHASE','baseline');out.mkdir(parents=True,exist_ok=True)
mode=sys.argv[1]
if mode=='child':
    import utils
    try:
        label=sys.argv[2]
        if label=='invalid-parent':
            kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.SetStdHandle.argtypes=[wintypes.DWORD,wintypes.HANDLE]
            assert kernel.SetStdHandle(wintypes.DWORD(-10),ctypes.c_void_p(-1))
        if label=='explicit-pipe':
            p=subprocess.run([sys.executable,'-c','import sys;print(sys.stdin.read())'],input='explicit stdin survives',text=True,capture_output=True,check=True)
            assert p.stdout.strip()=='explicit stdin survives';result=(p.stdout,p.stderr)
        else:result=utils.run_command('exec 0<&-; pmtiles --help' if label=='closed-bash' else 'pmtiles --help')
        report=dict(status='passed',stdout=result[0][:100])
    except Exception as e:report=dict(status='failed',error=str(e))
    (out/(sys.argv[2]+'.json')).write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
elif mode=='console':
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    kernel.CreateFileW.restype=wintypes.HANDLE
    kernel.SetStdHandle.argtypes=[wintypes.DWORD,wintypes.HANDLE]
    handle=kernel.CreateFileW('CONIN$',0x80000000|0x40000000,3,None,3,0,None)
    assert handle not in (None,ctypes.c_void_p(-1).value),ctypes.get_last_error()
    assert kernel.SetStdHandle(wintypes.DWORD(-10),handle)
    for label in ['inherited','null','closed-bash','invalid-parent','explicit-pipe']:
        with (out/(label+'.log')).open('w') as log:
            kw=dict(stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            if label=='null':kw['stdin']=subprocess.DEVNULL
            subprocess.run([sys.executable,str(Path(__file__)), 'child',label],check=True,**kw)
elif mode=='run':
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
    with (out/'console.log').open('w') as log:
        subprocess.run([sys.executable,str(Path(__file__)),'console'],stdout=log,stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NEW_CONSOLE,startupinfo=startup,check=True)
    for label in ['inherited','null','closed-bash','invalid-parent','explicit-pipe']:print(label,(out/(label+'.json')).read_text(),flush=True)
else:raise SystemExit('run, console or child')

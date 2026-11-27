"""Atomic JSON publication with unique writers and bounded Windows lock retries."""
from pathlib import Path
import json,logging,os,tempfile,time
_last_warning={}

def atomic_json(path,value,*,best_effort=False,timeout=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    timeout=(2. if best_effort else 30.) if timeout is None else timeout
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'.',suffix='.part',dir=path.parent)
    temporary=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(value,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        deadline=time.monotonic()+timeout;delay=.02
        while True:
            try:os.replace(temporary,path);return True
            except OSError as error:
                if getattr(error,'winerror',None) not in (5,32,33):raise
                if time.monotonic()>=deadline:
                    if not best_effort:raise
                    now=time.monotonic()
                    if now-_last_warning.get(str(path),-float('inf'))>60:
                        logging.warning('Progress file is temporarily locked; continuing build and retaining prior status: %s (%s)',path,error)
                        _last_warning[str(path)]=now
                    return False
                time.sleep(min(delay,max(0,deadline-time.monotonic())));delay=min(.25,delay*1.5)
    finally:
        try:temporary.unlink(missing_ok=True)
        except OSError:pass

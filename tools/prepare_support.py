"""Online preparation only: resumable downloads, never called by Start-World."""
from pathlib import Path
import urllib.request,time,json,os,concurrent.futures
ROOT=Path(__file__).resolve().parent.parent
DEST=ROOT/'support/masks';DEST.mkdir(parents=True,exist_ok=True)
BASE='https://data.openwaters.io/bathymetry/landmask/'
def fetch(name):
    dest=DEST/name;partial=dest.with_suffix(dest.suffix+'.part')
    if dest.is_file():return
    offset=partial.stat().st_size if partial.exists() else 0
    total=None;chunk=32*1024**2
    while total is None or offset<total:
        for attempt in range(8):
            try:
                req=urllib.request.Request(BASE+name,headers={'Range':f'bytes={offset}-{offset+chunk-1}','User-Agent':'seascape-offline-preparation/1'})
                with urllib.request.urlopen(req,timeout=120) as response:
                    cr=response.headers.get('Content-Range','')
                    if not cr.startswith(f'bytes {offset}-'):raise ValueError('Unexpected content range: '+cr)
                    total=int(cr.split('/')[-1]);data=response.read()
                break
            except Exception:
                if attempt==7:raise
                time.sleep(min(30,2**attempt))
        if not data:raise IOError('Empty data chunk')
        with partial.open('ab') as f:f.write(data)
        offset+=len(data)
        (DEST/(name+'.progress.json')).write_text(json.dumps(dict(file=name,bytes=offset,total=total)))
        print(name,offset,'/',total,flush=True)
    if offset!=total:raise IOError('Wrong final byte count')
    os.replace(partial,dest)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(fetch,['land.fgb','water.fgb','land-z8.tif']))
print('GLOBAL_MASK_DOWNLOADS_COMPLETE',flush=True)

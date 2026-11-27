"""Cache a regional subset of the published spatially indexed water masks."""
from pathlib import Path
import os
import subprocess
from pyproj import Transformer
ROOT = Path('E:/seascape-build/baltic/masks')
ROOT.mkdir(exist_ok=True)
xy = Transformer.from_crs(4326, 3857, always_xy=True)
left, bottom = xy.transform(7, 51)
right, top = xy.transform(33, 68)
IMAGE = 'ghcr.io/openwatersio/seascape@sha256:5d773453e3218a0fcb10f9f7c6cf981a215f8341294f63b91c5ca18c86f9d078'
base = ['wsl','-d','Ubuntu','-u','root','--exec','docker','run','--rm','--init','--cpus','2','--memory','6g',
        '--env','CPL_VSIL_CURL_USE_HEAD=NO','--env','GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR',
        '--env','GDAL_HTTP_TIMEOUT=90','--env','GDAL_HTTP_MAX_RETRY=5',
        '--mount','type=bind,source=/mnt/e/seascape-build/baltic/masks,target=/masks',IMAGE]
bounds = list(map(str,[left,bottom,right,top]))
for filename in ['land.fgb','water.fgb']:
    dest = ROOT / filename
    if dest.exists():continue
    partial = ROOT / (filename + '.part.fgb')
    if partial.exists():
        partial.unlink()  # only this script's incomplete regional output
    subprocess.run(base + ['ogr2ogr','-overwrite','-f','FlatGeobuf','/masks/'+filename+'.part.fgb',
                    '/vsicurl/https://data.openwaters.io/bathymetry/landmask/'+filename,
                    '-spat',*bounds,'-clipsrc',*bounds,'-makevalid','-nlt','GEOMETRY'], check=True)
    os.replace(ROOT/(filename+'.part.fgb'),dest)
    print('Cached',filename,dest.stat().st_size,flush=True)
dest=ROOT/'land-z8.tif'
if not dest.exists():
    subprocess.run(base+['gdal_translate','-projwin',str(left),str(top),str(right),str(bottom),
                    '-co','TILED=YES','-co','COMPRESS=ZSTD',
                    '/vsicurl/https://data.openwaters.io/bathymetry/landmask/land-z8.tif',
                    '/masks/land-z8.part.tif'],check=True)
    os.replace(ROOT/'land-z8.part.tif',dest)
print('Baltic masks ready',flush=True)

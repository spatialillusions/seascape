"""Run bounded chart development commands in the pinned Linux toolchain."""
import os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
image='ghcr.io/openwatersio/seascape@sha256:5d773453e3218a0fcb10f9f7c6cf981a215f8341294f63b91c5ca18c86f9d078'
cmd=['wsl','-d','Ubuntu','-u','root','--exec','docker','run','--rm','--init','--cpus','4','--memory','24g']
for source,dest in [('E:/seascape','/app'),('E:/seascape-build/baltic/state','/state'),(str(ROOT/'work'),'/work'),('E:/seascape-build/baltic','/result'),('/var/cache/seascape/baltic/masks','/masks')]:
    if ':' in source: source='/mnt/'+source[0].lower()+'/'+source[3:].replace('\\','/')
    cmd+=['--mount',f'type=bind,source={source},target={dest}']
for k,v in dict(CHART_OVERLAY='1',MAX_CHILD_Z='13',BBOX='9,53,31,66',PYTHONPATH='/app/pipelines',LANDMASK='/masks/land.fgb',WATERMASK='/masks/water.fgb',LANDRASTER='/masks/land-z8.tif',OPENBLAS_NUM_THREADS='1',GDAL_CACHEMAX='256',SMOOTH_DEM_SIGMA='1.5',SMOOTH_DEM_SIGMA_DEEP='4',SMOOTH_MASK_SIGMA='1',SMOOTH_POND_FILL_MM2='0').items():cmd+=['-e',k+'='+v]
cmd+=['-w','/state',image]+sys.argv[1:]
raise SystemExit(subprocess.run(cmd).returncode)

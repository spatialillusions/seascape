"""Prepare the three declared datum surfaces online, using the Windows runtime."""
from pathlib import Path
import subprocess,sys,json
from portable_env import ROOT,environment
work=ROOT/'support/datum-build'
env=environment(work,online=True)
env['LANDMASK']=(ROOT/'support/coastline/land.fgb').as_posix()
dest=ROOT/'support/datum';dest.mkdir(parents=True,exist_ok=True)
jobs=[('gebco_caspian',ROOT/'repo/pipelines/datum_caspian.py'),
      ('navd88_chart',ROOT/'repo/pipelines/datum_grid.py'),
      ('ign69_zh',ROOT/'repo/pipelines/datum_grid_fr.py'),
      ('dgm_w_lowwater',ROOT/'repo/sources/dgm_w/build_reference.py')]
failures=[]
for name,script in jobs:
    if (dest/(name+'.tif')).exists():continue
    print('Preparing',name,flush=True)
    result=subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',str(script),'--out',str(dest/(name+'.tif'))],
                   cwd=work/'state',env=env)
    if result.returncode:failures.append(name)
(ROOT/'reports/datum-preparation.json').write_text(json.dumps(dict(status='needs_attention' if failures else 'passed',missing=failures),indent=2))
if failures:raise SystemExit('Missing datum surfaces: '+', '.join(failures))
print('DATUM_SURFACES_READY',flush=True)

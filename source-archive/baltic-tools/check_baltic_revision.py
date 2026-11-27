"""Post-build seam checks and exact source-valued sounding audit."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,'/app/pipelines')
os.chdir('/state')
import seam_check
passed=True
checks=[]
for a,b in [('6-33-19-10','6-34-19-10'),('6-35-18-10','6-35-19-10')]:
 for t in ['t9','t11','t13']:
  for mode in ['contours','depare']:
   ok=seam_check._run_pair(mode,a,b,tiers=(t,t))
   checks.append(dict(mode=mode,a=a,b=b,tier=t,passed=bool(ok)))
   passed=passed and ok
Path('/result/revisions/v2/seam-validation.json').write_text(json.dumps(dict(status='passed' if passed else 'failed',checks=checks),indent=2))
assert passed,'Revised Baltic build failed shared-boundary checks'
exec(compile(Path('/tools/check-source-soundings.py').read_text(),'/tools/check-source-soundings.py','exec'))
assert result['status']=='passed','Source-valued sounding audit failed'
import chart_coverage_check
coverage=[]
for tier in [9,11,13]:
    item=chart_coverage_check.check_region([Path('store/depare')/(s+f'-t{tier}.fgb') for s in ['6-33-19-10','6-34-19-10']],
                                         [11.205,58.575,11.265,58.615])
    item['tier']=tier;coverage.append(item);print(json.dumps(item),flush=True)
Path('/result/revisions/v2/coastal-coverage-validation.json').write_text(json.dumps(coverage,indent=2))
assert all(item['status']=='passed' for item in coverage),'Shallow/unclassified sea is showing white'

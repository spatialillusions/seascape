import os,sys,json,random
from pathlib import Path
import rasterio
from pyproj import Transformer
os.chdir('/state'); to_xy=Transformer.from_crs(4326,3857,always_xy=True).transform
checks=[]; failures=[]
for path in sorted(Path('store/soundings').glob('*.geojsons')):
 chosen=[];rng=random.Random(42)
 for i,line in enumerate(path.open()):
  ft=json.loads(line)
  if i<25:chosen.append(ft)
  else:
   k=rng.randrange(i+1)
   if k<25:chosen[k]=ft
 if not chosen:continue
 coords=[to_xy(*f['geometry']['coordinates']) for f in chosen]
 with rasterio.open('store/mosaic/tiles/'+path.stem+'.tif') as src:
  values=list(src.sample(coords))
 diffs=[abs(float(f['properties']['depth_m'])+float(v[0])) for f,v in zip(chosen,values)]
 check=dict(stem=path.stem,samples=len(chosen),max_abs_difference_m=max(diffs))
 checks.append(check)
 if max(diffs)>1e-4:failures.append(check)
result=dict(status='passed' if not failures else 'needs_attention',reference='unblurred normalized native mosaic',sampled_points=sum(c['samples'] for c in checks),tiles=checks,failures=failures)
Path('source-sounding-validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

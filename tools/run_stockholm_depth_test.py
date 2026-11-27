"""Isolated native depth pilot; never resumes the stopped Baltic/world jobs."""
from pathlib import Path
import os,sys,json,hashlib,shutil,subprocess
from portable_env import ROOT,environment

WORK=ROOT/'stockholm-depth-test'
if '--worker' not in sys.argv:
    env=environment(WORK)
    env.update(BBOX='18.82,59.18,19.12,59.40',LANDMASK=(WORK/'land.fgb').as_posix(),
               WATERMASK=(WORK/'absent-water.fgb').as_posix(),LANDRASTER=(WORK/'absent-raster.tif').as_posix(),
               VECTOR_SIMPLIFICATION='0',VECTOR_SIMPLIFICATION_MAXZOOM='0',TIPPECANOE_MAX_THREADS='4')
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',str(Path(__file__).resolve()),'--worker'],env=env,cwd=WORK/'state').returncode)

import geopandas as gpd
import mercantile
import rasterio
reference=Path('D:/nautical-charts/research/stockholm-reference')
provenance=json.loads((reference/'mask-provenance.json').read_text())
mask=reference/'landmask-3857.geojson'
assert hashlib.sha256(mask.read_bytes()).hexdigest()==provenance['files'][mask.name]
land=gpd.read_file(mask);assert land.crs.to_epsg()==3857 and land.geometry.is_valid.all()
land.to_file(WORK/'land.fgb',driver='FlatGeobuf')
gpd.GeoDataFrame(geometry=[],crs=3857).to_file(WORK/'empty-water.fgb',driver='FlatGeobuf')
source=Path('E:/seascape-build/baltic/state/store/mosaic/tiles/6-35-18-10.tif')
target=Path('store/mosaic/tiles')/source.name;target.parent.mkdir(parents=True,exist_ok=True)
if not target.exists():shutil.copy2(source,target)
Path('store/aggregation').mkdir(parents=True,exist_ok=True)
Path('store/aggregation/covering.txt').write_text('6-35-18-10\n')
bounds=provenance['bounds_lonlat']
stems=[f'{t.z}-{t.x}-{t.y}-10' for t in mercantile.tiles(*bounds,zooms=10)]
(WORK/'test-inputs.json').write_text(json.dumps(dict(status='running',bbox=bounds,master_sha256=provenance['master_sha256'],mask_sha256=provenance['files'][mask.name],source_mosaic=str(source),test_stems=stems,max_stored_zoom=13,native_depth_zoom=10,encoder_simplification=0),indent=2))
print('STOCKHOLM_DEPTH_TEST',json.dumps(stems),flush=True)
import smooth,depare_run,contour_run,soundings_run
for stem in stems:
    for folder in ['window','source-window','soundings']:Path('store',folder).mkdir(parents=True,exist_ok=True)
    if not all(Path(f'store/depare/{stem}-t{tier}.fgb').exists() for tier in [4,6,7,9,11,13]):
        smooth.prepare_window(stem,f'store/window/{stem}.tif')
        depare_run.tile(stem)
    contour_run.tile(stem)
    smooth.prepare_window(stem,f'store/source-window/{stem}.tif',source_only=True)
    soundings_run.tile(stem)
    print('STEM_COMPLETE',stem,flush=True)
Path('store/bundle').mkdir(parents=True,exist_ok=True)
archive='store/bundle/stockholm-depth-test.pmtiles'
ids=contour_run._build_seqs_and_run(stems,0,13,0,True,archive,run_maxz=13)
(WORK/'depth-feature-census.json').write_text(json.dumps({k:len(v) for k,v in ids.items()},indent=2))
print('STOCKHOLM_DEPTH_TEST_BUILT',archive,flush=True)

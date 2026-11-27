from pathlib import Path
import json,os,shutil,sys,subprocess
from portable_env import ROOT,environment
test=ROOT/'validation/encoder-replay'
if '--worker' not in sys.argv:
    env=environment(test)
    env.update(LANDMASK=(ROOT/'support/coastline/land.fgb').as_posix(),CHART_LAKEMASK=(ROOT/'work/state/store/selected-lakes.fgb').as_posix(),VECTOR_SIMPLIFICATION='0',VECTOR_SIMPLIFICATION_MAXZOOM='0',VECTOR_PRESERVE_TINY_POLYGONS='1',TIPPECANOE_MAX_THREADS='4')
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',__file__,'--worker'],env=env).returncode)
import contour_run,mosaic
os.chdir(ROOT/'work/shards/4-15-3/state')
test.mkdir(exist_ok=True)
def capture(layers,minz,maxz,out,variable_depth):
    saved=[]
    for layer,path in layers:
        target=test/(layer+'.geojsons');shutil.copy2(path,target);saved.append([layer,str(target)])
    (test/'invocation.json').write_text(json.dumps(dict(layers=saved,minz=minz,maxz=maxz,variable_depth=variable_depth),indent=2))
    print('ENCODER_INPUTS_CAPTURED',[(name,Path(path).stat().st_size) for name,path in saved],flush=True)
contour_run._tippecanoe_run=capture
cells=contour_run.vector_covering_cells(mosaic.covering_stems());cell='4-15-3'
base=(sorted(cells).index(cell)+1)*contour_run.ID_STRIDE
expected=contour_run._build_seqs_and_run(cells[cell],8,8,base,True,str(test/'not-written.pmtiles'),min_minzoom=8,run_maxz=13)
(test/'expected-ids.json').write_text(json.dumps(expected));print('EXPECTED_FEATURES', {k:len(v) for k,v in expected.items()},flush=True)

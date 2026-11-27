"""Save/test the actual preserved polygon independently of the large source job."""
from pathlib import Path
import json
from portable_env import ROOT
import geopandas as gpd,numpy as np,shapely
import world_assembly as a

base=ROOT/'validation/precision-failure';base.mkdir(exist_ok=True)
grid=2*a.WORLD/2**6/4096;x,y=-12435234.383602183,11880148.684195234
fixture=base/'arctic-precision-regression.wkb'
candidate=shapely.from_wkb(fixture.read_bytes()) if fixture.exists() else None;layer='saved regression fixture'
for name in ([] if candidate is not None else ['ocean','depare']):
    path=ROOT/'work/assembly/prepared/4-3-3'/(name+'.fgb')
    if not path.exists():continue
    frame=gpd.read_file(path,bbox=(x-2*grid,y-2*grid,x+2*grid,y+2*grid),where='minz = 6 AND maxz = 6')
    for row in frame.itertuples():
        coords=shapely.get_coordinates(row.geometry)
        if len(coords) and np.any(np.abs(coords/grid-np.rint(coords/grid))>1e-7):
            candidate=row.geometry;layer=name;break
    if candidate is not None:break
assert candidate is not None,'No preserved full-precision feature found at the failure point'
assert shapely.is_valid(candidate)
fixture.write_bytes(shapely.to_wkb(candidate))
try:shapely.set_precision(candidate,grid,mode='valid_output')
except shapely.errors.GEOSException as error:
    message=str(error);print('ORIGINAL_PRECISION_FAILURE_REPRODUCED',message,flush=True)
else:raise AssertionError('Selected geometry did not reproduce the original failure')
repaired=a.quantize(candidate,grid,'depare')
assert shapely.to_wkb(repaired)==shapely.to_wkb(candidate),'Fallback changed the actual valid polygon'
report=dict(status='passed',fixture=fixture.relative_to(ROOT).as_posix(),bytes=fixture.stat().st_size,
    sha256=a.digest(fixture),grid_m=grid,source_layer=layer,input_valid=True,original_exception_reproduced=message,
    repaired_output_byte_identical_to_valid_input=True)
a.atomic_json(ROOT/'reports/precision-fixture-test.json',report);print(json.dumps(report,indent=2),flush=True)

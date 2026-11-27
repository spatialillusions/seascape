"""Capture the actual failing overview geometry without modifying inputs."""
from pathlib import Path
import ast,json,os
from portable_env import ROOT
import world_build as w
work=ROOT/'work';os.environ.update(w.build_environment(work))
import geopandas as gpd,shapely,chart_ocean,world_assembly as a
probe=a.quantize
old_source=ROOT/'validation/precision-recovery-before/tools/world_assembly.py'
if old_source.exists():
    node=next(n for n in ast.parse(old_source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='quantize')
    namespace=dict(a.__dict__);exec(compile(ast.Module(body=[node],type_ignores=[]),'<original precision probe>','exec'),namespace);probe=namespace['quantize']
from shapely.ops import transform
from pyproj import Transformer
out=ROOT/'validation/precision-failure';out.mkdir(exist_ok=True)
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
ll=Transformer.from_crs(3857,4326,always_xy=True).transform
x,y=-12435234.383602183,11880148.684195234
west,south=ll(x-2000,y-2000);east,north=ll(x+2000,y+2000)
source=work/'state/store/depare/4-3-3-8-t6.fgb'
frame=gpd.read_file(source,bbox=(west,south,east,north),where="sys = 'm' AND drval1 >= 0")
print('CANDIDATE_ROWS',len(frame),flush=True)
grid=2*a.WORLD/2**6/4096
def check(geometry,row,stage):
    projected=transform(xy,geometry)
    try:probe(projected,grid,'depare')
    except shapely.errors.GEOSException as error:
        (out/'failing.wkb').write_bytes(shapely.to_wkb(projected))
        record=dict(stage=stage,grid_m=grid,type=projected.geom_type,valid=bool(shapely.is_valid(projected)),
                    validity=shapely.is_valid_reason(projected),area=projected.area,bounds=list(projected.bounds),
                    properties={k:getattr(row,k,None) for k in ['drval1','drval2','sys']},error=str(error))
        (out/'failure.json').write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2),flush=True);return True
    return False
for row in frame.itertuples():
    if check(row.geometry,row,'projected source before marine clip'):raise SystemExit(0)
print('Source geometry alone passed; applying the actual marine clip',flush=True)
def bounded_mask(path,bbox):
    mask=chart_ocean.read_fgb(path,bbox=tuple(bbox),columns=[]);parts=[]
    for g in mask.geometry:
        p=shapely.clip_by_rect(g,*bbox)
        if not shapely.is_valid(p):p=shapely.make_valid(p)
        parts.extend(chart_ocean.polygon_parts(p))
    return shapely.union_all(parts)
chart_ocean.mask_geometry=bounded_mask
water=chart_ocean.ocean_clip_for_file(str(source),frame)
for row in frame.itertuples():
    if check(chart_ocean.clip_geometry(row.geometry,water),row,'after exact marine clip'):raise SystemExit(0)
raise SystemExit('The spatial subset did not reproduce the failure')

"""Regression for the actual coarse Arctic cell, plus exact fallback semantics."""
from pathlib import Path
import ast,json,shutil,logging
from unittest.mock import patch
from portable_env import ROOT
import shapely,geopandas as gpd
from shapely.geometry import Polygon,Point,LineString,box
import world_assembly as a,world_validate as v

backup=ROOT/'validation/precision-recovery-before';snapshot=json.loads((backup/'snapshot.json').read_text())
tree=ast.parse((backup/'tools/world_assembly.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='quantize')
namespace=dict(a.__dict__);exec(compile(ast.Module(body=[node],type_ignores=[]),'<original quantize>','exec'),namespace);old=namespace['quantize']
normal=0
for i in range(40):
    for shape,layer in [(box(i+.13,.2,i+7.8,9.2),'depare'),(LineString([(i+.12,.2),(i+3.2,6.4),(i+9,10)]),'contours')]:
        for grid in (.1,.7,2):
            before=old(shape,grid,layer);after=a.quantize(shape,grid,layer)
            assert shapely.to_wkb(before)==shapely.to_wkb(after);normal+=1
polygon=Polygon([(0,0),(20,0),(20,20),(0,20)],holes=[[(5,5),(15,5),(15,15),(5,15)]])
with patch('shapely.set_precision',side_effect=shapely.errors.GEOSException('Injected coastal side-location conflict')):
    fallback=a.quantize(polygon,1,'depare')
assert shapely.to_wkb(fallback)==shapely.to_wkb(polygon) and not fallback.covers(Point(10,10))
point=Point(.123,.456);assert a.quantize(point,100,'soundings') is point

work=ROOT/'work';request=work/'assembly/requests/prepare-4-3-3.json';spec=json.loads(request.read_text())['spec']
print('REPLAYING_ACTUAL_FAILED_JOB',spec['key'],flush=True)
result=a.run_jobs(work,'Recovery: actual failed preparation',[spec],1)[0]
log=(work/'logs/assembly-prepare-4-3-3.log').read_text()
assert 'OVERVIEW_PRECISION_FALLBACK' in log,'Expected regression geometry did not exercise fallback'
prepared=work/'assembly/prepared/4-3-3';checked=0
for p in prepared.glob('*.fgb'):
    frame=gpd.read_file(p);assert frame.crs.to_epsg()==3857 and shapely.is_valid(frame.geometry.values).all(),p
    checked+=len(frame)
assert checked>0

test=ROOT/'validation/precision-failure/overview-test';(test/'state').mkdir(parents=True,exist_ok=True)
destination=test/'assembly/prepared/4-3-3';destination.mkdir(parents=True,exist_ok=True)
for p in prepared.glob('*'):shutil.copy2(p,destination/p.name)
a.atomic_json(test/'plan.json',dict(cells={'4-3-3':{}}))
job=next(s for s in a.overview_jobs(['4-3-3']) if s['key']=='overview-4-3-3')
print('ENCODING_REPAIRED_CASE_OVERVIEWS',flush=True)
encoded=a.run_jobs(test,'Recovery: repaired-cell overview',[job],1)[0]['outputs'][0]
v.validate_archive(test,encoded,1)
validation=json.loads((test/'state/chart-validation.json').read_text());assert validation['status']=='passed'
report=dict(status='passed',normal_geometries_byte_identical=normal,injected_exception_preserves_exact_polygon_and_hole=True,
    sounding_point_coordinates_unchanged=True,actual_failed_job_passed=True,actual_fallback_exercised=True,
    prepared_features_validated=checked,repaired_cell_overview_encoded_and_validated=True,
    repaired_case_addressed_tiles=validation['addressed_tiles'],successful_preparation_checkpoints_to_preserve=len(snapshot['successful_preparations']),
    actual_failed_job_receipt=result['outputs'],world_build_not_started=True)
a.atomic_json(ROOT/'reports/precision-recovery-tests.json',report);print(json.dumps(report,indent=2),flush=True)

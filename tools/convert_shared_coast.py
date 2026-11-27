"""Convert the frozen land master and verify every feature's exact WKB."""
from pathlib import Path
import os,sys,json,hashlib,subprocess,ctypes as C,collections
from portable_env import ROOT,environment
WORK=ROOT/'coast-conversion'
if '--worker' not in sys.argv:
    env=environment(WORK)
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',str(Path(__file__).resolve()),'--worker'],env=env,cwd=WORK/'state').returncode)

contract=json.loads((ROOT.parent/'nautical-charts/coastline/contract.json').read_text())
assert contract['status']=='passed'
master=Path(contract['master']['path'])
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024**2),b''):h.update(chunk)
    return h.hexdigest()
assert digest(master)==contract['master']['sha256']
out=ROOT/'support/coastline';out.mkdir(parents=True,exist_ok=True)
partial=out/'land.partial.fgb';final=out/'land.fgb'
if not partial.exists() and not final.exists():
    command=['ogr2ogr','-f','FlatGeobuf','-nln','land','-lco','SPATIAL_INDEX=YES',
             '-dialect','SQLITE','-sql','SELECT fid AS master_id, geom FROM land_polygons',
             str(partial),str(master)]
    subprocess.run(command,check=True)
candidate=final if final.exists() else partial
print('COAST_CONVERTED',candidate,flush=True)

# Stream through the native C API to avoid loading continental geometry twice
# or repeatedly scanning a large dataset through skip/limit Python adapters.
binpath=ROOT/'runtime/gdal/Library/bin'
dllscope=os.add_dll_directory(str(binpath))
os.environ['GDAL_DRIVER_PATH']=str(ROOT/'runtime/gdal/Library/lib/gdalplugins')
gdal=C.CDLL(str(binpath/'gdal.dll'))
import sqlite3
def function(name,restype,*argtypes):
    f=getattr(gdal,name);f.restype=restype;f.argtypes=argtypes;return f
function('GDALAllRegister',None)()
open_dataset=function('GDALOpenEx',C.c_void_p,C.c_char_p,C.c_uint,C.c_void_p,C.c_void_p,C.c_void_p)
close=function('GDALClose',None,C.c_void_p)
get_layer=function('GDALDatasetGetLayerByName',C.c_void_p,C.c_void_p,C.c_char_p)
next_feature=function('OGR_L_GetNextFeature',C.c_void_p,C.c_void_p)
destroy=function('OGR_F_Destroy',None,C.c_void_p)
get_index=function('OGR_F_GetFieldIndex',C.c_int,C.c_void_p,C.c_char_p)
get_id=function('OGR_F_GetFieldAsInteger64',C.c_longlong,C.c_void_p,C.c_int)
get_geometry=function('OGR_F_GetGeometryRef',C.c_void_p,C.c_void_p)
wkb_size=function('OGR_G_WkbSize',C.c_int,C.c_void_p)
wkb_export=function('OGR_G_ExportToWkb',C.c_int,C.c_void_p,C.c_int,C.c_void_p)
connection=sqlite3.connect(master.as_uri()+'?mode=ro',uri=True)
expected=collections.Counter()
for fid,blob in connection.execute('SELECT fid,geom FROM land_polygons NOT INDEXED'):
    kind=(blob[3]>>1)&7;skip=8+[0,32,48,48,64][kind]
    expected[hashlib.sha256(blob[skip:]).digest()]+=1
total=sum(expected.values());connection.close();print('SOURCE_FEATURE_HASHES',total,flush=True)
dataset=open_dataset(str(candidate).encode(),4,None,None,None);assert dataset,'Cannot open converted FGB'
layer=get_layer(dataset,b'land');assert layer
verified=0
try:
    while True:
        feature=next_feature(layer)
        if not feature:break
        try:
            geometry=get_geometry(feature)
            size=wkb_size(geometry);buffer=C.create_string_buffer(size)
            assert wkb_export(geometry,1,buffer)==0
            key=hashlib.sha256(buffer.raw).digest()
            assert expected.get(key,0)>0,('Geometry changed or duplicated',verified)
            expected[key]-=1
            if expected[key]==0:del expected[key]
            verified+=1
            if verified%100000==0:print('EXACT_WKB_VERIFIED',verified,flush=True)
        finally:destroy(feature)
finally:close(dataset)
assert not expected and verified==total
if candidate==partial:os.replace(partial,final)
report=dict(status='passed',source_master=str(master),source_sha256=contract['master']['sha256'],
            output=str(final),sha256=digest(final),features=verified,crs='EPSG:3857',
            indexed=True,every_feature_wkb_identical=True,simplification=0)
(out/'conversion.json').write_text(json.dumps(report,indent=2))
(out/'source-contract.json').write_text(json.dumps(contract,indent=2))
print(json.dumps(report),flush=True)

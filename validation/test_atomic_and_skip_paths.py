from pathlib import Path
import ctypes,json,os,subprocess,tempfile,threading,time
from portable_env import ROOT
from atomic_files import atomic_json
import geopandas as gpd,numpy as np,rasterio,mercantile,shapely
from shapely.geometry import box
from rasterio.transform import from_bounds
import deep_fast
checks=[]
kernel=ctypes.WinDLL('kernel32',use_last_error=True)
kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p];kernel.CreateFileW.restype=ctypes.c_void_p
kernel.CloseHandle.argtypes=[ctypes.c_void_p]
def lock(path):
    handle=kernel.CreateFileW(str(path),0x80000000,1,None,3,0x80,None)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    return handle
with tempfile.TemporaryDirectory(prefix='atomic-skip-') as directory:
    folder=Path(directory);status=folder/'status.json';atomic_json(status,{'value':0})
    handle=lock(status);threading.Timer(.3,lambda:kernel.CloseHandle(handle)).start()
    start=time.monotonic();assert atomic_json(status,{'value':1});assert time.monotonic()-start>=.25
    assert json.loads(status.read_text())['value']==1;checks.append('real_windows_read_lock_retried')
    handle=lock(status)
    try:assert atomic_json(status,{'value':2},best_effort=True,timeout=.1) is False
    finally:kernel.CloseHandle(handle)
    assert json.loads(status.read_text())['value']==1
    assert atomic_json(status,{'value':3},best_effort=True);checks.append('locked_progress_does_not_abort_and_recovers')
    handle=lock(status)
    try:
        try:atomic_json(status,{'value':4},timeout=.1);raise AssertionError('Critical publication must fail on persistent lock')
        except OSError:pass
    finally:kernel.CloseHandle(handle)
    checks.append('critical_receipt_remains_strict')
    errors=[]
    def writer(i):
        try:
            for j in range(8):atomic_json(status,dict(writer=i,iteration=j))
        except Exception as e:errors.append(str(e))
    threads=[threading.Thread(target=writer,args=(i,)) for i in range(4)]
    for t in threads:t.start()
    for t in threads:t.join()
    assert not errors,errors
    assert json.loads(status.read_text())['iteration']==7;checks.append('concurrent_writers_have_unique_temporary_files')
    land=folder/'land.fgb';lake=folder/'lake.fgb'
    bounds=mercantile.xy_bounds(100,100,8);region=box(*bounds)
    os.environ['LANDMASK']=str(land);os.environ.pop('BBOX',None)
    gpd.GeoDataFrame(geometry=[region.buffer(1000)],crs=3857).to_file(land,driver='FlatGeobuf')
    os.environ.pop('CHART_LAKEMASK',None)
    assert deep_fast.land_proof('8-100-100-8');checks.append('fully_land_core_skips')
    gpd.GeoDataFrame(geometry=[box(bounds.left+100,bounds.bottom+100,bounds.left+500,bounds.bottom+500)],crs=3857).to_file(lake,driver='FlatGeobuf')
    os.environ['CHART_LAKEMASK']=str(lake)
    assert deep_fast.land_proof('8-100-100-8') is None;checks.append('surveyed_lake_prevents_land_skip')
    os.environ.pop('CHART_LAKEMASK')
    gpd.GeoDataFrame(geometry=[box(bounds.left,bounds.bottom,(bounds.left+bounds.right)/2,bounds.top)],crs=3857).to_file(land,driver='FlatGeobuf')
    assert deep_fast.land_proof('8-100-100-8') is None;checks.append('coastline_prevents_land_skip')
    gpd.GeoDataFrame(geometry=[],crs=3857).to_file(land,driver='FlatGeobuf')
    paths=[]
    for x in range(0,3):
        for y in range(10,13):
            p=folder/f'{x}-{y}.tif';b=mercantile.xy_bounds(x,y,4)
            with rasterio.open(p,'w',driver='GTiff',width=32,height=32,count=1,dtype='float32',crs=3857,nodata=-9999,transform=from_bounds(*b,32,32),tiled=True,blockxsize=16,blockysize=16) as dst:dst.write(np.full((32,32),-800,dtype='float32'),1)
            paths.append(str(p))
    assert deep_fast.stem_proof('4-1-11-8',paths);checks.append('global_mercator_tile_roundoff_does_not_block_deep_skip')
    # A real gap far smaller than a pixel still must not become proven coverage.
    p=folder/'gap.tif'
    with rasterio.open(p,'w',driver='GTiff',width=32,height=32,count=1,dtype='float32',crs=3857,nodata=-9999,transform=from_bounds(0,0,320,320,32,32),tiled=True,blockxsize=16,blockysize=16) as dst:dst.write(np.full((32,32),-800,dtype='float32'),1)
    assert deep_fast.prove((-0.00001,0,320,320),[p],str(land)) is None;checks.append('real_coverage_gap_still_rejected')
    from shapely.geometry import Polygon
    far=Polygon([(0,0),(320,0),(320,20),(20,20),(20,320),(0,320),(0,0)])
    gpd.GeoDataFrame(geometry=[far],crs=3857).to_file(land,driver='FlatGeobuf')
    assert deep_fast.prove((40,40,280,280),[p],str(land));checks.append('distant_continent_bbox_does_not_block_open_ocean')
    gpd.GeoDataFrame(geometry=[far,box(100,100,110,110)],crs=3857).to_file(land,driver='FlatGeobuf')
    assert deep_fast.prove((40,40,280,280),[p],str(land)) is None;checks.append('all_land_candidates_checked_for_small_islands')
    atomic_json(status,dict(phase='complete'))
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result=subprocess.run([str(ps),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'Status.ps1'),'-WorkDir',str(folder)],capture_output=True,text=True)
    assert result.returncode==0,(result.stdout,result.stderr);checks.append('powershell_shared_read_status_works')
report=dict(status='passed',checks=checks)
(ROOT/'reports/status-and-skip-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

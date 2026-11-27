"""Deep skip must be exact, halo aware, and never discard a 500m isobath."""
from pathlib import Path
import tempfile,json
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.transform import from_bounds
from shapely.geometry import box
import deep_fast
checks=[]
with tempfile.TemporaryDirectory(prefix='deep-fast-test-') as directory:
    root=Path(directory);land=root/'land.fgb'
    gpd.GeoDataFrame(geometry=[],crs=3857).to_file(land,driver='FlatGeobuf')
    counter=0
    def raster(array):
        global counter
        counter+=1;path=root/f'mosaic{counter}.tif'
        with rasterio.open(path,'w',driver='GTiff',width=32,height=32,count=1,dtype='float32',nodata=-9999,crs=3857,transform=from_bounds(0,0,320,320,32,32),tiled=True,blockxsize=16,blockysize=16) as dst:dst.write(array,1)
        return str(path)
    deep=np.full((32,32),-800,dtype='float32')
    assert deep_fast.prove((20,20,300,300),[raster(deep)],str(land));checks.append('all_deep')
    exact=deep.copy();exact[10,10]=-500
    assert deep_fast.prove((20,20,300,300),[raster(exact)],str(land)) is None;checks.append('exact_500_retained')
    shallow=deep.copy();shallow[1,1]=-100
    assert deep_fast.prove((0,0,320,320),[raster(shallow)],str(land)) is None;checks.append('shallow_halo_retained')
    missing=deep.copy();missing[10,10]=-9999
    assert deep_fast.prove((20,20,300,300),[raster(missing)],str(land)) is None;checks.append('nodata_rejected')
    assert deep_fast.prove((-20,0,320,320),[raster(deep)],str(land)) is None;checks.append('incomplete_coverage_rejected')
    island=root/'island.fgb';gpd.GeoDataFrame(geometry=[box(80,80,100,100)],crs=3857).to_file(island,driver='FlatGeobuf')
    assert deep_fast.prove((20,20,300,300),[raster(deep)],str(island)) is None;checks.append('island_rejected')
    assert deep_fast.prove((20,20,300,300),[raster(deep),raster(exact)],str(land)) is None;checks.append('overlapping_shallow_survey_retained')
report=dict(status='passed',checks=checks)
from portable_env import ROOT
(ROOT/'reports/deep-fast-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

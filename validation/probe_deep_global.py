from pathlib import Path
import tempfile,os,json
from portable_env import ROOT
import numpy as np,rasterio,geopandas as gpd,mercantile
from rasterio.transform import from_bounds
import deep_fast
with tempfile.TemporaryDirectory() as directory:
    folder=Path(directory);land=folder/'land.fgb'
    gpd.GeoDataFrame(geometry=[],crs=3857).to_file(land,driver='FlatGeobuf');os.environ['LANDMASK']=str(land)
    paths=[]
    for x in range(0,3):
        for y in range(10,13):
            p=folder/f'{x}-{y}.tif';bounds=mercantile.xy_bounds(x,y,4)
            with rasterio.open(p,'w',driver='GTiff',count=1,width=32,height=32,dtype='float32',crs=3857,nodata=-9999,transform=from_bounds(*bounds,32,32),tiled=True,blockxsize=16,blockysize=16) as dst:dst.write(np.full((32,32),-800,dtype='float32'),1)
            paths.append(str(p))
    result=deep_fast.stem_proof('4-1-11-8',paths)
    print(json.dumps(dict(global_grid_deep_proof=result)),flush=True)

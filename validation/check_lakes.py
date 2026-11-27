from pathlib import Path
import json,numpy as np,geopandas as gpd,rasterio
from shapely.geometry import Point
from pyproj import Transformer
from rasterio.transform import from_origin
from portable_env import ROOT
from source_datum import transform_file
selected=ROOT/'validation/real-sources/state/store/selected-lakes.fgb'
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
checks={}
for name,lon,lat in [('vanern',13.5,58.9),('vattern',14.5,58.3)]:
    p=Point(*xy(lon,lat));frame=gpd.read_file(selected,bbox=(p.x-1,p.y-1,p.x+1,p.y+1))
    checks[name]=any(g.covers(p) for g in frame.geometry)
    assert checks[name],name
surface=ROOT/'support/datum/gebco_caspian.tif'
for name,lon,lat,want in [('caspian',50,42,-10),('outside',10,50,-38)]:
    path=ROOT/'validation'/f'datum-{name}.tif'
    with rasterio.open(path,'w',driver='GTiff',width=4,height=4,count=1,dtype='float32',crs=4326,transform=from_origin(lon-.01,lat+.01,.005,.005),nodata=-9999) as dst:dst.write(np.full((4,4),-38,dtype='float32'),1)
    transform_file(str(path),False,0,surface=str(surface))
    with rasterio.open(path) as src:assert np.allclose(src.read(1),want),name
    checks[name+'_datum']=True
report=dict(status='passed',checks=checks,reference='Historical GEBCO Caspian lake surface -28m MSL, not current water level')
(ROOT/'reports/lake-datum-tests.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)

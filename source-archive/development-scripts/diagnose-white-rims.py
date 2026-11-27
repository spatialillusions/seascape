import sys,os,json,subprocess
from pathlib import Path
import numpy as np, geopandas as gpd, shapely,rasterio
from shapely.geometry import box
from shapely.ops import transform
from pyproj import Transformer
import smooth,landmask,chart_ocean,config,depare_run,mercantile
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
ll=Transformer.from_crs(3857,4326,always_xy=True).transform
core=transform(xy,box(11.205,58.575,11.265,58.615))
pad=core.buffer(2500).bounds
folder=Path('/tmp/rim-check');folder.mkdir(exist_ok=True)
raw=str(folder/'raw.tif');dem=str(folder/'surface.tif')
subprocess.run(['gdalbuildvrt','-q',str(folder/'source.vrt'),'/state/store/mosaic/tiles/6-33-19-10.tif','/state/store/mosaic/tiles/6-34-19-10.tif'],check=True)
subprocess.run(['gdal_translate','-q','-projwin',str(pad[0]),str(pad[3]),str(pad[2]),str(pad[1]),'-ot','Float32',str(folder/'source.vrt'),raw],check=True)
import shutil
shutil.copyfile(raw,dem);smooth.smooth_tiff(dem);landmask.cut_to_land(dem,10,chart_surface=True)
sea=chart_ocean.water_geometry(core.bounds,inland=False)
if '--rebuild' in sys.argv:
 path,count=depare_run._depare_dem(dem,mercantile.tile(11.235,58.595,4),10,str(folder),'coastal-zero-fix',levels_m=config.contour_levels_at(13),levels_ft=[],tol_z=13)
 paths=[path]
else:paths=['/state/store/depare/'+s+'-t13.fgb' for s in ['6-33-19-10','6-34-19-10']]
frames=[]
for path in paths:
 frame=chart_ocean.read_fgb(path,bbox=transform(ll,core).bounds)
 frame.geometry=frame.geometry.intersection(transform(ll,core))
 frame=frame.to_crs(3857);frame.geometry=shapely.make_valid(frame.geometry.values)
 frames.append(frame)
import pandas as pd
gdf=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),crs=3857)
allbands=shapely.union_all(gdf[gdf.sys=='m'].geometry).intersection(sea)
blue=shapely.union_all(gdf[(gdf.sys=='m')&(gdf.drval2<=30)].geometry).intersection(sea)
deep=shapely.union_all(gdf[(gdf.sys=='m')&(gdf.drval1>=30)].geometry).intersection(sea)
xs=np.arange(core.bounds[0]+5,core.bounds[2],10);ys=np.arange(core.bounds[1]+5,core.bounds[3],10)
xx,yy=np.meshgrid(xs,ys);coords=np.column_stack((xx.ravel(),yy.ravel()))
shapely.prepare(sea);shapely.prepare(blue);shapely.prepare(deep)
points=shapely.points(coords);wet=shapely.contains(sea,points);white=wet&~shapely.covers(blue,points)
coords=coords[white];points=points[white]
with rasterio.open(raw) as src:r=np.asarray(list(src.sample(coords)))[:,0]
with rasterio.open(dem) as src:d=np.asarray(list(src.sample(coords)))[:,0]
isdeep=shapely.covers(deep,points)
classes={'deep_polygon':isdeep,'unclassified_positive_surface':(~isdeep)&(d>0),
 'unclassified_nodata':(~isdeep)&(d==-9999),'unclassified_zero':(~isdeep)&(d==0),
 'unclassified_shallow_surface':(~isdeep)&(d<0)&(d>=-30),
 'unclassified_deep_surface':(~isdeep)&(d<-30)&(d!=-9999)}
report={'white_samples':len(coords),'sampling_step_projected_m':10,'classes':{k:int(v.sum()) for k,v in classes.items()}}
examples=[]
for k,v in classes.items():
 for i in np.flatnonzero(v)[:5]:examples.append(dict(kind=k,lonlat=list(ll(*coords[i])),raw_elevation_m=float(r[i]),chart_surface_elevation_m=float(d[i])))
report['examples']=examples
name='white-rim-after' if '--rebuild' in sys.argv else 'white-rim-diagnosis'
Path('/work/'+name+'.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if '--rebuild' in sys.argv:
 shutil.copyfile(path,'/work/fjallbacka-coast-fixed.fgb')

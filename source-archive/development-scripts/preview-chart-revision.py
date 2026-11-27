import os,sys,json,tempfile,subprocess,shutil,time
from pathlib import Path
import geopandas as gpd,numpy as np,shapely,mercantile,rasterio
from shapely.geometry import box,mapping
from shapely.ops import transform
from pyproj import Transformer
import smooth,landmask,depare_run,chart_ocean,contour_run,config
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
ll=Transformer.from_crs(3857,4326,always_xy=True).transform
bounds=transform(xy,box(11.15,58.54,11.32,58.65)).bounds
core=transform(xy,box(11.205,58.575,11.265,58.615))
folder='/tmp/fjallbacka-revision';os.makedirs(folder,exist_ok=True)
dem=folder+'/surface.tif'
subprocess.run(['gdalbuildvrt','-q','-overwrite',folder+'/source.vrt','/state/store/mosaic/tiles/6-33-19-10.tif','/state/store/mosaic/tiles/6-34-19-10.tif'],check=True)
subprocess.run(['gdal_translate','-q','-projwin',str(bounds[0]),str(bounds[3]),str(bounds[2]),str(bounds[1]),'-ot','Float32','-co','TILED=YES','-co','COMPRESS=ZSTD',folder+'/source.vrt',dem],check=True)
smooth.smooth_tiff(dem)
landmask.cut_to_land(dem,10,chart_surface=True)
res=depare_run._depare_dem(dem,mercantile.tile(11.23,58.59,4),10,folder,'fjallbacka-test',levels_m=config.contour_levels_at(13),levels_ft=[],tol_z=13)
out,count=res
new=gpd.read_file(out).to_crs(3857)
import pandas as pd
old=gpd.GeoDataFrame(pd.concat([chart_ocean.read_fgb('/state/store/depare/'+s+'-t13.fgb') for s in ['6-33-19-10','6-34-19-10']],ignore_index=True)).to_crs(3857)
sea=chart_ocean.water_geometry(core.bounds,inland=False)
new=new[(new.sys=='m') & new.drval1.notna()].copy();old=old[(old.sys=='m') & old.drval1.notna()].copy()
report={}
for name,gdf in [('before',old),('after',new)]:
 gdf.geometry=gdf.geometry.intersection(sea)
 gdf=gdf[~gdf.is_empty].copy()
 lines=contour_run._level_lines(gdf,[2,5,10,20,30,50,100,200,300,400,500])
 colored=shapely.union_all(gdf[gdf.drval2<=30].geometry)
 land=chart_ocean.mask_geometry('/masks/land.fgb',core.bounds)
 coast=land.boundary.intersection(core.buffer(-100))
 rim=coast.buffer(40).intersection(sea)
 angles=[]
 for line in lines.values():
  for part in shapely.get_parts(line):
   p=shapely.get_coordinates(part)
   if len(p)<3:continue
   d=np.diff(p,axis=0);valid=(np.linalg.norm(d[:-1],axis=1)>1)&(np.linalg.norm(d[1:],axis=1)>1)
   v=np.degrees(np.arctan2(d[:,1],d[:,0]));turn=np.abs((np.diff(v)+180)%360-180)
   angles.extend(turn[valid].tolist())
 report[name]={'vertices':int(shapely.get_num_coordinates(gdf.geometry.values).sum()),'turn_p90_deg':float(np.percentile(angles,90)), 'turn_over_45':sum(x>45 for x in angles),'coloured_fraction_of_40m_coast_strip':colored.intersection(rim).area/rim.area}
 # A self-contained SVG comparison using exact OSM land. This is GIS plotting,
 # not an image edit. Render it in the browser when reviewing the small test.
 w,s,e,n=core.bounds;width=1000;height=1000*(n-s)/(e-w)
 paths=[]
 def path(g):
  parts=[]
  for p in chart_ocean.polygon_parts(g):
   for ring in [p.exterior,*p.interiors]:
    c=np.asarray(ring.coords);q=np.column_stack(((c[:,0]-w)/(e-w)*width,(n-c[:,1])/(e-w)*width))
    parts.append('M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in q)+' Z')
  return ' '.join(parts)
 paths.append(f'<path d="{path(land.intersection(core))}" fill="#ddd3bb" fill-rule="evenodd"/>')
 for limit,color in [(30,'#DDF0FB'),(5,'#BDE1F6')]:
  geom=shapely.union_all(gdf[gdf.drval2<=limit].geometry)
  paths.append(f'<path d="{path(geom)}" fill="{color}" fill-rule="evenodd"/>')
 for depth,geom in lines.items():
  for p in shapely.get_parts(geom):
   c=shapely.get_coordinates(p);q=np.column_stack(((c[:,0]-w)/(e-w)*width,(n-c[:,1])/(e-w)*width))
   d='M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in q)
   paths.append(f'<path d="{d}" fill="none" stroke="#42ACCA" stroke-width=".8"/>')
 Path(f'/work/fjallbacka-{name}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/>'+''.join(paths)+'</svg>')
Path('/work/chart-revision-preview.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
shutil.copyfile(out,'/work/fjallbacka-revision.fgb')

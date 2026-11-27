from pathlib import Path
import geopandas as gpd,numpy as np,shapely
from shapely.geometry import box
from shapely.ops import transform
from pyproj import Transformer
import chart_ocean,contour_run
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
region=box(11.205,58.575,11.265,58.615);core=transform(xy,region)
sea=chart_ocean.water_geometry(core.bounds,inland=False)
land=chart_ocean.mask_geometry('/masks/land.fgb',core.bounds).intersection(core)
for label,paths in [('before',['/state/store/depare/'+s+'-t13.fgb' for s in ['6-33-19-10','6-34-19-10']]),('after',['/work/fjallbacka-coast-fixed.fgb'])]:
 frames=[]
 for file in paths:
  f=chart_ocean.read_fgb(file,bbox=region.bounds)
  f.geometry=f.geometry.intersection(region);f=f.to_crs(3857)
  f.geometry=shapely.make_valid(f.geometry.values);f=f[(f.sys=='m')&f.drval1.notna()].copy()
  f.geometry=f.geometry.intersection(sea);frames.append(f)
 import pandas as pd
 f=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),crs=3857)
 f=f[~f.is_empty]
 lines=contour_run._level_lines(f,[2,5,10,20,30,50,100,200,300,400,500])
 w,s,e,n=core.bounds;width=1000;height=width*(n-s)/(e-w)
 def path(g):
  paths=[]
  for p in chart_ocean.polygon_parts(g):
   for ring in [p.exterior,*p.interiors]:
    q=np.asarray(ring.coords);q=np.column_stack(((q[:,0]-w)/(e-w)*width,(n-q[:,1])/(e-w)*width))
    paths.append('M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in q)+' Z')
  return ' '.join(paths)
 elements=[f'<rect width="100%" height="100%" fill="white"/>',f'<path d="{path(land)}" fill="#ddd3bb" fill-rule="evenodd"/>']
 for limit,color in [(30,'#DDF0FB'),(5,'#BDE1F6')]:
  blue=shapely.union_all(f[f.drval2<=limit].geometry)
  elements.append(f'<path d="{path(blue)}" fill="{color}" fill-rule="evenodd"/>')
 for line in lines.values():
  for part in shapely.get_parts(line):
   q=shapely.get_coordinates(part);q=np.column_stack(((q[:,0]-w)/(e-w)*width,(n-q[:,1])/(e-w)*width))
   d='M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in q)
   elements.append(f'<path d="{d}" fill="none" stroke="#42ACCA" stroke-width=".8"/>')
 Path('/work/coast-fix-'+label+'.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'+''.join(elements)+'</svg>')
print('COAST_FIX_PREVIEW_COMPLETE',flush=True)

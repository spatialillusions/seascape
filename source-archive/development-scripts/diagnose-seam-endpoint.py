import os,sys,json
sys.path.insert(0,'/app/pipelines');os.chdir('/state')
import seam_check as s,chart_ocean,landmask,shapely
from shapely.geometry import Point
from pyproj import Transformer
A='6-35-18-10';B='6-35-19-10';edge=s.shared_edge(s.parse_stem(A),s.parse_stem(B));on=1e-5*s.pixel_deg(10)
sets=[];parts=[]
for stem in [A,B]:
 f=chart_ocean.read_fgb(f'store/contour/{stem}-t13.fgb',where='depth_abs_m = 2')
 lines=[p for g in f.geometry for p in g.geoms]
 vals=[v for p in lines for v in s._crossings(list(p.coords),edge,on)]
 sets.append(s._dedupe(vals,on));parts.append(lines)
matched,aa,bb=s._match(*sets,3*s.pixel_deg(10))
print('Missing exact 2m seam endpoints',aa,bb,'seam latitude',edge.const,flush=True)
project=Transformer.from_crs(4326,3857,always_xy=True).transform
for side,vals in enumerate([aa,bb]):
 for lon in vals:
  point=Point(lon,edge.const);xy=Point(*project(lon,edge.const))
  land=chart_ocean.gpd.read_file(landmask.path(),bbox=(xy.x-1,xy.y-1,xy.x+1,xy.y+1),columns=[])
  print('ENDPOINT',lon,edge.const,'on_land',bool(shapely.covers(land.geometry.values,xy).any()),flush=True)
  for line in parts[side]:
   if any(abs(v-lon)<on for v in s._crossings(list(line.coords),edge,on)):
    print('LINE',dict(closed=line.is_closed,bounds=line.bounds,first=list(line.coords)[0],last=list(line.coords)[-1],vertices=len(line.coords)),flush=True)

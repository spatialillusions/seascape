import sys,time
sys.path.insert(0,'/app/pipelines')
import geopandas as gpd,shapely,chart_ocean,contour_run
from shapely.geometry import Point,box
from pyproj import Transformer
p=Point(17.87372587,58.81374171570782);window=box(p.x-.002,p.y-.002,p.x+.002,p.y+.002)
g=chart_ocean.read_fgb('/state/store/depare/6-35-18-10-t13.fgb',where="sys = 'm' AND drval1 < 5")
g=g.iloc[g.sindex.query(window)].copy();g.geometry=g.geometry.intersection(window);g=g[~g.geometry.is_empty].to_crs(3857)
t=time.monotonic();result=contour_run._level_lines(g,[2])
project=Transformer.from_crs(4326,3857,always_xy=True).transform
xy=Point(*project(p.x,p.y));distance=result[2].distance(xy)
assert distance<.01,distance
print('REAL_2M_GAP_REPAIR_PASSED','distance_m',distance,'seconds',time.monotonic()-t,flush=True)

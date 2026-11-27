import os,sys
sys.path.insert(0,'/app/pipelines');os.chdir('/state')
import chart_ocean,shapely
from shapely.geometry import Point,box
from shapely.ops import nearest_points
from pyproj import Transformer
p=Point(17.87372587,58.81374171570782);xy=Transformer.from_crs(4326,3857,always_xy=True).transform
for stem in ['6-35-18-10','6-35-19-10']:
 lines=chart_ocean.read_fgb(f'store/contour/{stem}-t13.fgb',where='depth_abs_m = 2')
 g=lines.geometry.iloc[0];n=nearest_points(g,p)[0]
 xx,yy=xy(p.x,p.y);nx,ny=xy(n.x,n.y)
 print(stem,'nearest contour',n.wkt,'distance m',((nx-xx)**2+(ny-yy)**2)**.5,flush=True)
 area=chart_ocean.read_fgb(f'store/depare/{stem}-t13.fgb',where="sys = 'm' AND drval1 < 5")
 window=box(p.x-.002,p.y-.002,p.x+.002,p.y+.002)
 area=area.iloc[area.sindex.query(window)]
 b0=shapely.union_all([g.boundary for g in area[area.drval1==0].geometry])
 b2=shapely.union_all([g.boundary for g in area[area.drval1==2].geometry])
 shared=shapely.intersection(b0,b2,grid_size=1e-9)
 print(stem,'shared 2m boundary near seam',shared.intersection(window).wkt[:2400],flush=True)
 print(stem,'existing 2m line near seam',g.intersection(window).wkt[:2400],flush=True)

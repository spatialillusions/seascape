import os,tempfile,shutil,json,sys
from pathlib import Path
import mercantile,geopandas as gpd
import smooth,depare_run,config,contour_run,seam_check
out=Path('/work/native-revision');out.mkdir(exist_ok=True)
for stem in ['6-33-19-10','6-34-19-10']:
 with tempfile.TemporaryDirectory(prefix='native-revision-') as d:
  dem=d+'/surface.tif'
  print('Preparing',stem,flush=True);smooth.prepare_window(stem,dem)
  z,x,y,cz=map(int,stem.split('-'))
  fgb,count=depare_run._depare_dem(dem,mercantile.Tile(x,y,z),cz,d,stem,levels_m=config.contour_levels_at(13),levels_ft=[],tol_z=13)
  dest=out/(stem+'-t13.fgb');shutil.copyfile(fgb,dest)
  print('PROBE_NATIVE_FINISHED',stem,count,flush=True)
edge=seam_check.shared_edge(seam_check.parse_stem('6-33-19-10'),seam_check.parse_stem('6-34-19-10'))
print(edge,flush=True)
ok,report=seam_check.check_depare(str(out/'6-33-19-10-t13.fgb'),str(out/'6-34-19-10-t13.fgb'),edge,10)
print('\n'.join(report),flush=True);assert ok

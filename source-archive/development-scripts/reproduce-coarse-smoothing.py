import os,tempfile
os.environ['CHART_SMOOTH_DEBUG']='/work/coarse-smoothing-failure.pickle'
import config,depare_run,landmask,mercantile
stem='6-36-16-10'
tier=next(t for t in config.depare_tiers(10) if t.first==6)
with tempfile.TemporaryDirectory(prefix='coarse-check-') as d:
 dem=depare_run._tier_surface(stem,tier,d+'/surface.tif')
 landmask.cut_to_land(dem,tier.surface,chart_surface=True)
 z,x,y,cz=map(int,stem.split('-'))
 depare_run._depare_dem(dem,mercantile.Tile(x,y,z),cz,d,'coarse-regression',levels_m=tier.levels_m,levels_ft=[],tol_z=tier.vertex_z)
print('COARSE_SMOOTHING_PASSED',flush=True)

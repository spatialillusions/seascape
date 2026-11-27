"""Regression fixtures for shared depth curves, source shoals and coastal boundaries."""
import os,sys,json,tempfile
os.environ.update(CHART_OVERLAY='1',SMOOTH_DEM_SIGMA='1.5',SMOOTH_DEM_SIGMA_DEEP='4',SMOOTH_MASK_SIGMA='1')
import numpy as np, shapely, geopandas as gpd, rasterio
from shapely.geometry import Polygon,box,Point
from rasterio.transform import from_origin
from unittest.mock import patch
from scipy.ndimage import gaussian_filter
import smooth,chart_smooth,landmask,contour_run,depare_run

# A shared jagged chain, a small shoal and a narrow channel. Both owners must
# retain identical boundaries after rounding, without losing components/holes.
chain=[(5+(i%2)*.5,i) for i in range(1,20)]
a=Polygon([(0,0),(5,0),*chain,(5,20),(0,20)])
b=box(0,0,10,20).difference(a)
out=chart_smooth.round_coverage([a,b])
assert shapely.coverage_is_valid(out)
assert out[0].intersection(out[1]).area<1e-10
assert shapely.union_all(out).symmetric_difference(box(0,0,10,20)).area<1e-9
assert shapely.get_num_coordinates(out).sum()>shapely.get_num_coordinates([a,b]).sum()*2
shared=out[0].boundary.intersection(out[1].boundary)
assert shared.length>19.9
gdf=gpd.GeoDataFrame({'geometry':out,'drval1':[0.,5.],'drval2':[5.,30.]},crs=3857)
line=contour_run._level_lines(gdf,[5])[5]
assert line.symmetric_difference(shared).length<1e-8
# With a scalar halo, cropping each side AFTER smoothing must coincide.
left=[g.intersection(box(0,0,10,10)) for g in out]
right=[g.intersection(box(0,10,10,20)) for g in out]
assert left[0].intersection(box(0,10,10,10)).equals(right[0].intersection(box(0,10,10,10)))
# Independent buffered windows with a different small feature elsewhere must
# produce the SAME shared edge. Local protection must not select tile-wide alpha.
deep=box(0,0,10,20)
shoal=Polygon([(7.9,15),(8.1,15),(8,15.03)])
base=[a,deep.difference(a).difference(shoal),shoal]
lo=[p.intersection(box(0,0,10,13)) for p in base if not p.intersection(box(0,0,10,13)).is_empty]
hi=[p.intersection(box(0,7,10,20)) for p in base if not p.intersection(box(0,7,10,20)).is_empty]
lo=chart_smooth.round_coverage(lo);hi=chart_smooth.round_coverage(hi)
seam=shapely.LineString([(0,10),(10,10)])
assert lo[0].intersection(seam).symmetric_difference(hi[0].intersection(seam)).length<1e-8
# Millimetre-scale invalid source edges must be noded, not disable smoothing
# for a whole native tile. Shallower owner is last, as in the depth ladder.
bad=Polygon([(10,0),(20,0),(20,100),(10,100),(9.998,99.998)])
fixed=chart_smooth.round_coverage([bad,box(0,0,10,100)])
assert shapely.coverage_is_valid(fixed)
assert abs(shapely.area(fixed).sum()-2000)<.01

# Nodata is excluded, not treated as 0 m; flat underwater depth stays flat.
dem=np.full((120,120),-20,dtype='float32');dem[:,:10]=-9999
got=smooth.smooth_array(dem,76)
assert np.allclose(got[:,10:],-20,atol=1e-4)
assert (got[:,:10]==-9999).all()
# Retain a 4m shoal on a 20m floor and a two-cell-wide 20m channel in 4m water.
dem=np.full((120,120),-20,dtype='float32');dem[60,60]=-4
got=smooth.smooth_array(dem,76)
assert abs(got[60,60]+4)<1e-3,(got[60,60],'shoal peak lost')
for size in [1,2,3,4,5,7,9]:
 shoal_patch=np.full((100,100),-20,dtype='float32')
 shoal_patch[50-size//2:50-size//2+size,50-size//2:50-size//2+size]=-1.9
 rounded=smooth.smooth_array(shoal_patch,76)
 assert -2<rounded.max()<=-1.899,(size,rounded.max(),'shoal lost or exaggerated')
channel=np.full((120,120),-4,dtype='float32');channel[:,59:61]=-20
cut=smooth.smooth_array(channel,76)
assert cut[60,60]<-10,cut[60,60]
# Blockwise smoothing agrees with full-array smoothing across internal edges.
with tempfile.TemporaryDirectory() as d:
 p=d+'/test.tif'
 rng=np.random.default_rng(12)
 dem=(-20+rng.normal(0,2,(280,280))).astype('float32');dem[30:80,30:80]=-9999
 with rasterio.open(p,'w',driver='GTiff',width=280,height=280,count=1,dtype='float32',nodata=-9999,crs=3857,transform=from_origin(0,280*76,76,76)) as dst:dst.write(dem,1)
 expected=smooth.smooth_array(dem,76)
 smooth.smooth_tiff(p,block=64)
 with rasterio.open(p) as src:assert np.max(np.abs(src.read(1)-expected))<1e-3
 # The 0m boundary is applied only to valid chart-surface land. Sounding
 # source windows continue to use the default land exclusion sentinel.
 p=d+'/coast.tif';a=np.full((6,6),-4.,dtype='float32');a[0,0]=-9999;a[1,1]=3
 profile=dict(driver='GTiff',width=6,height=6,count=1,dtype='float32',nodata=-9999,crs=3857,transform=from_origin(0,456,76,76))
 with rasterio.open(p,'w',**profile) as dst:dst.write(a,1)
 def mask(bounds,res,z,out):
  data=np.zeros((6,6),dtype='uint8');data[:,:3]=1
  with rasterio.open(out,'w',**{**profile,'dtype':'uint8','nodata':None}) as dst:dst.write(data,1)
  return out
 with patch.object(landmask,'window_mask',mask):landmask.cut_to_land(p,10,chart_surface=True)
 with rasterio.open(p) as src:
  b=src.read(1);assert b[0,0]==-9999;assert np.allclose(b[1:,:3],landmask.CHART_SHORE_M);assert (b[:,3:]==-4).all()
 with rasterio.open(p,'w',**profile) as dst:dst.write(a,1)
 with patch.object(landmask,'window_mask',mask):landmask.cut_to_land(p,10)
 with rasterio.open(p) as src:
  b=src.read(1);assert b[0,0]==-9999;assert b[1,1]==3;assert b[2,2]==1000;assert (b[:,3:]==-4).all()
 # Exercise GDAL itself: the derived datum plateau belongs in the 0-2m
 # water bucket, rather than disappearing into the omitted drying bucket.
 p=d+'/datum.tif'
 with rasterio.open(p,'w',**profile) as dst:dst.write(np.full((6,6),landmask.CHART_SHORE_M,dtype='float32'),1)
 raw=depare_run.partitions(p,[-30,-5,-2,0,10],d+'/datum.fgb')
 shallow=depare_run.read_bucket(raw,'amax = 0')
 assert not shallow.empty
 assert shapely.union_all(shallow.geometry).covers(Point(228,228)), 'Datum plateau missing from shallow band'
print('CHART_REVISION_FIXTURES_PASSED',flush=True)

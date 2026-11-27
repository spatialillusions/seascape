"""Check coastal sea is accounted for by shallow or explicit >=30m depth bands.

Sample exact OSM sea geometry to detect omitted datum/drying buckets and other
partition gaps. Unknown sea is now transparent, rather than falsely painted white.
"""
import json
import geopandas as gpd
import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import box
from shapely.ops import transform
import chart_ocean


def check_region(paths,bounds,spacing_m=10):
    xy=Transformer.from_crs(4326,3857,always_xy=True).transform
    region=box(*bounds);projected=transform(xy,region)
    sea=chart_ocean.water_geometry(projected.bounds,inland=False)
    blue=[];deep=[]
    for path in paths:
        frame=chart_ocean.read_fgb(str(path),bbox=tuple(bounds))
        frame=frame[(frame.sys=='m') & frame.drval1.notna()].copy()
        frame.geometry=frame.geometry.intersection(region)
        frame=frame[~frame.is_empty].to_crs(3857)
        frame.geometry=shapely.make_valid(frame.geometry.values)
        blue.extend(frame[frame.drval2<=30].geometry)
        deep.extend(frame[frame.drval1>=30].geometry)
    blue=shapely.union_all(blue);deep=shapely.union_all(deep)
    for geom in [sea,blue,deep]:shapely.prepare(geom)
    left,bottom,right,top=projected.bounds
    xs=np.arange(left+spacing_m/2,right,spacing_m)
    ys=np.arange(bottom+spacing_m/2,top,spacing_m)
    white=unknown=water=0;examples=[]
    ll=Transformer.from_crs(3857,4326,always_xy=True).transform
    for y in ys:
        points=shapely.points(np.column_stack((xs,np.full(len(xs),y))))
        wet=shapely.contains(sea,points)
        exposed=wet & ~shapely.covers(blue,points)
        bad=exposed & ~shapely.covers(deep,points)
        water+=int(wet.sum());white+=int((exposed & ~bad).sum());unknown+=int(bad.sum())
        for i in np.flatnonzero(bad)[:max(0,10-len(examples))]:examples.append(list(ll(xs[i],y)))
    return dict(status='passed' if not unknown else 'failed',bounds=list(bounds),
                sample_spacing_projected_m=spacing_m,sea_samples=water,
                white_samples=white,unclassified_sea_samples=unknown,examples=examples)

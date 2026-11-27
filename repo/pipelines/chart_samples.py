"""Choose reproducible browser-check locations from the finished Baltic data."""
import heapq
import json
from pathlib import Path
import sys
import geopandas as gpd
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.warp import transform as project
from shapely.geometry import Point

import chart_ocean


def samples(state, destination, emodnet):
    state=Path(state)
    candidates={'dark-blue':[], 'light-blue':[]}
    to_lonlat=Transformer.from_crs(3857,4326,always_xy=True).transform
    for path in sorted((state/'store/depare').glob('*-t13.fgb')):
        if not path.stat().st_size:continue
        frame=chart_ocean.read_fgb(path,where="sys = 'm' AND drval1 >= 0 AND drval1 < 30").to_crs(3857)
        for row in frame.itertuples():
            key='dark-blue' if row.drval1<5 else 'light-blue'
            for geom in chart_ocean.polygon_parts(row.geometry):
                bucket=candidates[key]
                item=(geom.area, len(bucket), geom, [row.drval1,row.drval2])
                # Only retain the twenty largest candidates per colour.
                bucket.append(item)
                bucket.sort(key=lambda x:x[0],reverse=True)
                del bucket[20:]
    result=[]
    for key,bucket in candidates.items():
        for _,_,geom,band in bucket:
            interior=geom.buffer(-150)
            if interior.is_empty:continue
            point=interior.representative_point()
            lon,lat=to_lonlat(point.x,point.y)
            if not (9.05<lon<30.95 and 53.05<lat<65.95):continue
            water=chart_ocean.water_geometry((point.x-1,point.y-1,point.x+1,point.y+1),inland=False)
            if not water.covers(point):continue
            result.append(dict(label=key,center=[lon,lat],zoom=13,band=band,
                               expected_rgba=[189,225,246,255] if key=='dark-blue' else [221,240,251,255]))
            break
        else:raise RuntimeError('No ocean sample for '+key)
    result += [dict(label='transparent-land',center=[18.0686,59.3293],zoom=13,expected_alpha=0),
               dict(label='white-ocean',center=[20,57.5],zoom=13,expected_rgba=[255,255,255,255]),
               dict(label='transparent-lake',center=[13.3,58.9],zoom=13,expected_alpha=0)]
    with rasterio.open(emodnet) as src:
        a=src.read(1,out_shape=(500,800))
        xs=np.linspace(src.bounds.left,src.bounds.right,800,endpoint=False)+(src.bounds.right-src.bounds.left)/1600
        ys=np.linspace(src.bounds.top,src.bounds.bottom,500,endpoint=False)-(src.bounds.top-src.bounds.bottom)/1000
        allowed=(ys[:,None]>53)&(ys[:,None]<66)&(xs[None,:]>9)&(xs[None,:]<31)&np.isfinite(a)&(a < -550)
        if allowed.any():
            y,x=np.unravel_index(np.argmin(np.where(allowed,a,np.inf)),a.shape)
            lon,lat=float(xs[x]),float(ys[y])
            depth=-float(next(src.sample([(lon,lat)]))[0])
            result.append(dict(label='over-500m',center=[lon,lat],zoom=13,source_depth_m=depth,expected_rgba=[255,255,255,255]))
    Path(destination).write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)


if __name__=='__main__':samples(*sys.argv[1:])

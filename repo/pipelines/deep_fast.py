"""Exact, conservative >500m rejection on the FINAL merged mosaic.

Block maxima are exact, never approximate GDAL statistics. A proof includes all
coarse/native halos, rejects unknown pixels and mapped land, and requires every
value to be strictly below -500m. It therefore cannot hide a 500m contour or a
shallower higher-priority survey. Original mosaics/soundings are not modified.
"""
from pathlib import Path
import json,math,os
import numpy as np
import rasterio
import shapely
from shapely.geometry import box
import geopandas as gpd
import mercantile

def summary(path):
    path=Path(path);stamp=path.stat();cache=path.with_suffix('.deep.json')
    if cache.exists():
        value=json.loads(cache.read_text())
        if value['bytes']==stamp.st_size and value['mtime_ns']==stamp.st_mtime_ns:return value
    blocks=[]
    with rasterio.open(path) as src:
        for _,win in src.block_windows(1):
            a=src.read(1,window=win,masked=True)
            good=~np.ma.getmaskarray(a)&np.isfinite(a.data)
            bounds=rasterio.windows.bounds(win,src.transform)
            blocks.append(dict(bounds=list(bounds),complete=bool(good.all()),
                               maximum=float(a.data[good].max()) if good.any() else None))
        value=dict(bytes=stamp.st_size,mtime_ns=stamp.st_mtime_ns,bounds=list(src.bounds),blocks=blocks)
    temporary=cache.with_suffix('.json.part');temporary.write_text(json.dumps(value));os.replace(temporary,cache)
    return value

def prove(bounds,files,land_path):
    region=box(*bounds)
    limit=20037508.342789244
    if any(abs(v)>limit for v in bounds):return None
    summaries=[summary(p) for p in files]
    # Coverage gaps, nodata, NaNs and uncertain coastlines always take the normal path.
    # Adjacent Mercator tile bounds can differ by a few floating-point ULPs.
    # Snap coordinate arithmetic at one micrometre; native pixel masks/maxima
    # are still tested exactly, so no unknown or shallow pixel is discarded.
    coverage=shapely.union_all([box(*s['bounds']) for s in summaries],grid_size=1e-6)
    if not coverage.covers(shapely.set_precision(region,1e-6)):return None
    maximum=-math.inf;selected=0
    for s in summaries:
        for block in s['blocks']:
            if not box(*block['bounds']).intersects(region):continue
            selected+=1
            if not block['complete'] or block['maximum'] is None or block['maximum']>=-500:return None
            maximum=max(maximum,block['maximum'])
    if not selected:return None
    # The chart's derived datum boundary can create shallow colour beside land,
    # even when a coarse bathymetric grid does not resolve the island itself.
    # Continental polygons can have bounding boxes spanning distant open sea.
    # Inspect every candidate's actual geometry; a bbox hit alone is not land.
    land=gpd.read_file(land_path,bbox=tuple(bounds),columns=[])
    if not land.empty and bool(shapely.intersects(land.geometry.values,region).any()):return None
    return dict(method='exact merged-mosaic block maxima including all halos',
                maximum_elevation_m=maximum,blocks=selected,files=len(files),bounds=list(bounds))

def stem_proof(stem,files):
    import smooth,config,mosaic
    from aggregation_reproject import get_resolution
    z,x,y,child=map(int,stem.split('-'))
    b=mercantile.xy_bounds(x,y,z)
    pad=max(mosaic.window_buffer_3857(stem),
            max(smooth.halo_px()*get_resolution(t.surface) for t in config.depare_tiers(child)))
    return prove((b.left-pad,b.bottom-pad,b.right+pad,b.top+pad),files,os.environ['LANDMASK'])

def emit(stem):
    """One anonymous deep area per tier; no blur, isolines or sounding selection."""
    import config,depare_run
    z,x,y,child=map(int,stem.split('-'))
    b=mercantile.bounds(x,y,z)
    frame=gpd.GeoDataFrame(dict(geometry=[box(*b)],drval1=[500.],drval2=[12000.],
                                sys=['m'],kind=[None],rank=[depare_run.BAND_RANK]),crs=4326)
    Path('store/depare').mkdir(parents=True,exist_ok=True)
    Path('store/contour').mkdir(parents=True,exist_ok=True)
    Path('store/soundings').mkdir(parents=True,exist_ok=True)
    for tier in config.DEPARE_TIER_STARTS:
        frame.to_file(f'store/depare/{stem}-t{tier}.fgb',driver='FlatGeobuf')
        Path(f'store/contour/{stem}-t{tier}.fgb').write_bytes(b'')
    Path(f'store/soundings/{stem}.geojsons').write_bytes(b'')

def land_proof(stem):
    """No overlay water in the owned core: skip even mosaic construction.

    Exact marine land coverage and the selected surveyed-lake mask determine
    the final clip. Halos cannot introduce features into an empty water clip.
    """
    import chart_ocean
    z,x,y,_=map(int,stem.split('-'));bounds=tuple(mercantile.xy_bounds(x,y,z))
    if not chart_ocean.water_geometry(bounds,inland=False).is_empty:return None
    return dict(method='canonical marine land covers core; no selected lake water',bounds=list(bounds))

def emit_empty(stem):
    """No depth overlay features and therefore no stored tile payload over land."""
    import config
    for folder in ['depare','contour','soundings']:Path('store',folder).mkdir(parents=True,exist_ok=True)
    for tier in config.DEPARE_TIER_STARTS:
        for folder in ['depare','contour']:Path(f'store/{folder}/{stem}-t{tier}.fgb').write_bytes(b'')
    Path(f'store/soundings/{stem}.geojsons').write_bytes(b'')

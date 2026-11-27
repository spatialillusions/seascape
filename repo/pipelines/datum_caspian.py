"""GEBCO's documented historical Caspian reference, not current lake level.

GEBCO_08 documentation states the source depths were shifted by 28 m for the
Caspian's lower water level. Subtract a -28 m reference only inside the pinned
Caspian polygon to recover those source depths. Outside the polygon is nodata
(no correction). Never apply this to other surveyed lakes or marine sources.
"""
from pathlib import Path
import argparse,json,os
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import box,Point
from shapely.ops import transform
from pyproj import Transformer
import shapely
import chart_ocean

def build(out):
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    xy=Transformer.from_crs(4326,3857,always_xy=True).transform
    ll=Transformer.from_crs(3857,4326,always_xy=True).transform
    region=transform(xy,box(46,36,55,48))
    land=chart_ocean.mask_geometry(os.environ['LANDMASK'],region.bounds)
    sea=region.difference(land)
    caspian=next(g for g in chart_ocean.polygon_parts(sea) if g.covers(Point(*xy(50,42))))
    step=1/240 # 15 arcseconds, aligned to GEBCO's world grid
    profile=dict(driver='GTiff',width=2160,height=2880,count=1,dtype='float32',crs='EPSG:4326',nodata=-9999,
                 transform=from_origin(46,48,step,step),tiled=True,blockxsize=512,blockysize=512,compress='deflate')
    values=rasterize([(transform(ll,caspian),-28.)],out_shape=(2880,2160),transform=profile['transform'],fill=-9999,dtype='float32')
    with rasterio.open(out,'w',**profile) as dst:dst.write(values,1)
    report=dict(reference_surface_elevation_m=-28,reference='Historical source lake level, not present-day water level',
                operation='normalized_elevation = GEBCO_MSL_elevation - (-28m) inside canonical Caspian only',
                source='https://www.gebco.net/data_and_products/gridded_bathymetry_data/documents/gebco_08.pdf',
                valid_cells=int((values!=-9999).sum()),master='shared frozen OSM coastline')
    out.with_suffix('.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);build(p.parse_args().out)

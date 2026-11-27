from pathlib import Path
import json,sys
import mercantile,shapely
from shapely.geometry import shape,Point
from contour_run import _decode_tile
from portable_env import ROOT
archive=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'validation/world-integration/state/store/bundle/vector.pmtiles'
bounds=mercantile.xy_bounds(mercantile.Tile(100,100,8));checks=[];cache={}
for zoom in [7,8,10,13]:
    tested=0
    for fraction in [.1,.3,.5,.7,.9]:
        y=bounds.bottom+(bounds.top-bounds.bottom)*fraction
        for dx in [-10,0,10]:
            lon,lat=mercantile.lnglat(bounds.right+dx,y);tile=mercantile.tile(lon,lat,zoom)
            key=(tile.z,tile.x,tile.y)
            if key not in cache:
                layers=_decode_tile(str(archive),*key)
                cache[key]=shapely.union_all([shape(f['geometry']) for layer in ['ocean','depare'] for f in layers.get(layer,[])])
            assert cache[key].covers(Point(lon,lat)),(zoom,fraction,dx)
            tested+=1
    checks.append(dict(zoom=zoom,covered_samples=tested))
report=dict(status='passed',checks=checks,scope='Known-ocean fill coverage on and either side of the two-shard seam, including overview transition')
(ROOT/'reports/shard-seam-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

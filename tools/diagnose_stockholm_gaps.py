from pathlib import Path
import json
import geopandas as gpd
import shapely
from shapely.geometry import box
from shapely.ops import transform
from pyproj import Transformer
import rasterio
root=Path('D:/seascape-world/stockholm-depth-test')
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
ll=Transformer.from_crs(3857,4326,always_xy=True).transform
domain=transform(xy,box(18.82,59.18,19.12,59.40))
land=shapely.union_all(gpd.read_file(root/'land.fgb').geometry.values)
frames=[]
for path in (root/'state/store/depare').glob('*-t13.fgb'):
    f=gpd.read_file(path).to_crs(3857);frames.append(f)
known=shapely.union_all([g for f in frames for g in f[(f.sys=='m') & f.drval1.notna() & (f.drval1>=0)].geometry],grid_size=.001)
missing=domain.buffer(-200).difference(land).difference(known)
pieces=sorted(shapely.get_parts(shapely.make_valid(missing)),key=lambda g:g.area,reverse=True)
report=[]
with rasterio.open(root/'state/store/mosaic/tiles/6-35-18-10.tif') as src:
    for part in pieces[:30]:
        p=part.representative_point();coord=(p.x,p.y)
        rows=[]
        for frame in frames:
            selected=frame[frame.intersects(p)]
            rows.extend(selected.drop(columns='geometry').to_dict('records'))
        report.append(dict(area_m2=part.area,centroid_lonlat=ll(*coord),xy=coord,
                           source_value=float(next(src.sample([coord]))[0]),raw_partition_rows=rows))
out=root/'gap-diagnosis.json';out.write_text(json.dumps(report,indent=2,default=str));print(json.dumps(report[:8],indent=2,default=str),flush=True)

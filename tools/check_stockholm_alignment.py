"""Compare actual encoded depth geometry with the nautical reference shoreline."""
from pathlib import Path
import json,subprocess,collections,hashlib
import numpy as np
import geopandas as gpd
import shapely
from shapely.geometry import shape,box
from shapely.ops import transform
from pyproj import Transformer
import rasterio

work=Path('D:/seascape-world/stockholm-depth-test')
reference=Path('D:/nautical-charts/research/stockholm-reference')
depth=work/'state/store/bundle/stockholm-depth-test.pmtiles'
nautical=reference/'stockholm-reference.pmtiles'
assert hashlib.sha256(nautical.read_bytes()).hexdigest()=='955957174308d32c78357b8161ed76f16f0c444ac12adf69fa793a90b5ec8249'
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
bounds=[18.82,59.18,19.12,59.40]
domain=transform(xy,box(*bounds));interior=domain.buffer(-20)
def decoded(path):
    proc=subprocess.Popen(['tippecanoe-decode','-c','-f',str(path)],stdout=subprocess.PIPE,text=True)
    layers=collections.defaultdict(list)
    for line in proc.stdout:
        try:f=json.loads(line.strip().rstrip(','))
        except json.JSONDecodeError:continue
        if f.get('type')!='Feature':continue
        tc=f.get('tippecanoe',{})
        if tc.get('minzoom')!=13 or tc.get('maxzoom')!=13:continue
        geom=transform(xy,shape(f['geometry']))
        if geom.is_empty:continue
        layers[tc['layer']].append(shapely.make_valid(geom).intersection(domain))
    assert proc.wait()==0
    print('DECODED',path.name,{k:len(v) for k,v in layers.items()},flush=True)
    return layers
depth_layers=decoded(depth);nautical_layers=decoded(nautical)
def union(parts):return shapely.union_all(parts,grid_size=0.001)
fills=union(depth_layers['depare']+depth_layers['ocean'])
shore=union(nautical_layers['shoreline']).intersection(interior)
land=union(gpd.read_file(reference/'landmask-3857.geojson').geometry.values)
def samples(geometry,step=10):
    dense=shapely.segmentize(geometry,step)
    return shapely.points(shapely.get_coordinates(dense))
def distances(points,boundary):
    parts=list(shapely.get_parts(boundary))
    tree=shapely.STRtree(parts)
    _,dist=tree.query_nearest(points,return_distance=True,all_matches=False)
    return dist
points=samples(shore)
dist=distances(points,fills.boundary)
grid=40075016.68557849/(2**13*4096);tolerance=2*2**0.5*grid+0.04
bad=np.flatnonzero(dist>tolerance)
raw_parts=[]
for path in (work/'state/store/depare').glob('*-t13.fgb'):
    frame=gpd.read_file(path)
    frame=frame[(frame.sys=='m') & frame.drval1.notna() & (frame.drval1>=0)]
    raw_parts.extend(shapely.make_valid(frame.to_crs(3857).geometry.values))
raw_fills=union(raw_parts).intersection(domain.difference(land))
raw_dist=distances(points,raw_fills.boundary)
overlap=fills.intersection(land).area
contours=union(depth_layers['contours'])
land_violation=contours.intersection(land.buffer(-tolerance)).length
seaward_unknown=interior.difference(land).difference(fills)
source_checks=[]
source=work/'state/store/mosaic/tiles/6-35-18-10.tif'
with rasterio.open(source) as raster:
    for path in sorted((work/'state/store/soundings').glob('*.geojsons')):
        features=[json.loads(line) for line in path.open()]
        if not features:continue
        values=list(raster.sample([xy(*f['geometry']['coordinates']) for f in features]))
        errors=[abs(float(f['properties']['depth_m'])+float(v[0])) for f,v in zip(features,values)]
        source_checks.append(dict(stem=path.stem,points=len(features),max_depth_error_m=max(errors)))
report=dict(status='passed' if not len(bad) and land_violation==0 else 'needs_attention',
            reference_pmtiles_sha256=hashlib.sha256(nautical.read_bytes()).hexdigest(),
            depth_pmtiles_sha256=hashlib.sha256(depth.read_bytes()).hexdigest(),zoom=13,
            tolerance_projected_m=tolerance,shore_samples=len(points),
            max_shore_to_fill_boundary_m=float(dist.max()),p95_shore_to_fill_boundary_m=float(np.quantile(dist,.95)),
            shore_samples_outside_tolerance=len(bad),land_overlap_projected_m2=float(overlap),
            raw_shore_samples_outside_tolerance=int((raw_dist>tolerance).sum()),
            raw_max_shore_to_fill_boundary_m=float(raw_dist.max()),
            encoding_only_bad_samples=int(((dist>tolerance)&(raw_dist<=tolerance)).sum()),
            contours_inside_land_beyond_tolerance_projected_m=float(land_violation),
            unfilled_sea_projected_m2=float(seaward_unknown.area),
            source_sounding_checks=source_checks,
            all_soundings_source_valued=all(c['max_depth_error_m']<1e-4 for c in source_checks),
            bad_sample_xy=shapely.get_coordinates(points[bad[:20]]).tolist())
report['worst_sample_xy']=shapely.get_coordinates(points[[int(np.argmax(dist))]])[0].tolist()
(work/'encoded-alignment.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)

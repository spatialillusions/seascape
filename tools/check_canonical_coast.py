"""Read-only compatibility check of the nautical agent's coastline pilot."""
from pathlib import Path
import hashlib,json
import geopandas as gpd
import shapely
root=Path('D:/nautical-charts/research/coastline-review/canonical-pilot')
manifest=json.loads((root/'manifest.json').read_text())
frames={}
for name,digest in manifest['files_sha256'].items():
    path=root/name
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    frame=gpd.read_file(path)
    assert frame.crs.to_epsg()==3857
    assert frame.geometry.is_valid.all()
    frames[name]=frame
land=shapely.union_all(frames['land-3857.geojson'].geometry.values)
shore=shapely.union_all(frames['shoreline-3857.geojson'].geometry.values)
assert land.boundary.equals(shore)
out=Path('D:/seascape-world/support/coastline-pilot');out.mkdir(parents=True,exist_ok=True)
frames['land-3857.geojson'].to_file(out/'land.fgb',driver='FlatGeobuf')
restored=shapely.union_all(gpd.read_file(out/'land.fgb').geometry.values)
assert restored.equals(land)
report=dict(status='compatible_pilot_only',snapshot=manifest['snapshot'],source_manifest=str(root/'manifest.json'),land_fgb=str(out/'land.fgb'),land_sha256=hashlib.sha256((out/'land.fgb').read_bytes()).hexdigest(),boundary_identity=True,world_ready=False,note='EPSG3857 vector mask can be consumed; global assembly and shared tile generalization remain pending.')
Path('D:/seascape-world/reports/canonical-coast-compatibility.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)

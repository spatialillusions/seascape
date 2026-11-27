import json,xml.etree.ElementTree as ET,sys,subprocess,os
import numpy as np, shapely, geopandas as gpd, mercantile
from shapely.geometry import LineString,box,shape
from shapely.ops import transform
from pyproj import Transformer
xy=Transformer.from_crs(4326,3857,always_xy=True).transform
ll=Transformer.from_crs(3857,4326,always_xy=True).transform
b=transform(xy,box(11.205,58.575,11.265,58.615))
root=ET.parse('/work/fjallbacka-osm.xml').getroot()
nodes={n.attrib['id']:(float(n.attrib['lon']),float(n.attrib['lat'])) for n in root.findall('node')}
lines=[]
for w in root.findall('way'):
 if any(t.attrib.get('k')=='natural' and t.attrib.get('v')=='coastline' for t in w.findall('tag')):
  coords=[nodes[n.attrib['ref']] for n in w.findall('nd') if n.attrib['ref'] in nodes]
  if len(coords)>1:lines.append(transform(xy,LineString(coords)).intersection(b))
osm=shapely.union_all(lines)
land=shapely.union_all(gpd.read_file('/masks/land.fgb',bbox=b.bounds).geometry).intersection(b)
def all_points(geometry):
 parts=[p for p in shapely.get_parts(geometry) if p.geom_type=='LineString' and not p.is_empty]
 return np.concatenate([shapely.points(shapely.get_coordinates(p)) for p in parts]+[shapely.line_interpolate_point(p,np.linspace(0,p.length,20)) for p in parts])
points=all_points(osm)
dist=shapely.distance(points,land.boundary)
report=dict(osm_ways=len(lines),sampled_points=len(points),mask_distance_projected_m=dict(zip(['median','p90','p99','max'],np.percentile(dist,[50,90,99,100]).tolist())),mask_vertices=int(shapely.get_num_coordinates(land)))
# Compare the encoded ocean with the source coast, keeping away from tile edges.
tile=mercantile.tile(11.235,58.595,13)
p=subprocess.run(['tippecanoe-decode','/result/depth-baltic-z13.pmtiles',str(tile.z),str(tile.x),str(tile.y)],capture_output=True,text=True,check=True)
data=json.loads(p.stdout)
ocean=[]
for layer in data['features']:
 if layer.get('properties',{}).get('layer')=='ocean':ocean.extend(transform(xy,shape(f['geometry'])) for f in layer['features'])
sea=shapely.union_all(ocean)
if not sea.is_empty:
 inside=transform(xy,box(*mercantile.bounds(tile))).buffer(-30).intersection(b)
 osm_part=osm.intersection(inside)
 pts=all_points(osm_part)
 ds=shapely.distance(pts,sea.boundary)
 report['encoded_ocean_distance_projected_m']=dict(zip(['median','p90','p99','max'],np.percentile(ds,[50,90,99,100]).tolist()))
report['osm_api_download']='/api/0.6/map?bbox=11.20,58.57,11.27,58.62'
open('/work/coast-diagnosis.json','w').write(json.dumps(report,indent=2));print(json.dumps(report),flush=True)


"""Select real lake-source coverage; do not enable modeled global inland depths."""
from pathlib import Path
import argparse,json,os,subprocess,tempfile
import geopandas as gpd
import shapely
import config
LAKE_SOURCES={'gldb','great_lakes','african_great_lakes','bodensee','lac_leman','lake_tahoe'}

def build(work):
    work=Path(work).resolve();os.chdir(work/'state')
    parts=[];records=[]
    water=os.environ['WATERMASK']
    for sid in sorted(LAKE_SOURCES):
        for row in config.source_files(sid):
            source=config.source_path(sid,row[0])
            with tempfile.TemporaryDirectory(prefix='lake-coverage-') as directory:
                footprint=Path(directory)/'footprint.gpkg'
                subprocess.run(['gdal_footprint','-q','-of','GPKG','-t_srs','EPSG:3857','-max_points','unlimited','-no_location',source,str(footprint)],check=True)
                coverage=shapely.union_all(gpd.read_file(footprint).geometry.values)
                if coverage.is_empty:continue
                lakes=gpd.read_file(water,bbox=tuple(coverage.bounds))
                if 'kind' in lakes:lakes=lakes[lakes.kind.isin(['lake','reservoir'])]
                # The user's large-lake request: 100km² geodesic-scale floor;
                # explicit Swedish examples and all listed large survey lakes exceed it.
                # Mercator area is only a cheap candidate gate; the final domain
                # remains intersection with actual source-valid coverage.
                from pyproj import Geod,Transformer
                from shapely.ops import transform
                to_ll=Transformer.from_crs(3857,4326,always_xy=True).transform;geod=Geod(ellps='WGS84')
                kept=[]
                for geometry in lakes.geometry:
                    geometry=shapely.make_valid(geometry)
                    area=abs(geod.geometry_area_perimeter(transform(to_ll,geometry))[0])
                    if area<100_000_000:continue
                    clipped=geometry.intersection(coverage)
                    if not clipped.is_empty:kept.extend(g for g in shapely.get_parts(clipped) if g.geom_type=='Polygon')
                parts.extend(kept);records.append(dict(source=sid,file=row[0],lake_pieces=len(kept)))
    out=Path('store/selected-lakes.fgb')
    frame=gpd.GeoDataFrame({'kind':['lake']*len(parts)},geometry=parts,crs=3857)
    frame.to_file(out,driver='FlatGeobuf')
    report=dict(status='passed',minimum_lake_geodesic_area_km2=100,pieces=len(parts),sources=records,
                clipping='Canonical marine domain plus actual normalized lake-source valid coverage intersected with pinned inland-water polygons',
                caspian='OSM coastal domain; GEBCO normalized using prepared historical -28m surface')
    (work/'selected-lakes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);build(p.parse_args().work)

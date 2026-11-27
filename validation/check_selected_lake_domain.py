"""Selected lakes supplement, rather than alter, the canonical marine master."""
from pathlib import Path
import os,tempfile,json
import geopandas as gpd
from shapely.geometry import box,Point
import chart_ocean
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    land=root/'land.fgb';selected=root/'selected.fgb'
    gpd.GeoDataFrame(geometry=[box(0,0,100,100)],crs=3857).to_file(land,driver='FlatGeobuf')
    gpd.GeoDataFrame(geometry=[box(20,20,40,40)],crs=3857).to_file(selected,driver='FlatGeobuf')
    os.environ['LANDMASK']=str(land);os.environ.pop('BBOX',None);os.environ.pop('CHART_LAKEMASK',None)
    sea=chart_ocean.water_geometry((-10,-10,110,110),inland=False)
    assert sea.covers(Point(-5,50)) and not sea.covers(Point(30,30))
    os.environ['CHART_LAKEMASK']=str(selected)
    domain=chart_ocean.water_geometry((-10,-10,110,110),inland=False)
    assert domain.covers(Point(30,30))
    assert not domain.covers(Point(70,70)), 'Unselected inland lake/land domain enabled'
    assert domain.difference(sea).equals(box(20,20,40,40))
    assert sea.difference(domain).is_empty, 'Marine master changed'
report=dict(status='passed',selected_lake_included=True,unselected_inland_area_excluded=True,marine_geometry_unchanged=True)
from portable_env import ROOT
(ROOT/'reports/selected-lake-domain-check.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)

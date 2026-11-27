"""Regression checks for the chart profile: real GDAL/GEOS and MVT encoding."""
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

os.environ['CHART_OVERLAY'] = '1'
import geopandas as gpd
import mercantile
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from shapely.geometry import box, Point

import config
import chart_ocean
import contour_run
import depare_run
import landmask
import mosaic
import smooth
import soundings_run


def check():
    low = {-500, -400, -300, -200, -100, -50, -30, -5}
    high = low | {-20, -10, -2, 0}
    for z in range(14):
        assert set(config.contour_levels_at(z)) == (low if z <= 10 else high)
    for native in [8, 9, 10, 13]:
        tiers = config.depare_tiers(native)
        assert all(t.surface <= native for t in tiers), tiers
        assert set(next(t for t in tiers if t.first==11).levels_m) == high
    # A near-collinear extra vertex on one owner must not erase its contour.
    from shapely.geometry import Polygon
    shallow=box(0,0,10,100)
    deep=Polygon([(10,0),(20,0),(20,100),(10,100),(10.00001,99.5)])
    split=gpd.GeoDataFrame({'geometry':[shallow,deep],'drval1':[0.,2.],'drval2':[2.,5.]},crs=3857)
    recovered=contour_run._level_lines(split,[2,5])
    assert abs(recovered[2].length-100)<1e-6
    separated=split.copy();separated.geometry=[shallow,box(10.01,0,20.01,100)]
    assert not contour_run._level_lines(separated,[2,5]), 'Real gaps must not create a contour'
    junction=gpd.GeoDataFrame({'geometry':[shallow,box(10,50,20,100),box(10,0,20,50)],
        'drval1':[0.,2.,5.],'drval2':[2.,5.,10.]},crs=3857)
    recovered=contour_run._level_lines(junction,[2,5])
    assert abs(recovered[2].length-100)<1e-6
    assert abs(recovered[5].length-60)<1e-6
    # A local mask can combine wet cells with completely dry cells.
    donut=box(0,0,16,16).difference(box(4,4,12,12))
    crossing=box(3.5,3.5,5.5,5.5)
    clipped=chart_ocean.clip_geometry(crossing,chart_ocean.OceanClip(donut))
    assert clipped.symmetric_difference(crossing.intersection(donut)).area < 1e-12
    # The precision-retry path must accept make_valid's polygon-plus-line
    # result. This mixed-dimension repair stopped the Baltic shallow encoder.
    from shapely.geometry.base import BaseGeometry
    from shapely.errors import GEOSException
    spiked=Polygon([(0,0),(4,0),(4,4),(2,4),(2,6),(2,4),(0,4),(0,0)])
    mask=box(1,-1,5,5)
    with patch.object(BaseGeometry,'intersection',side_effect=GEOSException('precision retry fixture')):
        repaired_clip=chart_ocean.clip_geometry(spiked,mask)
    assert repaired_clip.geom_type in ('Polygon','MultiPolygon')
    assert abs(repaired_clip.area-12)<1e-12
    with tempfile.TemporaryDirectory(prefix='chart-check-') as folder:
        root = Path(folder)
        tile = mercantile.tile(20, 58, 8)
        bounds = mercantile.xy_bounds(tile)
        l, b, r, t = bounds
        w, h = r-l, t-b
        island = box(l+w*.4, b+h*.4, l+w*.6, b+h*.6)
        lake = box(l+w*.47, b+h*.47, l+w*.53, b+h*.53)
        land = root/'land.fgb'; water = root/'water.fgb'
        gpd.GeoDataFrame({'geometry':[island]}, crs=3857).to_file(land, driver='FlatGeobuf')
        gpd.GeoDataFrame({'kind':['lake'], 'geometry':[lake]}, crs=3857).to_file(water, driver='FlatGeobuf')
        with patch.dict(os.environ, LANDMASK=str(land), WATERMASK=str(water)):
            wet = chart_ocean.water_geometry(bounds)
            assert not wet.covers(Point(l+w*.42, b+h*.42)), 'Island must remain transparent'
            assert wet.covers(lake.centroid), 'Mapped lake must remain water'
            assert wet.covers(Point(l+w*.1, b+h*.1)), 'Open water must be filled'
            import shapely
            shapely.prepare(wet)
            indexed_sea=chart_ocean.OceanClip(wet)
            for x0,x1,y0,y1 in [(0.2,.5,.3,.7),(.45,.55,.45,.55),(.1,.9,.1,.9),(.39,.41,.45,.47),(.468,.472,.49,.51)]:
                geometry=box(l+w*x0,b+h*y0,l+w*x1,b+h*y1)
                expected=geometry.intersection(wet)
                clipped=chart_ocean.clip_geometry(geometry,wet)
                assert clipped.symmetric_difference(expected).area < 1e-6
                indexed_clip=chart_ocean.clip_geometry(geometry,indexed_sea)
                assert indexed_clip.symmetric_difference(expected).area < 1e-6, (geometry.bounds,indexed_clip.symmetric_difference(expected).area,expected.area)
            from shapely.geometry import MultiLineString
            multipart=MultiLineString([[(l+w*.2,b+h*.5),(l+w*.8,b+h*.5)],
                                       [(l+w*.5,b+h*.2),(l+w*.5,b+h*.8)]])
            expected=multipart.intersection(wet)
            clipped=chart_ocean.clip_geometry(multipart,indexed_sea)
            assert clipped.symmetric_difference(expected).length < 1e-6
            transform = from_bounds(*bounds,128,128)
            profile = dict(driver='GTiff',width=128,height=128,count=1,dtype='float32',
                           crs=3857,transform=transform,nodata=-9999)
            raw = np.full((128,128),-3.94,'float32')
            raw[:64,64:] = -500
            raw[64:,:64] = -500.01
            raw[64:,64:] = -700

            def materialize(stem, target):
                with rasterio.open(target,'w',**profile) as f:f.write(raw,1)
            with patch.object(mosaic,'window_dem',materialize), patch.object(landmask,'cut_to_land',lambda *a,**kw:None):
                source = str(root/'source.tif')
                smooth.prepare_window('8-0-0-13',source,source_only=True)
                with rasterio.open(source) as f:assert np.array_equal(f.read(1),raw)
            with patch.object(soundings_run,'SOUND_REPAIR',False):
                result = soundings_run._sound_dem(source,tile,8,13,str(root),'source-values')
            assert result
            points = [json.loads(line) for line in Path(result[0]).read_text().splitlines()]
            values = [p['properties']['depth_m'] for p in points]
            assert any(abs(d-3.94)<1e-6 for d in values), values
            assert all(d<=500 for d in values), values
            with rasterio.open(source,'w',**profile) as f:f.write(np.full_like(raw,-500),1)
            with patch.object(soundings_run,'SOUND_REPAIR',False):
                boundary = soundings_run._sound_dem(source,tile,8,13,str(root),'exact-500')
            assert boundary and any(json.loads(v)['properties']['depth_m']==500 for v in Path(boundary[0]).read_text().splitlines())
            assert all(set(p['properties']) <= {'depth_m','prime'} for p in points)
            # A continuous synthetic slope exercises every requested level, including
            # exactly 500m, without making 500m an artificial edge of the input DEM.
            gradient = np.tile(np.linspace(-650, -0.1,128,dtype='float32'),(128,1))
            dem = root/'gradient.tif'
            with rasterio.open(dem,'w',**profile) as f:f.write(gradient,1)
            part = root/'partition';part.mkdir()
            shared = {}
            result = depare_run._depare_dem(str(dem),tile,13,str(part),'chart-regression',
                       levels_m=sorted(high),levels_ft=[],tol_z=13,carry=shared)
            assert result
            assert len(shared['chart_partitions']) == 1
            raw_path = next(iter(shared['chart_partitions'].values()))
            raw_mtime = Path(raw_path).stat().st_mtime_ns
            second = root/'partition-second';second.mkdir()
            again = depare_run._depare_dem(str(dem),tile,13,str(second),'chart-cache',
                       levels_m=sorted(high),levels_ft=[],tol_z=11,carry=shared)
            assert again and len(shared['chart_partitions']) == 1
            assert Path(raw_path).stat().st_mtime_ns == raw_mtime, 'Raw partitions must be reused'

            bands = gpd.read_file(result[0]).to_crs(3857)
            bands = bands[bands['sys']=='m']
            lines = contour_run._level_lines(bands, sorted(-d for d in high if d<0))
            assert set(lines) == {-d for d in high if d<0}, lines.keys()
            # A real tiler run checks export filtering and exact shoreline clipping.
            seq = root/'areas.geojsons'
            contour_run._fgb_to_seq([result[0]],('drval1','drval2','sys','rank'),lambda p:4,
                  str(seq),'depare',str,0,13)
            areas = [json.loads(v) for v in seq.read_text().splitlines()]
            assert areas and all(0<=p['properties']['drval1']<p['properties']['drval2']<=30 for p in areas)
            ocean = root/'ocean.geojsons'
            chart_ocean.write_depth_seq([result[0]],str(ocean),4,13)
            assert all(p.get('id') is None and not p['properties'] for p in map(json.loads,ocean.read_text().splitlines()))
            from shapely.geometry import shape
            from shapely.ops import transform as transform_geometry
            from pyproj import Transformer
            ocean_shapes=[shape(json.loads(v)['geometry']) for v in ocean.read_text().splitlines()]
            lake_lonlat=transform_geometry(Transformer.from_crs(3857,4326,always_xy=True).transform,lake.centroid)
            assert all(not g.covers(lake_lonlat) for g in ocean_shapes), 'White fill must not cover inland lakes'
            to_lonlat=Transformer.from_crs(3857,4326,always_xy=True)
            deep_point=Point(*to_lonlat.transform(l+w*.1,b+h*.1))
            shallow_point=Point(*to_lonlat.transform(l+w*.99,b+h*.1))
            assert any(g.covers(deep_point) for g in ocean_shapes), 'Known deep water must be white'
            assert all(not g.covers(shallow_point) for g in ocean_shapes), 'Shallow water must never be white'
            lake_polygon=transform_geometry(Transformer.from_crs(3857,4326,always_xy=True).transform,lake)
            inland_fgb=root/'inland.fgb'
            gpd.GeoDataFrame({'geometry':[lake_polygon],'drval1':[0.0],'drval2':[5.0]},crs=4326).to_file(inland_fgb,driver='FlatGeobuf')
            inland_seq=root/'inland.geojsons'
            contour_run._fgb_to_seq([str(inland_fgb)],('drval1','drval2'),lambda p:4,
                str(inland_seq),'depare',str,0,13)
            assert not inland_seq.read_text().strip(), 'Inland depth bands must not cover the land map'
            source_seq=root/f'{tile.z}-{tile.x}-{tile.y}-13.geojsons'
            open_point=transform_geometry(Transformer.from_crs(3857,4326,always_xy=True).transform,Point(l+w*.1,b+h*.1))
            source_seq.write_text('\n'.join(json.dumps({'type':'Feature','properties':{'depth_m':3.94},
                'geometry':{'type':'Point','coordinates':[p.x,p.y]}}) for p in [lake_lonlat,open_point])+'\n')
            sea_seq=root/'sea-soundings.geojsons'
            _,sea_ids=contour_run._soundings_to_seq([str(source_seq)],str(sea_seq),0)
            assert len(sea_ids)==1, 'Only sea soundings should be exported'
            import subprocess
            archive = root/'fixture.pmtiles'
            # Exercise the archive validator against real zoom-tagged MVT,
            # including the low/high contour ladder boundary and 500m sounding.
            contour_seq = root/'contours.geojsons'
            west,south,east,north = mercantile.bounds(tile)
            line = {'type':'LineString','coordinates':[[west+(east-west)*.1,south+(north-south)*.1],
                                                       [west+(east-west)*.2,south+(north-south)*.2]]}
            contour_seq.write_text('\n'.join(json.dumps({'type':'Feature','properties':{'depth_abs_m':d},
                'tippecanoe':tc,'geometry':line}) for d,tc in [(5,{'minzoom':8,'maxzoom':10}),
                                                            (2,{'minzoom':11})])+'\n')
            sounding_seq = root/'soundings.geojsons'
            sounding_seq.write_text(json.dumps({'type':'Feature','properties':{'depth_m':500},
                'tippecanoe':{'minzoom':13},'geometry':{'type':'Point',
                    'coordinates':[west+(east-west)*.1,south+(north-south)*.1]}})+'\n')
            contour_run._tippecanoe_run([('ocean',str(ocean)),('depare',str(seq)),
                ('contours',str(contour_seq)),('soundings',str(sounding_seq))],8,13,str(archive),True)
            subprocess.run(['pmtiles','verify',str(archive)],check=True)
            import chart_validate
            report = chart_validate.validate(str(archive),str(root/'validation.json'))
            assert report['contour_levels_by_zoom']['8'] == [5]
            assert report['contour_levels_by_zoom']['11'] == [2]
            assert report['feature_instances']['soundings'] > 0
            if os.environ.get('CHART_FIXTURE_OUT'):
                import shutil
                shutil.copyfile(archive,os.environ['CHART_FIXTURE_OUT'])
    print('CHART_PROFILE_CHECK_PASSED',flush=True)


if __name__=='__main__':
    check()

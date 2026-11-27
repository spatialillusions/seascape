from pathlib import Path
import json,os,tempfile
from portable_env import ROOT
import geopandas as gpd,numpy as np,rasterio,mercantile
from shapely.geometry import box
from rasterio.transform import from_bounds
import world_build,mosaic,smooth,depare_run,contour_run,soundings_run
checks=[];original_cwd=Path.cwd()
def forbidden(*a,**kw):raise AssertionError('Normal depth processing was called on a proven shortcut')
smooth.prepare_window=forbidden;depare_run.tile=forbidden;contour_run.tile=forbidden;soundings_run.tile=forbidden
with tempfile.TemporaryDirectory(prefix='skip-worker-') as directory:
    base=Path(directory)
    for mode in ['land','deep']:
        work=base/mode;local=work/'scratch/state';local.mkdir(parents=True)
        state=work/'state/store/aggregation';state.mkdir(parents=True)
        stems=[f'8-{x}-{y}-8' for x in range(99,102) for y in range(99,102)]
        (state/'covering.txt').write_text('\n'.join(stems)+'\n')
        for stem in stems:(state/f'{stem}-aggregation.csv').write_text('source,filename,maxzoom\nfixture,not-needed.tif,8\n')
        land=work/'land.fgb';bounds=mercantile.xy_bounds(100,100,8)
        gpd.GeoDataFrame(geometry=[box(*bounds).buffer(1000)] if mode=='land' else [],crs=3857).to_file(land,driver='FlatGeobuf')
        os.environ['LANDMASK']=str(land);os.environ.pop('CHART_LAKEMASK',None);os.environ.pop('BBOX',None)
        (work/'plan.json').write_text(json.dumps(dict(fingerprint='skip-worker-fixture',cells={'8-100-100':dict(core=['8-100-100-8'],mosaics=stems)})))
        calls=[]
        def make_mosaic(csvpath):
            if mode=='land':raise AssertionError('Land-only shard built a mosaic')
            stem=Path(csvpath).name.replace('-aggregation.csv','');z,x,y,_=map(int,stem.split('-'));b=mercantile.xy_bounds(x,y,z)
            target=Path(mosaic.tile_artifact(stem));target.parent.mkdir(parents=True,exist_ok=True)
            with rasterio.open(target,'w',driver='GTiff',width=32,height=32,count=1,dtype='float32',crs=3857,nodata=-9999,transform=from_bounds(*b,32,32),tiled=True,blockxsize=16,blockysize=16) as dst:dst.write(np.full((32,32),-800,dtype='float32'),1)
            calls.append(stem)
        mosaic.tile=make_mosaic
        os.chdir(local)
        world_build.worker(work,'8-100-100')
        receipt=json.loads((work/'completed/8-100-100.json').read_text());assert world_build.completed(work,'8-100-100',{'fingerprint':'skip-worker-fixture'})
        archive=work/'state/store/bundle/vector-cell-8-100-100.pmtiles'
        if mode=='land':
            assert not calls and archive.stat().st_size==0 and receipt['empty_land_paths'];checks.append('land_worker_skips_mosaic_blur_contours_soundings_and_stores_no_payload')
        else:
            assert calls and receipt['deep_fast_paths']
            layers=contour_run._decode_tile(str(archive),13,3210,3210)
            assert layers.get('ocean') and not any(layers.get(k) for k in ['depare','contours','soundings'])
            assert all(not feature.get('properties') for feature in layers['ocean'])
            checks.append('deep_worker_skips_blur_contours_soundings_and_encodes_anonymous_white_only')
        os.chdir(original_cwd)
report=dict(status='passed',checks=checks)
(ROOT/'reports/skip-worker-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

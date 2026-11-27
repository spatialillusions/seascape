"""Offline prerequisites, archive inventory and private-runtime checks."""
from pathlib import Path
import argparse,hashlib,json,os,platform,shutil,sqlite3,subprocess,sys
from portable_env import ROOT,environment

def check(work,full=False):
    print('PREFLIGHT_STAGE scientific runtime imports',flush=True)
    import psutil,rasterio,shapely,scipy,pyogrio,numpy,offline_archive
    errors=[];checks={}
    def require(condition,message):
        if not condition:errors.append(message)
    require(os.name=='nt' and platform.machine().lower() in ['amd64','x86_64'],'Requires Windows x64')
    require(' ' not in str(ROOT) and ' ' not in str(work),'Kit and WorkDir must not contain spaces')
    require(psutil.virtual_memory().total>=16*1024**3,'At least 16GiB RAM required; target is128GB')
    require(shutil.disk_usage(work).free>=64*1024**3,'At least64GiB free reserve required')
    for command in ['gdalinfo','gdal_translate','gdalwarp','gdalbuildvrt','gdal_rasterize','gdal_footprint','ogr2ogr','tippecanoe','tippecanoe-decode','bash']:
        path=shutil.which(command);checks[command]=path
        require(path is not None and Path(path).resolve().is_relative_to(ROOT/'runtime'),'Missing private tool: '+command)
    print('PREFLIGHT_STAGE standalone GDAL formats',flush=True)
    result=subprocess.run(['gdalinfo','--formats'],capture_output=True,text=True,check=True)
    for driver in ['GTiff','netCDF','HDF5','BAG','S102']:
        require(driver in result.stdout,'Missing GDAL format '+driver)
    conversion=json.loads((ROOT/'support/coastline/conversion.json').read_text())
    coast=ROOT/'support/coastline/land.fgb'
    require(coast.is_file(),'Missing canonical coastline')
    if full and coast.is_file():
        print('PREFLIGHT_STAGE canonical coast checksum',coast,flush=True)
        h=hashlib.sha256()
        with coast.open('rb') as stream:
            for chunk in iter(lambda:stream.read(8*1024**2),b''):h.update(chunk)
        require(h.hexdigest()==conversion['sha256'],'Canonical coastline checksum mismatch')
    require(conversion.get('every_feature_wkb_identical') is True,'Unvalidated coastline derivative')
    print('PREFLIGHT_STAGE datum surfaces',flush=True)
    for name in ['navd88_chart','ign69_zh','dgm_w_lowwater','gebco_caspian']:
        path=ROOT/'support/datum'/f'{name}.tif'
        try:
            with rasterio.open(path) as src:
                require(src.count==1 and src.crs is not None,'Invalid datum raster '+name)
        except Exception as error:errors.append(f'Missing/unreadable datum surface {name}: {error}')
    water=ROOT/'support/masks/water.fgb';require(water.is_file(),'Missing pinned inland-water polygons')
    print('PREFLIGHT_STAGE raw archive index',offline_archive.root(),flush=True)
    inventory=offline_archive.records();total=0
    for (sid,key),(url,path,size) in inventory.items():
        try:actual=path.stat().st_size
        except OSError:actual=-1
        require(actual==size,f'Missing/wrong-sized raw asset {sid}/{key}')
        total+=size
        require((ROOT/'repo/sources'/sid/'metadata.json').exists(),'Missing source recipe '+sid)
    print('PREFLIGHT_STAGE archive assets checked',len(inventory),flush=True)
    required=['world_build.py','prepare_selected_lakes.py','package_world.py']
    for name in required:require((ROOT/'tools'/name).exists(),'Missing build component '+name)
    for path in [ROOT/'source-archive/baltic-tools/assets/Noto-Sans-Regular-0-255.pbf',ROOT/'repo/style/chart-overlay.json']:
        require(path.is_file(),'Missing bundle resource '+str(path))
    # The guard blocks the connection before any network packet is sent.
    import socket
    try:
        with socket.socket() as s:s.connect(('192.0.2.1',443))
        errors.append('Python network guard is disabled')
    except PermissionError:checks['network_guard']='passed'
    except OSError as error:errors.append('Unexpected network-guard result: '+str(error))
    report=dict(status='passed' if not errors else 'failed',errors=errors,checks=checks,
                kit_root=str(ROOT),work_directory=str(work),python_executable=sys.executable,
                archive_root=str(offline_archive.root()),
                python=sys.version,cores=os.cpu_count(),physical_memory_gb=round(psutil.virtual_memory().total/1024**3,1),
                free_disk_gb=round(shutil.disk_usage(work).free/1024**3,1),raw_assets=len(inventory),raw_bytes=total,
                archive_sources=len({sid for sid,key in inventory}),full_coast_checksum=full,network_required=False)
    (work/'preflight.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
    return not errors

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,default=ROOT/'work');p.add_argument('--full',action='store_true');args=p.parse_args()
    env=environment(args.work)
    if os.environ.get('SEASCAPE_PORTABLE')!='1':raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),str(Path(__file__).resolve()),*sys.argv[1:]],env=env).returncode)
    raise SystemExit(0 if check(args.work.resolve(),args.full) else 1)

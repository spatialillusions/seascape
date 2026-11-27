"""Real second-volume copy, no original-drive execution dependencies."""
from pathlib import Path
import datetime,hashlib,json,os,shutil,sqlite3,subprocess,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from portable_env import ROOT
stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(os.environ['SEASCAPE_RELOCATION_TEST_ROOT'])
kit=base/'seascape-world';archive=base/'seascape-data'
if '--resume' in sys.argv:
    assert base.name.startswith('seascape-relocation-test-') and (archive/'manifest.sqlite').exists()
    print('RELOCATION_REUSE',kit,flush=True)
else:
    assert not kit.exists(),'Use a fresh isolated relocation test directory'
    kit.mkdir(parents=True);print('RELOCATION_COPY',kit,flush=True)
    for folder in ['runtime','tools','repo/pipelines','repo/sources','repo/style','support/datum']:
        shutil.copytree(ROOT/folder,kit/folder,ignore=shutil.ignore_patterns('__pycache__'))
    for p in ROOT.glob('*.ps1'):shutil.copy2(p,kit/p.name)
    for name in ['repo/LICENSE','reports/runtime-versions.json','reports/tippecanoe-build.json','reports/water-domain-policy.json','support/coastline/conversion.json','support/coastline/land.fgb','source-archive/baltic-tools/assets/Noto-Sans-Regular-0-255.pbf','source-archive/baltic-tools/assets/Noto-Sans-OFL.txt']:
        target=kit/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,target)
import rasterio,numpy as np,geopandas as gpd
from rasterio.transform import from_origin
if '--resume' not in sys.argv:
    water=kit/'support/masks/water.fgb';water.parent.mkdir(parents=True,exist_ok=True)
    from shapely.geometry import box
    gpd.GeoDataFrame({'kind':['physical']},geometry=[box(0,0,1,1)],crs=3857).to_file(water,driver='FlatGeobuf')
    raw=archive/'raw/fixture/small.tif';raw.parent.mkdir(parents=True)
    with rasterio.open(raw,'w',driver='GTiff',width=16,height=16,count=1,dtype='float32',crs=4326,transform=from_origin(-40,37,.01,.01),nodata=-9999) as dst:dst.write(np.full((16,16),-100,dtype='float32'),1)
    with sqlite3.connect(archive/'manifest.sqlite') as db:
        db.execute('CREATE TABLE assets(source TEXT,url TEXT,path TEXT,bytes INTEGER,status TEXT)')
        db.execute('INSERT INTO assets VALUES(?,?,?,?,?)',('fixture','https://fixture.invalid/small.tif','Z:/seascape-data/raw/fixture/small.tif',raw.stat().st_size,'complete'))
    metadata=kit/'repo/sources/fixture/metadata.json';metadata.parent.mkdir(parents=True);metadata.write_text(json.dumps(dict(name='Relocation fixture',license='CC0',land_clamp=False,max_zoom=8)))
env=os.environ.copy()
for key in list(env):
    if key.startswith(('SEASCAPE_','GDAL_','PROJ_')) or key in ['SOURCES_DIR','LANDMASK','WATERMASK','LANDRASTER','PYTHONPATH']:env.pop(key)
env['PATH']=str(Path(os.environ['SystemRoot'])/'System32')
ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
def run_ps(script,*args,expect=0):
    command=[str(ps),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(kit/script),*map(str,args)]
    with (base/'relocation-console.log').open('a',encoding='utf-8') as log:
        result=subprocess.run(command,cwd=base,env=env,stdout=log,stderr=subprocess.STDOUT)
    assert (result.returncode==0)==(expect==0),(script,result.returncode,base/'relocation-console.log')
    return result.returncode
checks=[]
# Failure before Python: the PowerShell transcript must still exist.
exe=kit/'runtime/python/python.exe';disabled=exe.with_suffix('.exe.disabled');exe.rename(disabled)
try:
    run_ps('Start-World.ps1','-DiagnoseOnly',expect=1)
    assert 'Bundled Python is missing' in (kit/'work/logs/startup-powershell.log').read_text(encoding='utf-8-sig')
    checks.append('missing_python_logged_before_python')
finally:disabled.rename(exe)
# Genuine preflight rejection must have a saved traceback and nonzero exit.
font=kit/'source-archive/baltic-tools/assets/Noto-Sans-Regular-0-255.pbf';disabled=font.with_suffix('.disabled');font.rename(disabled)
try:
    run_ps('Start-World.ps1','-DiagnoseOnly',expect=1)
    error=json.loads((kit/'work/logs/startup-error.json').read_text());assert error['phase']=='preflight'
    assert json.loads((kit/'work/preflight.json').read_text())['status']=='failed'
    checks.append('preflight_failure_logged')
finally:disabled.rename(font)
# Emulate an immediate child/native exit without adding test hooks to production.
controller=kit/'tools/world_build.py';original=controller.read_bytes();controller.write_text('import os\nos._exit(23)\n')
try:
    run_ps('Start-World.ps1',expect=1)
    error=json.loads((kit/'work/logs/startup-error.json').read_text());assert '0x00000017' in error['error']
    checks.append('dead_controller_not_reported_as_started')
finally:controller.write_bytes(original)
run_ps('Check-Environment.ps1')
assert json.loads((kit/'work/status.json').read_text())['phase']=='diagnostics_passed'
checks.append('default_workdir_and_diagnostics_only')
# Execute the full existing two-shard test entirely from the relocated runtime.
with (base/'integration-console.log').open('w') as log:
    result=subprocess.run([str(exe),'-u',str(kit/'tools/test_world_integration.py')],cwd=base,env=env,stdout=log,stderr=subprocess.STDOUT)
assert result.returncode==0,base/'integration-console.log'
report=json.loads((kit/'reports/world-integration.json').read_text());assert report['status']=='passed'
checks.append('relocated_two_shard_powershell_stop_resume_and_package')
work=kit/'validation/world-integration'
paths=json.loads((work/'logs/resolved-paths.json').read_text())
for value in [paths['root'],paths['work'],paths['python'],paths['raw_archive']]:assert Path(value).is_relative_to(base),value
assert all(Path(v).is_relative_to(kit/'runtime') for k,v in json.loads((work/'preflight.json').read_text())['checks'].items() if k!='network_guard')
checks.append('resolved_execution_paths_on_relocated_volume')
run_ps('Collect-Diagnostics.ps1','-WorkDir',work)
import zipfile
zip_path=sorted((work/'diagnostics').glob('*.zip'))[-1]
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    names=z.namelist();assert any('launcher.log' in n for n in names) and any('controller.log' in n for n in names)
    assert not any(n.endswith(('.tif','.pmtiles','.mapbundle')) for n in names)
checks.append('diagnostic_zip_readable_no_raw_data')
result=dict(status='passed',kit=str(kit),original_root=str(ROOT),checks=checks,
            scope='Second-volume relocated fixture, real portable runtime and canonical marine coast; one test archive asset and empty inland mask; not a planet data run')
(ROOT/'reports/relocated-startup-tests.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

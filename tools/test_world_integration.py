"""Bounded two-shard ocean fixture through the real native coordinator."""
from pathlib import Path
import json,os,subprocess,sys,time
from portable_env import ROOT,environment
work=ROOT/'validation/world-integration'
sources=ROOT/'validation/fixture-sources'
os.environ['SEASCAPE_SOURCES_DIR']=sources.as_posix()
env=environment(work)
python=ROOT/'runtime/python/python.exe'
if '--worker' not in sys.argv:
    if (work/'plan.json').exists():
        import psutil,datetime
        pidfile=work/'controller-pid.json'
        if pidfile.exists():
            try:
                proc=psutil.Process(json.loads(pidfile.read_text())['pid'])
                if 'world_build.py' in ' '.join(proc.cmdline()):raise RuntimeError('Fixture is already running')
            except psutil.NoSuchProcess:pass
        # Preserve previous evidence. Never touch a production work directory.
        work.rename(work.with_name('world-integration-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')))
        env=environment(work)
    raise SystemExit(subprocess.run([str(python),'-u',__file__,'--worker'],env=env).returncode)
import numpy as np,rasterio,mercantile
from rasterio.transform import from_bounds
import world_build
os.chdir(work/'state')
sources.joinpath('fixture').mkdir(parents=True,exist_ok=True)
(sources/'fixture/metadata.json').write_text(json.dumps(dict(name='Synthetic test depths',license='CC0',land_clamp=False,max_zoom=8)))
folder=Path('store/source/fixture');folder.mkdir(parents=True,exist_ok=True)
left,bottom,_,top=mercantile.xy_bounds(mercantile.Tile(100,100,8))
right=mercantile.xy_bounds(mercantile.Tile(101,100,8)).right
x=np.linspace(0,1,1024)[None,:];y=np.linspace(0,1,512)[:,None]
depth=-(1+620*x+20*np.sin(y*16)*np.sin(x*18)).astype('float32')
source=folder/'fixture.tif'
with rasterio.open(source,'w',driver='GTiff',width=1024,height=512,count=1,dtype='float32',crs='EPSG:3857',transform=from_bounds(left,bottom,right,top,1024,512),nodata=-9999,tiled=True,compress='DEFLATE') as dst:dst.write(depth,1)
cat={'type':'Feature','id':'fixture','properties':{'seascape:files':[['fixture.tif',left,bottom,right,top,1024,512]],'seascape:land_clamp':False,'seascape:max_zoom':8,'seascape:priority':1}}
(folder/'catalog.json').write_text(json.dumps(cat))
agg=Path('store/aggregation');agg.mkdir(parents=True,exist_ok=True)
stems=['8-100-100-8','8-101-100-8']
(agg/'covering.txt').write_text('\n'.join(stems)+'\n')
for stem in stems:(agg/f'{stem}-aggregation.csv').write_text('source,filename,maxzoom\nfixture,fixture.tif,8\n')
world_build.atomic(work/'plan.json',world_build.plan(work))
command=[str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'Start-World.ps1'),'-WorkDir',str(work),'-Cores','4','-MemoryGB','24','-Foreground']
log=(work/'integration.log').open('a')
process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT)
duplicate_checked=False
deadline=time.monotonic()+1800
while process.poll() is None:
    if not duplicate_checked and (work/'controller-pid.json').exists():
        duplicate=subprocess.run(command,env=env,capture_output=True,text=True)
        assert duplicate.returncode!=0 and 'already running' in (duplicate.stdout+duplicate.stderr),'Duplicate-start guard failed'
        duplicate_checked=True
    if list((work/'completed').glob('*.json')):
        (work/'STOP').write_text('Integration stop/resume test');break
    if time.monotonic()>deadline:process.terminate();raise RuntimeError('Fixture deadline exceeded')
    time.sleep(1)
code=process.wait();log.flush()
assert (work/'STOP').exists(),f'Build failed before stop test: {code}; see integration.log'
before={p.name:p.read_bytes() for p in (work/'completed').glob('*.json')}
assert before
result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT);log.flush()
assert result.returncode==0,'Resume failed; see integration.log'
assert all((work/'completed'/name).read_bytes()==value for name,value in before.items()),'Resume rebuilt completed shard'
assert not source.exists(),'Last-consumer source cache was not retired'
assert json.loads((work/'status.json').read_text())['phase']=='complete'
import zipfile
with zipfile.ZipFile(work/'output/world-depth.mapbundle') as bundle:
    assert bundle.testzip() is None
    style=json.loads(bundle.read('styles/depth.json'))
    assert not any(layer['type']=='background' for layer in style['layers'])
    assert all(item.compress_type==zipfile.ZIP_STORED for item in bundle.infolist())
world_build.atomic(ROOT/'reports/world-integration.json',dict(status='passed',fingerprint=world_build.fingerprint(),shards=2,powershell_launcher=True,duplicate_start_rejected=duplicate_checked,stop_resume=True,completed_shards_reused=len(before),source_cache_retired=True,zip_store_crc_passed=True,work=str(work)))
print('WORLD_INTEGRATION_PASSED',flush=True)

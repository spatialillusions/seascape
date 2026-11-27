"""Resumeable local-only raw archive -> Seascape raster mosaic -> one sparse PMTiles."""
import datetime,json,os,shutil,subprocess,sys,time,hashlib,threading
from pathlib import Path
ROOT=Path('E:/seascape-build')
REPO=Path('E:/seascape')
STATE=ROOT/'state'
IMAGE='ghcr.io/openwatersio/seascape:deps-49e3a912b00a63ae079b0f52b145910f7a54e17f6f307efaa7377bca564f47f6'
SCRATCH=Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20/work/world-scratch')
STATUS=ROOT/'build-status.json'
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def status(phase,**details):
    result={'updated_utc':stamp(),'phase':phase,'target':str(STATE/'store/bundle/planet.pmtiles'),
            'max_stored_zoom':12,'coarse_base_zoom':8,'image':IMAGE,**details}
    tmp=ROOT/'build-status.tmp';tmp.write_text(json.dumps(result,indent=2));os.replace(tmp,STATUS)
    print(stamp(),phase,json.dumps(details),flush=True)
def command(args,timeout=None,**kw):
    return subprocess.run(args,timeout=timeout,check=True,creationflags=subprocess.CREATE_NO_WINDOW,**kw)
def check_space():
    for path,reserve in [(ROOT,100*1024**3),(SCRATCH,30*1024**3)]:
        if shutil.disk_usage(path).free<reserve:raise RuntimeError(f'Free-space reserve reached on {path.drive}')
def container_args(name=None):
    a=['docker','run','--rm','--init']
    if name:a+=['--name',name]
    a+=['--mount',f'type=bind,source={REPO},target=/app,readonly',
        '--mount',f'type=bind,source={STATE},target=/state',
        '--mount',f'type=bind,source={SCRATCH},target=/scratch',
        '--workdir','/state']
    env={'MAX_CHILD_Z':'12','PLANET_MAX_ZOOM':'12','MACROTILE_Z':'8','NUM_OVERVIEWS':'4',
         'VERTICAL_MAX_STEP':'1','LOCAL_ARCHIVE_ONLY':'1','SOURCES_DIR':'/app/sources',
         'GDAL_NUM_THREADS':'2','GDAL_CACHEMAX':'512','MIRROR_HEADER_WORKERS':'4',
         'MERGE_SCRATCH':'/scratch/merge','PYTHONDONTWRITEBYTECODE':'1'}
    for key,value in env.items():a+=['--env',key+'='+value]
    return a+[IMAGE]
def main():
    ROOT.mkdir(exist_ok=True);SCRATCH.mkdir(parents=True,exist_ok=True)
    import msvcrt
    lock=(ROOT/'build.lock').open('a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        print('Another world-build launcher already holds the lock.',flush=True)
        raise SystemExit(0)
    (ROOT/'build.pid').write_text(str(os.getpid()))
    while True:
        if (ROOT/'STOP').exists():status('paused');return
        try:
            p=command(['docker','info','--format','{{json .}}'],timeout=30,capture_output=True,text=True)
            info=json.loads(p.stdout)
            if not info.get('ServerVersion') or int(info.get('MemTotal') or 0)<=0 or info.get('OSType')!='linux':
                raise RuntimeError('Docker Linux engine is not ready (client-only or incomplete info response)')
            break
        except Exception as ex:
            status('waiting_for_docker',message=str(ex)[-500:]);time.sleep(30)
    check_space()
    mem_gb=int(info['MemTotal'])//1024**3
    if mem_gb<12:raise RuntimeError(f'Docker VM only has {mem_gb} GiB; source preparation needs >=12 GiB')
    status('pulling_toolchain',docker_memory_gib=mem_gb)
    for attempt in range(4):
        try:command(['docker','pull',IMAGE]);break
        except Exception:
            if attempt==3:raise
            time.sleep(30)
    while True:
        if (ROOT/'STOP').exists():status('paused');return
        staged=ROOT/'staging-status.json'
        try:ready=json.loads(staged.read_text()).get('phase')=='staged'
        except Exception:ready=False
        if ready:break
        status('waiting_for_archive_staging');time.sleep(20)
    status('checking_toolchain')
    command(container_args()+['gdalinfo','--version'])
    command(container_args()+['python','/app/pipelines/encode.py'])
    command(container_args()+['python','/app/pipelines/config.py','--check'])
    # No publication, vector contours, spot soundings or depth-area branches are targeted.
    args=container_args('seascape-world-z12')+['python','-m','snakemake','-s','/app/Snakefile',
        'terrain_planet_bundle','--config','workdir=/state','tmp=/state/tmp','--cores','6',
        '--resources',f'mem_gb={min(20,mem_gb-3)}','--rerun-incomplete','--printshellcmds']
    (ROOT/'run-config.json').write_text(json.dumps({'command':args,'archive_inputs':11785,
        'repository_original_commit':subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip(),
        'storage':'Source-appropriate variable zoom depth, max 12; no forced global z12',
        'vertical_quantization':'At most 1m; <=0.5m at z12, with shallower-depth refinement',
        'source_order':'Explicit priority, then original pixel-derived resolution; independent of stored zoom cap',
        'originals':'Retained in E:/seascape-data; build inputs linked, transforms replace inodes atomically'},indent=2))
    status('building',docker_memory_gib=mem_gb)
    process=subprocess.Popen(args,creationflags=subprocess.CREATE_NO_WINDOW)
    while process.poll() is None:
        if (ROOT/'STOP').exists():
            subprocess.run(['docker','stop','--time','30','seascape-world-z12'],timeout=60)
            process.wait(timeout=60);status('paused');return
        try:check_space()
        except Exception:
            subprocess.run(['docker','stop','--time','30','seascape-world-z12'],timeout=60)
            raise
        time.sleep(20)
    if process.returncode:raise RuntimeError(f'Snakemake failed with exit {process.returncode}; resume after fixing the logged cause')
    output=STATE/'store/bundle/planet.pmtiles'
    if not output.is_file():raise RuntimeError('No completed planet.pmtiles output')
    status('verifying_archive',bytes=output.stat().st_size)
    # Use the container's pinned PMTiles library to inspect the final archive.
    verify="from pmtiles.reader import Reader,MmapSource; import json; f=open('/state/store/bundle/planet.pmtiles','rb'); r=Reader(MmapSource(f)); h=r.header(); assert h['max_zoom']<=12,h; assert h['min_zoom']==0,h; print(json.dumps(h))"
    h=command(container_args()+['python','-c',verify],capture_output=True,text=True)
    header=json.loads(h.stdout)
    digest=hashlib.sha256()
    with output.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024**2),b''):digest.update(chunk)
    final=ROOT/'bathymetry-world-z12.pmtiles'
    partial=ROOT/'bathymetry-world-z12.pmtiles.part'
    check_space();shutil.copy2(output,partial);os.replace(partial,final)
    status('complete',bytes=final.stat().st_size,sha256=digest.hexdigest(),header=header,final_file=str(final))
if __name__=='__main__':
    try:main()
    except Exception as ex:
        status('needs_attention',error=str(ex))
        raise

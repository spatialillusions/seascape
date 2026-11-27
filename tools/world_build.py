"""Offline native Windows coordinator: independent owned shards, bounded scratch.

Raw archives are immutable. Each shard builds its halo, emits disjoint z8–13
tiles, saves only coarse geometry for the common z0–7 overview, then retires
scratch. The final join never reruns source preparation after cache retirement.
"""
from pathlib import Path
import argparse,collections,concurrent.futures,csv,datetime,hashlib,json,os,shutil,subprocess,sys,time
from portable_env import ROOT,environment
from atomic_files import atomic_json
PYTHON=ROOT/'runtime/python/python.exe'
GIB=1024**3

def atomic(path,value):
    return atomic_json(path,value,best_effort=Path(path).name=='status.json')

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024**2),b''):h.update(chunk)
    return h.hexdigest()

def fingerprint():
    h=hashlib.sha256()
    h.update(b'seascape-world-depth-v2\0')
    files=sorted(p for p in (ROOT/'repo/pipelines').glob('*.py')
                 if not p.name.startswith('test_') and not p.name.endswith('_check.py'))
    files+=sorted((ROOT/'tools').glob('*.py'))
    files+=sorted(ROOT.glob('*.ps1'))+[ROOT/'repo/style/chart-overlay.json',ROOT/'reports/runtime-versions.json',ROOT/'reports/tippecanoe-build.json']
    sources=Path(os.environ.get('SEASCAPE_SOURCES_DIR',ROOT/'repo/sources'))
    files+=sorted(p for p in sources.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    files+=[ROOT/'support/coastline/conversion.json',ROOT/'reports/water-domain-policy.json']
    for path in files:
        label=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.relative_to(sources).as_posix()
        h.update(label.encode()+path.read_bytes().replace(b'\r\n',b'\n'))
    for path in sorted((ROOT/'support/datum').glob('*.json')):h.update(path.read_bytes().replace(b'\r\n',b'\n'))
    h.update(digest(ROOT.parent/'seascape-data/manifest.sqlite').encode())
    return h.hexdigest()

def fingerprint_matches(expected):
    """Accept an audited cleanup alias only for its exact current snapshot.

    The original completed plan/receipts stay immutable. Any later production
    code, recipe or input change breaks this mapping and needs a fresh WorkDir.
    """
    current=fingerprint()
    if expected==current:return True
    aliases=ROOT/'reports/build-fingerprint-aliases.json'
    if not aliases.exists():return False
    return expected in json.loads(aliases.read_text()).get('aliases',{}).get(current,[])

def remove_work(path,parent):
    path=Path(path).resolve();parent=Path(parent).resolve()
    if path==parent or not path.is_relative_to(parent):raise RuntimeError('Refusing cleanup outside shard scratch')
    if path.exists():shutil.rmtree(path)

def run(command,work,env,log,minimum_free_gb=40):
    work=Path(work);log=Path(log);log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('a',encoding='utf-8') as output:
        output.write('\nCOMMAND '+json.dumps(list(map(str,command)))+'\n');output.flush()
        process=subprocess.Popen(list(map(str,command)),cwd=work/'state',env=env,stdout=output,stderr=subprocess.STDOUT)
        while process.poll() is None:
            stop=Path(env.get('SEASCAPE_STOP_FILE',str(work/'STOP')))
            if stop.exists() or shutil.disk_usage(work).free<minimum_free_gb*GIB:
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                process.wait();raise RuntimeError('Stopped or free-space reserve reached; completed shards are retained')
            time.sleep(3)
        if process.returncode:raise RuntimeError(f'Build command failed ({process.returncode}); see {log}')

def build_environment(work):
    env=environment(work)
    env.update(LANDMASK=(ROOT/'support/coastline/land.fgb').as_posix(),
               LANDRASTER=(ROOT/'support/coastline/land-z8.tif').as_posix(),
               CHART_LAKEMASK=(Path(work)/'state/store/selected-lakes.fgb').as_posix(),
               VECTOR_SIMPLIFICATION='0',VECTOR_SIMPLIFICATION_MAXZOOM='0',
               VECTOR_PRESERVE_TINY_POLYGONS='1',TIPPECANOE_MAX_THREADS='4')
    # No selected-lake file until source preparation has established actual coverage.
    if not Path(env['CHART_LAKEMASK']).exists():env.pop('CHART_LAKEMASK')
    return env

def prepare(work,env):
    """Sequential per-source preparation avoids expanding many archives at once."""
    import offline_archive
    for sid in sorted({sid for sid,key in offline_archive.records()}):
        folder=work/'state/store/source'/sid;folder.mkdir(parents=True,exist_ok=True)
        (folder/'items.txt').write_text('\n'.join(offline_archive.urls(sid))+'\n')
        if (folder/'catalog.json').exists():continue
        atomic(work/'status.json',dict(phase='source_preparation',source=sid))
        metadata=json.loads((Path(env['SOURCES_DIR'])/sid/'metadata.json').read_text())
        surface=metadata.get('offset_surface')
        if surface:
            source=ROOT/'support/datum'/f'{surface}.tif'
            if not source.exists():raise RuntimeError(f'Missing offline datum surface {source}')
            dest=work/'state/store/datum'/source.name;dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():shutil.copy2(source,dest)
        script='source_mirror.py' if metadata.get('raw') else 'source_prep.py'
        args=[sid] if metadata.get('raw') else [sid,'4']
        run([PYTHON,'-u',ROOT/'repo/pipelines'/script,*args],work,env,work/'logs'/f'prepare-{sid}.log')
        run([PYTHON,'-u',ROOT/'repo/pipelines/source_catalog.py',sid,'--hash-recipe'],work,env,work/'logs'/f'prepare-{sid}.log')
    run([PYTHON,'-u',ROOT/'tools/prepare_selected_lakes.py','--work',work],work,env,work/'logs/selected-lakes.log')
    run([PYTHON,'-u',ROOT/'repo/pipelines/aggregation_covering.py','--stable'],work,env,work/'logs/covering.log')

def plan(work):
    import config,mosaic,depare_run,contour_run
    from functools import lru_cache
    stems=mosaic.covering_stems();cells=contour_run.vector_covering_cells(stems)
    @lru_cache(maxsize=4096)
    def source_names(stem):
        sources=set()
        with (work/'state/store/aggregation'/f'{stem}-aggregation.csv').open() as stream:
            for row in csv.DictReader(stream):
                filename=row['filename']
                if not filename.startswith(('objects/','/vsi','http:','https:')):
                    sources.add((Path(row['source'])/filename).as_posix())
        return sources
    result={}
    for cell,core in cells.items():
        needed=set()
        for stem in core:
            needed.update(mosaic.intersecting_tiles(stem))
            for tier in config.depare_tiers(int(stem.split('-')[3])):
                needed.update(Path(p).stem for p in depare_run.tier_read_tiles(stem,tier))
        sources=set()
        for stem in needed:
            sources.update(source_names(stem))
        estimate=sum((512*2**max(0,int(s.split('-')[3])-int(s.split('-')[0])))**2*4 for s in needed)
        result[cell]=dict(core=core,mosaics=sorted(needed),source_files=sorted(sources),estimated_scratch_bytes=int(estimate*8+2*GIB))
        if len(result)%128==0 or len(result)==len(cells):
            atomic(work/'status.json',dict(phase='planning',total=len(cells),completed=len(result),active=[],pending=len(cells)-len(result)))
    return dict(fingerprint=fingerprint(),cells=result,stems=stems)

def worker(work,cell):
    import config,mosaic,smooth,depare_run,contour_run,soundings_run,deep_fast
    frozen=json.loads((work/'plan.json').read_text());spec=frozen['cells'][cell]
    local=Path.cwd();state=work/'state'
    Path('store/aggregation').mkdir(parents=True,exist_ok=True)
    shutil.copy2(state/'store/aggregation/covering.txt','store/aggregation/covering.txt')
    land_proofs={stem:proof for stem in spec['core'] if (proof:=deep_fast.land_proof(stem))}
    for stem in ([] if len(land_proofs)==len(spec['core']) else spec['mosaics']):
        src=state/'store/aggregation'/f'{stem}-aggregation.csv'
        dst=Path('store/aggregation')/src.name;shutil.copy2(src,dst)
        if not Path(mosaic.tile_artifact(stem)).exists():mosaic.tile(dst.as_posix())
    proofs={};audits=[];files=[mosaic.tile_artifact(s) for s in spec['mosaics']]
    for stem in spec['core']:
        if stem in land_proofs:
            deep_fast.emit_empty(stem);print('FAST_PATH land-only',stem,flush=True);continue
        proof=deep_fast.stem_proof(stem,files)
        if proof:
            deep_fast.emit(stem);proofs[stem]=proof;print('FAST_PATH deep-ocean',stem,proof['maximum_elevation_m'],flush=True)
        else:
            smooth.prepare_window(stem,f'store/window/{stem}.tif')
            depare_run.tile(stem);contour_run.tile(stem)
            smooth.prepare_window(stem,f'store/source-window/{stem}.tif',source_only=True)
            soundings_run.tile(stem)
            audits.append(audit_soundings(stem))
            for folder in ['window','source-window']:Path(f'store/{folder}/{stem}.tif').unlink(missing_ok=True)
    contour_run.bundle_cell_stable(cell)
    for folder in ['depare','contour','soundings','bundle']:(state/'store'/folder).mkdir(parents=True,exist_ok=True)
    published=[]
    for stem in spec['core']:
        for tier in config.DEPARE_TIER_STARTS:
            for folder in ['depare','contour']:
                dest=state/'store'/folder/f'{stem}-t{tier}.fgb'
                if tier<contour_run.VECTOR_SPLIT_Z:shutil.copy2(Path('store')/folder/dest.name,dest)
                else:dest.write_bytes(b'') # overview completeness sentinel; fine geometry is in the finished cell
        src=Path(f'store/soundings/{stem}.geojsons');dst=state/'store/soundings'/src.name
        with src.open() as stream,dst.open('w') as target:
            for line in stream:
                if json.loads(line).get('tippecanoe',{}).get('minzoom',0)<contour_run.VECTOR_SPLIT_Z:target.write(line)
    for name in [contour_run._cell_archive(cell),contour_run._cell_sidecar(cell)]:
        src=Path(name);dst=state/name;temp=dst.with_suffix(dst.suffix+'.part')
        shutil.copy2(src,temp);os.replace(temp,dst)
        published.append(dict(path=name,sha256=digest(dst),bytes=dst.stat().st_size))
    # Receipt covers the coarse overview inputs as well as the high-zoom archive.
    for stem in spec['core']:
        for folder,suffixes in [('depare',[f'-t{t}.fgb' for t in config.DEPARE_TIER_STARTS]),('contour',[f'-t{t}.fgb' for t in config.DEPARE_TIER_STARTS]),('soundings',['.geojsons'])]:
            for suffix in suffixes:
                name=f'store/{folder}/{stem}{suffix}';path=state/name
                published.append(dict(path=name,sha256=digest(path),bytes=path.stat().st_size))
    atomic(work/'completed'/f'{cell}.json',dict(fingerprint=frozen['fingerprint'],cell=cell,files=published,deep_fast_paths=proofs,empty_land_paths=land_proofs,sounding_audits=audits))
    print('SHARD_COMPLETE',cell,flush=True)

def audit_soundings(stem):
    import rasterio
    from pyproj import Transformer
    xy=Transformer.from_crs(4326,3857,always_xy=True).transform
    n=0;error=0.
    with rasterio.open(f'store/source-window/{stem}.tif') as raster:
        for line in Path(f'store/soundings/{stem}.geojsons').open():
            feature=json.loads(line);value=float(feature['properties']['depth_m'])
            assert 0<value<=500
            source=float(next(raster.sample([xy(*feature['geometry']['coordinates'])]))[0])
            error=max(error,abs(source+value));n+=1
    if error>1e-4:raise RuntimeError(f'Sounding source-value error {error} in {stem}')
    return dict(stem=stem,points=n,max_depth_error_m=error)

def completed(work,cell,frozen):
    path=work/'completed'/f'{cell}.json'
    if not path.exists():return False
    record=json.loads(path.read_text())
    if record['fingerprint']!=frozen['fingerprint']:raise RuntimeError('Shard belongs to a different code/input snapshot')
    for item in record['files']:
        file=work/'state'/item['path']
        if not file.exists() or file.stat().st_size!=item['bytes'] or digest(file)!=item['sha256']:
            raise RuntimeError(f'Damaged completed shard: {file}')
    return True

def shard_slots(cores,memory_gb,parallel_shards=0):
    """Explicit concurrency overrides the conservative per-shard sizing heuristic."""
    if not 0<=parallel_shards<=128:raise ValueError('Parallel shards must be between 0 and 128')
    return parallel_shards or max(1,min(cores//4,int(memory_gb)//24))

def coordinate(work,cores,memory_gb,parallel_shards=8):
    import psutil
    env=build_environment(work);os.environ.update(env);os.chdir(work/'state')
    marker=work/'plan.json'
    if not marker.exists():
        preparation=work/'preparation-fingerprint.json'
        current=fingerprint()
        if preparation.exists() and not fingerprint_matches(json.loads(preparation.read_text())['fingerprint']):
            raise RuntimeError('Code/config changed since source preparation began; restore that snapshot or use a fresh WorkDir')
        atomic(preparation,dict(fingerprint=current))
        prepare(work,env);atomic(marker,plan(work))
    frozen=json.loads(marker.read_text())
    if not fingerprint_matches(frozen['fingerprint']):raise RuntimeError('Build code/config changed; use a fresh WorkDir or restore its frozen source snapshot')
    pending=[]
    for i,cell in enumerate(frozen['cells']):
        if not completed(work,cell,frozen):pending.append(cell)
        if i%25==0 or i+1==len(frozen['cells']):
            atomic(work/'status.json',dict(phase='validating_shards',total=len(frozen['cells']),completed=i+1,active=[],pending=len(pending),message='Checking saved shard files before resume/assembly'))
    status=work/'status.json';manifest=work/'output/manifest.json'
    if not pending and manifest.exists():
        release=json.loads(manifest.read_text());output=work/'output'/Path(release['file']).name
        if output.exists() and output.stat().st_size==release['bytes'] and digest(output)==release['sha256']:
            atomic(status,dict(phase='complete',output=str(output)))
            print('Validated build is already complete:',output,flush=True);return
        raise RuntimeError('Completed output is missing or damaged; preserve receipts and investigate before rebuilding')
    refs=collections.Counter(path for cell in pending for path in frozen['cells'][cell]['source_files'])
    fast_counts=dict(deep_ocean_stems=0,land_only_stems=0)
    def count_fast(cell):
        record=json.loads((work/'completed'/f'{cell}.json').read_text())
        fast_counts['deep_ocean_stems']+=len(record.get('deep_fast_paths',{}))
        fast_counts['land_only_stems']+=len(record.get('empty_land_paths',{}))
    for cell in frozen['cells']:
        if cell not in pending:count_fast(cell)
    slots=shard_slots(cores,memory_gb,parallel_shards)
    print(f'SHARD_SCHEDULER parallel_shards={slots} requested={parallel_shards} cores={cores} memory_gb={memory_gb}; live RAM and disk admission checks enabled',flush=True)
    active={};errors=[]
    def launch(cell):
        scratch=work/'shards'/cell;remove_work(scratch,work/'shards')
        child_env=build_environment(scratch)
        child_env['SEASCAPE_SHARED_SOURCE_ROOT']=(work/'state/store/source').as_posix()
        child_env['SEASCAPE_STOP_FILE']=(work/'STOP').as_posix()
        lake=work/'state/store/selected-lakes.fgb'
        if lake.exists():child_env['CHART_LAKEMASK']=lake.as_posix()
        run([PYTHON,'-u',Path(__file__).resolve(),'--worker',cell,'--work',work],scratch,child_env,work/'logs'/f'shard-{cell}.log')
        remove_work(scratch,work/'shards')
        return cell
    with concurrent.futures.ThreadPoolExecutor(max_workers=slots) as pool:
        while pending or active:
            if (work/'STOP').exists():raise RuntimeError('Stopped by user; run Start-World.ps1 again to resume')
            while pending and not errors and len(active)<slots and psutil.virtual_memory().available>8*GIB:
                free=shutil.disk_usage(work).free-sum(frozen['cells'][c]['estimated_scratch_bytes'] for c in active.values())
                choice=next((c for c in pending if frozen['cells'][c]['estimated_scratch_bytes']<free-64*GIB),None)
                if choice is None:break
                pending.remove(choice);active[pool.submit(launch,choice)]=choice
            atomic(work/'status.json',dict(phase='shards',total=len(frozen['cells']),completed=len(frozen['cells'])-len(pending)-len(active),active=list(active.values()),pending=len(pending),parallel_shards=slots,fast_paths=dict(fast_counts),free_gb=round(shutil.disk_usage(work).free/GIB,1),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
            if errors and not active:raise RuntimeError('; '.join(errors))
            if not active and pending:raise RuntimeError('Insufficient free disk/RAM for the next shard; data and completed shards retained')
            done,_=concurrent.futures.wait(active,timeout=5,return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                cell=active.pop(future)
                try:future.result()
                except Exception as error:errors.append(str(error));continue
                count_fast(cell)
                for name in frozen['cells'][cell]['source_files']:
                    refs[name]-=1
                    if refs[name]==0:
                        path=(work/'state/store/source'/name).resolve()
                        if path.is_relative_to((work/'state/store/source').resolve()) and path.is_file():path.unlink()
            if errors and not active:raise RuntimeError('; '.join(errors))
    if errors:raise RuntimeError('; '.join(errors))
    audits=[audit for cell in frozen['cells'] for audit in json.loads((work/'completed'/f'{cell}.json').read_text()).get('sounding_audits',[])]
    atomic(work/'source-sounding-audit.json',dict(status='passed',checks=audits,points=sum(a['points'] for a in audits),deep_fast_cells=[cell for cell in frozen['cells'] if json.loads((work/'completed'/f'{cell}.json').read_text()).get('deep_fast_paths')]))
    atomic(work/'status.json',dict(phase='assembly',completed=len(frozen['cells'])))
    import world_assembly
    world_assembly.assemble(work,slots)
    atomic(work/'status.json',dict(phase='complete',output=str(work/'output/world-depth.mapbundle'),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))

def main():
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,default=ROOT/'work');p.add_argument('--cores',type=int,default=24);p.add_argument('--memory-gb',type=int,default=112);p.add_argument('--parallel-shards',type=int,choices=range(129),default=8);p.add_argument('--worker');a=p.parse_args()
    work=a.work.resolve()
    if ' ' in str(work):raise SystemExit('WorkDir must not contain spaces')
    if work==ROOT or work==ROOT.parent or work.is_relative_to(ROOT/'repo') or work.is_relative_to(ROOT.parent/'seascape-data'):
        raise SystemExit('WorkDir must be a separate build directory, never source or raw data')
    if a.worker:worker(work,a.worker);return
    env=build_environment(work)
    if os.environ.get('SEASCAPE_PORTABLE')!='1':
        raise SystemExit(subprocess.run([str(PYTHON),'-u',str(Path(__file__).resolve()),*sys.argv[1:]],env=env).returncode)
    import msvcrt,psutil
    lock=(work/'build.lock').open('a+b');lock.write(b'0');lock.flush();lock.seek(0)
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    atomic(work/'controller-pid.json',dict(pid=os.getpid(),command=sys.argv))
    atomic(work/'controller-startup.json',dict(pid=os.getpid(),launch_token=os.environ.get('SEASCAPE_LAUNCH_TOKEN'),
           root=str(ROOT),work=str(work),python=sys.executable))
    print('CONTROLLER_READY',os.getpid(),str(ROOT),str(work),flush=True)
    cores=min(a.cores,os.cpu_count() or 1);memory=min(a.memory_gb,int(psutil.virtual_memory().total/GIB*.85))
    try:coordinate(work,cores,memory,a.parallel_shards)
    except Exception as error:
        atomic(work/'status.json',dict(phase='stopped' if (work/'STOP').exists() else 'needs_attention',error=str(error)))
        raise
if __name__=='__main__':
    try:main()
    except BaseException as error:
        if isinstance(error,SystemExit) and error.code in (None,0):raise
        import traceback
        trace=traceback.format_exc();print(trace,file=sys.stderr,flush=True)
        try:
            args=sys.argv[1:];work=Path(args[args.index('--work')+1]).resolve() if '--work' in args else ROOT/'work'
            if '--worker' not in args:
                atomic(work/'logs/controller-error.json',dict(error=str(error),traceback=trace,pid=os.getpid()))
                atomic(work/'status.json',dict(phase='stopped' if (work/'STOP').exists() else 'needs_attention',error=str(error)))
        except Exception as logging_error:print('Could not save controller error:',logging_error,file=sys.stderr,flush=True)
        raise SystemExit(1)

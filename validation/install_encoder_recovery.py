from pathlib import Path
import datetime,json,os,shutil,time
from portable_env import ROOT
import world_build,contour_run,psutil
work=ROOT/'work';test=ROOT/'validation/encoder-replay';backup=ROOT/'validation/encoder-recovery-before'
snapshot=json.loads((backup/'snapshot.json').read_text());plan=json.loads((work/'plan.json').read_text())
assert plan['fingerprint']==snapshot['fingerprint']==world_build.fingerprint()
for label in ['new','old']:
    assert json.loads((test/(label+'-result.json')).read_text())['status']=='passed'
equivalence=json.loads((ROOT/'reports/encoder-tile-equivalence.json').read_text());assert equivalence['status']=='passed'
audit=json.loads((test/'source-sounding-audit.json').read_text());assert audit['status']=='passed'
stress=(test/'index-io-stress.log').read_text();faults=(test/'index-io-faults.log').read_text()
assert 'threads=4' in stress and 'threads=30' in stress
assert 'TRANSIENT_EACCES_EINTR_AND_PARTIAL_IO_PASSED' in faults and 'PERMANENT_PERMISSION_ERROR_BOUNDED_PASSED' in faults
receipts=list((work/'completed').glob('*.json'));assert len(receipts)==snapshot['completed']
for p in receipts:assert world_build.completed(work,p.stem,plan)
inventory=json.loads((backup/'reports/release-file-inventory.json').read_text())
for item in inventory['files']:
    name=item['path']
    if name.startswith(('tools/','repo/pipelines/','repo/sources/')) or name.endswith('.ps1') or name=='repo/style/chart-overlay.json':
        assert world_build.digest(ROOT/name)==item['sha256'],('Unexpected application change',name)
binary=ROOT/'runtime/cygwin/bin/tippecanoe.exe';built=ROOT/'source-archive/native-runtime-build/tippecanoe/tippecanoe.exe'
assert world_build.digest(binary)==snapshot['binary_sha256']
new_result=json.loads((test/'new-result.json').read_text());assert world_build.digest(built)==new_result['binary_sha256']
for process in psutil.process_iter(['exe','cmdline']):
    if process.info['exe'] and Path(process.info['exe']).resolve()==binary.resolve():raise RuntimeError('Runtime encoder still running')
temp=binary.with_suffix('.replacement');shutil.copy2(built,temp)
for attempt in range(100):
    try:os.replace(temp,binary);break
    except PermissionError:
        if attempt==99:raise
        time.sleep(.1)
build_path=ROOT/'reports/tippecanoe-build.json';build=json.loads(build_path.read_text())
build['files']['tippecanoe.exe']=world_build.digest(binary)
source=ROOT/'source-archive/native-runtime-build/tippecanoe'
build['windows_index_io_patch']=dict(source_directory=source.relative_to(ROOT).as_posix(),
    method='Cygwin-only serialized seek/read/write on existing index handle; sorting unchanged',chunk_bytes=1024*1024,transient_error_retry_seconds=30,
    header_sha256=world_build.digest(source/'portable/index_io.hpp'),main_cpp_sha256=world_build.digest(source/'main.cpp'),stress_threads=[4,30])
world_build.atomic(build_path,build)
new_fingerprint=world_build.fingerprint()
# Existing output data are byte-identical; only encoder compatibility metadata changes.
for p in receipts:
    item=json.loads(p.read_text());item['fingerprint']=new_fingerprint;world_build.atomic(p,item)
plan['fingerprint']=new_fingerprint;world_build.atomic(work/'plan.json',plan)
world_build.atomic(work/'preparation-fingerprint.json',dict(fingerprint=new_fingerprint))
cell='4-15-3';assert not (work/'completed'/f'{cell}.json').exists()
assert plan['cells'][cell]['core']==['4-15-3-8']
local=work/'shards'/cell/'state';state=work/'state';published=[]
for folder in ['depare','contour','soundings','bundle']:(state/'store'/folder).mkdir(parents=True,exist_ok=True)
stem='4-15-3-8'
for tier in [4,6,7,9,11,13]:
    for folder in ['depare','contour']:
        dest=state/'store'/folder/f'{stem}-t{tier}.fgb'
        if tier<8:shutil.copy2(local/'store'/folder/dest.name,dest)
        else:dest.write_bytes(b'')
src=local/f'store/soundings/{stem}.geojsons';dst=state/f'store/soundings/{stem}.geojsons'
with src.open() as stream,dst.open('w') as target:
    for line in stream:
        if json.loads(line).get('tippecanoe',{}).get('minzoom',0)<8:target.write(line)
archive=state/contour_run._cell_archive(cell);shutil.copy2(test/'new.pmtiles',archive)
ids=state/contour_run._cell_sidecar(cell);shutil.copy2(test/'expected-ids.json',ids)
paths=[contour_run._cell_archive(cell),contour_run._cell_sidecar(cell)]
for folder in ['depare','contour']:
    paths.extend(f'store/{folder}/{stem}-t{tier}.fgb' for tier in [4,6,7,9,11,13])
paths.append(f'store/soundings/{stem}.geojsons')
for name in paths:
    p=state/name;published.append(dict(path=name,bytes=p.stat().st_size,sha256=world_build.digest(p)))
world_build.atomic(work/'completed'/f'{cell}.json',dict(fingerprint=new_fingerprint,cell=cell,files=published,deep_fast_paths={},empty_land_paths={},sounding_audits=[audit['audit']],recovered_encoder=True))
all_receipts=list((work/'completed').glob('*.json'))
for p in all_receipts:assert world_build.completed(work,p.stem,plan)
done={p.stem for p in all_receipts}
needed={name for cell,spec in plan['cells'].items() if cell not in done for name in spec['source_files']}
assert all((state/'store/source'/name).is_file() for name in needed)
fast=dict(deep_ocean_stems=0,land_only_stems=0)
for p in all_receipts:
    item=json.loads(p.read_text());fast['deep_ocean_stems']+=len(item.get('deep_fast_paths',{}));fast['land_only_stems']+=len(item.get('empty_land_paths',{}))
report=dict(status='ready_to_resume',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    original_error='Tippecanoe pread(index): Permission denied, exit 114',old_encoder_also_passed_on_host=True,
    old_fingerprint=snapshot['fingerprint'],new_fingerprint=new_fingerprint,old_binary_sha256=snapshot['binary_sha256'],new_binary_sha256=world_build.digest(binary),
    completed_shards_preserved=len(receipts),recovered_shard=cell,completed_shards=len(all_receipts),total_shards=len(plan['cells']),pending_shards=len(plan['cells'])-len(all_receipts),
    equivalent_tiles_checked=equivalence['tiles_compared'],all_tile_payloads_identical=True,all_expected_feature_ids_present=True,
    audited_source_soundings=audit['audit']['points'],maximum_sounding_depth_error_m=audit['audit']['max_depth_error_m'],
    required_prepared_files_present=len(needed),raw_archive_modified=False,geometry_and_depth_algorithms_changed=False,automatic_world_restart=False,
    original_snapshot=str(backup))
world_build.atomic(ROOT/'reports/encoder-recovery.json',report)
world_build.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(all_receipts),pending=len(plan['cells'])-len(all_receipts),active=[],fast_paths=fast,message='Cygwin encoder I/O repaired; failed shard recovered and verified; resume on build computer',updated_utc=report['created_utc']))
print(json.dumps(report,indent=2),flush=True)

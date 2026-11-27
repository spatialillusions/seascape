from pathlib import Path
import datetime,json
from portable_env import ROOT
import world_build
report=json.loads((ROOT/'reports/encoder-recovery.json').read_text());assert world_build.fingerprint()==report['new_fingerprint']
inventory_path=ROOT/'reports/release-file-inventory.json';inventory=json.loads(inventory_path.read_text())
changed={'runtime/cygwin/bin/tippecanoe.exe','README.md','HANDOVER.md'}
for item in inventory['files']:
    if item['path'] in changed:
        p=ROOT/item['path'];item.update(bytes=p.stat().st_size,sha256=world_build.digest(p))
inventory_path.write_text(json.dumps(inventory,indent=2))
source_path=ROOT/'reports/development-source-snapshot.json';source=json.loads(source_path.read_text())
for name in ['README.md','HANDOVER.md','source-archive/native-runtime-build/tippecanoe/main.cpp','source-archive/native-runtime-build/tippecanoe/portable/index_io.hpp','source-archive/native-runtime-build/tippecanoe/portable/index_io_test.cpp','source-archive/native-runtime-build/tippecanoe/portable/index_io_fault_test.cpp']:
    source['files'][name]=world_build.digest(ROOT/name)
for p in (ROOT/'validation').glob('*encoder*.py'):source['files'][p.relative_to(ROOT).as_posix()]=world_build.digest(p)
source['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();source_path.write_text(json.dumps(source,indent=2))
world_build.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,completed_shards=91,planned_shards=4465,production_code_config_fingerprint=report['new_fingerprint'],repair='reports/encoder-recovery.json',raw_archive_modified=False,automatic_world_restart=False))
plan=json.loads((ROOT/'work/plan.json').read_text())
for p in (ROOT/'work/completed').glob('*.json'):assert world_build.completed(ROOT/'work',p.stem,plan)
assert len(list((ROOT/'work/completed').glob('*.json')))==91
print('ENCODER_RECOVERY_FINALIZED',91,4374,flush=True)

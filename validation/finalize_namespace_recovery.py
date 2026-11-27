from pathlib import Path
import datetime,hashlib,json,shutil
from portable_env import ROOT
import world_build
work=ROOT/'work';backup=ROOT/'validation/windows-namespace/before'
inventory_path=ROOT/'reports/release-file-inventory.json'
shutil.copy2(inventory_path,backup/'release-file-inventory.json')
inventory=json.loads(inventory_path.read_text())
for item in inventory['files']:
    if item['path'] in ['tools/sitecustomize.py','README.md','HANDOVER.md']:
        p=ROOT/item['path'];item.update(bytes=p.stat().st_size,sha256=world_build.digest(p))
inventory_path.write_text(json.dumps(inventory,indent=2))
report=json.loads((ROOT/'reports/namespace-recovery.json').read_text())
assert world_build.fingerprint()==report['new_fingerprint']
plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==report['new_fingerprint']
receipts=list((work/'completed').glob('*.json'))
for p in receipts:assert world_build.completed(work,p.stem,plan)
shutil.copy2(work/'status.json',backup/'failed-status.json')
world_build.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(receipts),
     pending=len(plan['cells'])-len(receipts),active=[],free_gb=round(shutil.disk_usage(work).free/1024**3,1),
     message='Windows path adapter repaired and tested; run Start-World.ps1 on the build computer',
     updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
world_build.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,
     completed_shards=len(receipts),planned_shards=len(plan['cells']),production_code_config_fingerprint=report['new_fingerprint'],
     repair='reports/namespace-recovery.json',raw_archive_modified=False,automatic_world_restart=False))
source=ROOT/'reports/development-source-snapshot.json';data=json.loads(source.read_text())
for p in [ROOT/'tools/sitecustomize.py',ROOT/'README.md',ROOT/'HANDOVER.md']:
    data['files'][p.relative_to(ROOT).as_posix()]=world_build.digest(p)
data['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();source.write_text(json.dumps(data,indent=2))
print('RECOVERY_FINALIZED_READY_TO_RESUME',len(receipts),len(plan['cells']),flush=True)

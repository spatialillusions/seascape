"""One-time audited transport-only upgrade; never bypass general fingerprint checks."""
from pathlib import Path
import datetime,hashlib,json,os
from portable_env import ROOT
import world_build
work=ROOT/'work';test=ROOT/'validation/windows-namespace'
before=json.loads((test/'before.json').read_text());frozen=json.loads((work/'plan.json').read_text())
assert frozen['fingerprint']==before['fingerprint'],'Plan changed since snapshot'
assert json.loads((ROOT/'reports/windows-namespace-regression.json').read_text())['status']=='passed'
assert json.loads((ROOT/'reports/namespace-integration.json').read_text())['status']=='passed'
inventory=json.loads((ROOT/'reports/release-file-inventory.json').read_text())
for record in inventory['files']:
    name=record['path']
    if name=='tools/sitecustomize.py':continue
    if name.startswith(('tools/','repo/pipelines/','repo/sources/')) or name.endswith('.ps1') or name=='repo/style/chart-overlay.json':
        assert world_build.digest(ROOT/name)==record['sha256'],('Unexpected source change',name)
assert world_build.digest(test/'before/sitecustomize.py')==before['sitecustomize_sha256']
receipts=list((work/'completed').glob('*.json'))
assert len(receipts)==before['completed']
for p in receipts:assert world_build.completed(work,p.stem,frozen)
completed={p.stem for p in receipts}
needed={name for cell,spec in frozen['cells'].items() if cell not in completed for name in spec['source_files']}
missing=[]
for name in sorted(needed):
    path=work/'state/store/source'/name
    if not path.is_file() or path.stat().st_size==0:missing.append(name)
assert not missing,('Missing prepared inputs',missing[:20])
new=world_build.fingerprint()
assert new!=before['fingerprint']
# The original plan/receipt/preparation marker and adapter were copied before editing.
for p in receipts:
    data=json.loads(p.read_text());data['fingerprint']=new;world_build.atomic(p,data)
frozen['fingerprint']=new;world_build.atomic(work/'plan.json',frozen)
world_build.atomic(work/'preparation-fingerprint.json',dict(fingerprint=new))
for p in receipts:assert world_build.completed(work,p.stem,frozen)
report=dict(status='ready_to_resume',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            reason='Only Windows filesystem/shell transport changed; bathymetry algorithms, settings and source inputs unchanged',
            old_fingerprint=before['fingerprint'],new_fingerprint=new,changed_runtime_file='tools/sitecustomize.py',
            old_adapter_sha256=before['sitecustomize_sha256'],new_adapter_sha256=world_build.digest(ROOT/'tools/sitecustomize.py'),
            completed_shards_preserved=len(receipts),planned_shards=len(frozen['cells']),pending_shards=len(frozen['cells'])-len(receipts),
            required_prepared_files_present=len(needed),original_metadata_backup=str(test/'before'),raw_archive_modified=False,
            automatic_world_restart=False)
world_build.atomic(ROOT/'reports/namespace-recovery.json',report);print(json.dumps(report,indent=2),flush=True)

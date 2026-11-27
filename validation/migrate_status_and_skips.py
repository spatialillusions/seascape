"""Audited non-destructive upgrade of a failed run after validated skip/status fixes."""
from pathlib import Path
import datetime,json,os,shutil
from portable_env import ROOT
import world_build
work=ROOT/'work';backup=ROOT/'validation/status-recovery-before'
before=json.loads((backup/'snapshot.json').read_text());plan=json.loads((work/'plan.json').read_text())
assert plan['fingerprint']==before['fingerprint']
for name in ['status-and-skip-tests','skip-worker-tests','deep-fast-tests']:
    assert json.loads((ROOT/'reports'/f'{name}.json').read_text())['status']=='passed',name
integration=json.loads((ROOT/'reports/namespace-integration.json').read_text());assert integration['status']=='passed'
old_override=os.environ.get('SEASCAPE_SOURCES_DIR');os.environ['SEASCAPE_SOURCES_DIR']=(ROOT/'validation/fixture-sources').as_posix()
assert integration['fingerprint']==world_build.fingerprint(),'Integration did not exercise current code'
if old_override is None:os.environ.pop('SEASCAPE_SOURCES_DIR')
else:os.environ['SEASCAPE_SOURCES_DIR']=old_override
changed={'tools/world_build.py','tools/launch_world.py','repo/pipelines/deep_fast.py','repo/pipelines/utils.py','Status.ps1'}
inventory=json.loads((backup/'reports/release-file-inventory.json').read_text())
for item in inventory['files']:
    name=item['path']
    if name in changed:
        assert world_build.digest(backup/name)==item['sha256'],('Backup mismatch',name)
    elif name.startswith(('tools/','repo/pipelines/','repo/sources/')) or name.endswith('.ps1') or name=='repo/style/chart-overlay.json':
        assert world_build.digest(ROOT/name)==item['sha256'],('Unapproved code change',name)
old_tools={p['path'] for p in inventory['files'] if p['path'].startswith('tools/') and p['path'].endswith('.py')}
new_tools={p.relative_to(ROOT).as_posix() for p in (ROOT/'tools').glob('*.py')}
assert new_tools-old_tools=={'tools/atomic_files.py'}
receipts=list((work/'completed').glob('*.json'));assert len(receipts)==before['completed']
for p in receipts:assert world_build.completed(work,p.stem,plan)
done={p.stem for p in receipts}
needed={name for cell,spec in plan['cells'].items() if cell not in done for name in spec['source_files']}
missing=[name for name in needed if not (work/'state/store/source'/name).is_file()]
assert not missing,missing[:20]
new_fingerprint=world_build.fingerprint()
for p in receipts:
    item=json.loads(p.read_text());item['fingerprint']=new_fingerprint;world_build.atomic(p,item)
plan['fingerprint']=new_fingerprint;world_build.atomic(work/'plan.json',plan)
world_build.atomic(work/'preparation-fingerprint.json',dict(fingerprint=new_fingerprint))
for p in receipts:assert world_build.completed(work,p.stem,plan)
report=dict(status='ready_to_resume',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    completed_shards_preserved=len(receipts),planned_shards=len(plan['cells']),pending_shards=len(plan['cells'])-len(receipts),
    required_prepared_files_present=len(needed),old_fingerprint=before['fingerprint'],new_fingerprint=new_fingerprint,
    changed_files=sorted(changed|{'tools/atomic_files.py'}),source_and_render_settings_unchanged=True,
    completed_output_bytes_unchanged=True,raw_archive_modified=False,automatic_world_restart=False,
    migration_reason='Windows telemetry reliability and output-equivalent proven-empty/deep shortcuts',
    backup=str(backup),prior_completed_deep_shortcuts=0,
    deep_path='native merged mosaic proof before blur/contours/soundings; anonymous white ocean',
    land_path='empty effective-water proof before mosaic/blur/contours/soundings; no tile payload')
world_build.atomic(ROOT/'reports/status-skip-recovery.json',report)
world_build.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(receipts),pending=len(plan['cells'])-len(receipts),active=[],
    fast_paths=dict(deep_ocean_stems=0,land_only_stems=0),message='Status locking fixed and both skip paths verified; run Start-World.ps1 on the build computer',updated_utc=report['created_utc']))
print(json.dumps(report,indent=2),flush=True)

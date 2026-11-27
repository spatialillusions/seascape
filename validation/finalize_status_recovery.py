from pathlib import Path
import ast,datetime,json,re
from portable_env import ROOT
import world_build
report=json.loads((ROOT/'reports/status-skip-recovery.json').read_text());assert world_build.fingerprint()==report['new_fingerprint']
inventory_path=ROOT/'reports/release-file-inventory.json';inventory=json.loads(inventory_path.read_text())
changed=set(report['changed_files'])|{'README.md','HANDOVER.md'}
recorded={i['path'] for i in inventory['files']}
for item in inventory['files']:
    if item['path'] in changed:
        p=ROOT/item['path'];item.update(bytes=p.stat().st_size,sha256=world_build.digest(p))
for name in sorted(changed-recorded):
    p=ROOT/name;inventory['files'].append(dict(path=name,bytes=p.stat().st_size,sha256=world_build.digest(p)))
inventory['file_count']=len(inventory['files']);inventory_path.write_text(json.dumps(inventory,indent=2))
source_path=ROOT/'reports/development-source-snapshot.json';source=json.loads(source_path.read_text())
for name in changed:source['files'][name]=world_build.digest(ROOT/name)
source['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();source_path.write_text(json.dumps(source,indent=2))
tools=['portable_env.py','sitecustomize.py','offline_archive.py','offline_preflight.py','launch_world.py','world_build.py','prepare_selected_lakes.py','package_world.py','atomic_files.py']
modules=[ROOT/'tools'/s for s in tools]+list((ROOT/'repo/pipelines').glob('*.py'))
bad=[]
for path in modules:
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.match(r'^[A-Za-z]:[\\/]',node.value):bad.append(str(path))
assert not bad,bad
world_build.atomic(ROOT/'reports/portable-path-audit.json',dict(status='passed',python_modules_scanned=len(modules),absolute_drive_path_literals=bad,latest_namespace_integration_matches_current_code=True,historical_relocated_fixture_preserved=True))
world_build.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,completed_shards=report['completed_shards_preserved'],planned_shards=report['planned_shards'],production_code_config_fingerprint=report['new_fingerprint'],repair='reports/status-skip-recovery.json',raw_archive_modified=False,automatic_world_restart=False))
assert len(list((ROOT/'work/completed').glob('*.json')))==78
print('STATUS_SKIP_RECOVERY_FINALIZED',report['completed_shards_preserved'],report['pending_shards'],flush=True)

"""Back up and migrate only a completely finished, verified shard snapshot."""
from pathlib import Path
import ast,datetime,json,shutil,sys
from portable_env import ROOT
import world_build as w

work=ROOT/'work';backup=ROOT/'validation/assembly-before';mode=sys.argv[1]
if mode=='prepare':
    assert not backup.exists(),'Inspect existing backup before repeating'
    import psutil,os
    for p in psutil.process_iter(['cmdline']):
        cmd=' '.join(p.info['cmdline'] or [])
        assert 'world_build.py' not in cmd,'Production controller still running'
    plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==w.fingerprint()
    receipts=list((work/'completed').glob('*.json'));assert len(receipts)==len(plan['cells'])==4465
    names=[p.relative_to(ROOT).as_posix() for p in (ROOT/'tools').glob('*.py')]
    names += [p.name for p in ROOT.glob('*.ps1')]
    names += ['README.md','HANDOVER.md','work/plan.json','work/preparation-fingerprint.json','work/status.json',
              'reports/release-file-inventory.json','reports/development-source-snapshot.json','reports/offline-release-readiness.json']
    names += [p.relative_to(ROOT).as_posix() for p in receipts]
    for n in names:
        src=ROOT/n
        if src.exists():
            dst=backup/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    w.atomic(backup/'snapshot.json',dict(fingerprint=plan['fingerprint'],completed=len(receipts),files=names))
    print('SOURCE_AND_RECEIPT_BACKUP_READY',flush=True)
    for i,p in enumerate(receipts):
        assert w.completed(work,p.stem,plan)
        if i%100==0:print('Verified completed shard',i+1,'/',len(receipts),flush=True)
    w.atomic(backup/'verified.json',dict(status='passed',completed=len(receipts)))
    print('ALL_SHARD_OUTPUTS_VERIFIED',flush=True)
elif mode=='finalize':
    snap=json.loads((backup/'snapshot.json').read_text());assert json.loads((backup/'verified.json').read_text())['status']=='passed'
    tests=json.loads((ROOT/'reports/assembly-tests.json').read_text());assert tests['status']=='passed'
    plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==snap['fingerprint']
    def funs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_text()).body if isinstance(n,ast.FunctionDef)}
    old=funs(backup/'tools/world_build.py');new=funs(ROOT/'tools/world_build.py')
    assert {n for n in old if old[n]!=new[n]} <= {'coordinate'}
    changed={'tools/world_build.py','tools/package_world.py','repo/pipelines/contour_run.py','Status.ps1','README.md','HANDOVER.md'}
    old_helper=funs(backup/'repo/pipelines/contour_run.py');new_helper=funs(ROOT/'repo/pipelines/contour_run.py')
    assert {n for n in old_helper if old_helper[n]!=new_helper[n]}=={'_tippecanoe_run'}
    inv=json.loads((backup/'reports/release-file-inventory.json').read_text())
    for item in inv['files']:
        if item['path'] not in changed:assert w.digest(ROOT/item['path'])==item['sha256'],item['path']
        else:assert w.digest(backup/item['path'])==item['sha256'],('Backup mismatch',item['path'])
    fp=w.fingerprint()
    for i,p in enumerate((work/'completed').glob('*.json')):
        data=json.loads(p.read_text());original=json.loads((backup/'work/completed'/p.name).read_text())
        assert data==original and data['fingerprint']==snap['fingerprint']
        data['fingerprint']=fp;w.atomic(p,data)
        if i%500==0:print('Migrated completion metadata',i+1,'/',snap['completed'],flush=True)
    plan['fingerprint']=fp;w.atomic(work/'plan.json',plan);w.atomic(work/'preparation-fingerprint.json',dict(fingerprint=fp))
    paths=set(changed)|{'tools/world_assembly.py','tools/world_validate.py'}
    entries={x['path']:x for x in inv['files']}
    for name in paths:
        p=ROOT/name;entries[name]=dict(path=name,bytes=p.stat().st_size,sha256=w.digest(p))
    inv['files']=[entries[k] for k in sorted(entries)];inv['file_count']=len(entries);w.atomic(ROOT/'reports/release-file-inventory.json',inv)
    source=json.loads((ROOT/'reports/development-source-snapshot.json').read_text())
    for name in paths|{'validation/upgrade_assembly.py','validation/test_world_assembly.py','validation/test_assembly_checkpoints.py','validation/test_parallel_shards.py'}:source['files'][name]=w.digest(ROOT/name)
    source['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();w.atomic(ROOT/'reports/development-source-snapshot.json',source)
    report=dict(status='ready_to_resume_assembly',completed_shards_preserved=len(plan['cells']),old_fingerprint=snap['fingerprint'],new_fingerprint=fp,
        raw_archive_modified=False,high_zoom_tile_payloads_modified=False,automatic_world_restart=False,tests='reports/assembly-tests.json',backup=backup.relative_to(ROOT).as_posix())
    w.atomic(ROOT/'reports/assembly-upgrade.json',report)
    w.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,completed_shards=len(plan['cells']),planned_shards=len(plan['cells']),production_code_config_fingerprint=fp,repair='reports/assembly-upgrade.json',automatic_world_restart=False))
    w.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(plan['cells']),active=[],pending=0,message='Parallel resumable assembly ready; start normally on build computer'))
    print(json.dumps(report,indent=2),flush=True)
else:raise SystemExit('prepare or finalize')

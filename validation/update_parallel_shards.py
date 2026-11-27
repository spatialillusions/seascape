"""One-time scheduling-only update; preserve and verify the stopped planet build."""
from pathlib import Path
import ast,datetime,json,shutil,sys
from portable_env import ROOT
import world_build

work=ROOT/'work';backup=ROOT/'validation/parallel-shards-before'
changed=['Start-World.ps1','tools/launch_world.py','tools/world_build.py','README.md','HANDOVER.md']
if sys.argv[1]=='prepare':
    assert not backup.exists(), 'Update backup already exists; inspect before repeating'
    plan=json.loads((work/'plan.json').read_text())
    assert world_build.fingerprint()==plan['fingerprint'], 'Pre-existing code mismatch'
    import psutil
    for p in psutil.process_iter(['cmdline']):
        cmd=' '.join(p.info['cmdline'] or [])
        assert not ('world_build.py' in cmd and p.pid!=__import__('os').getpid()), 'Build is still running'
    receipts=list((work/'completed').glob('*.json'))
    for i,p in enumerate(receipts):
        assert world_build.completed(work,p.stem,plan)
        if i%25==0:print('Verified completed shard',i+1,'/',len(receipts),flush=True)
    names=changed+['work/plan.json','work/preparation-fingerprint.json','work/status.json',
                   'reports/release-file-inventory.json','reports/development-source-snapshot.json','reports/offline-release-readiness.json']
    names += [p.relative_to(ROOT).as_posix() for p in receipts]
    for name in names:
        src=ROOT/name
        if src.exists():
            dst=backup/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    world_build.atomic(backup/'snapshot.json',dict(fingerprint=plan['fingerprint'],completed=len(receipts),total=len(plan['cells']),files={n:world_build.digest(ROOT/n) for n in names if (ROOT/n).exists()}))
    print('BACKUP_READY',len(receipts),flush=True)
elif sys.argv[1]=='finalize':
    snap=json.loads((backup/'snapshot.json').read_text());plan=json.loads((work/'plan.json').read_text())
    assert plan['fingerprint']==snap['fingerprint']
    def functions(path):
        return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(path.read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    before=functions(backup/'tools/world_build.py');after=functions(ROOT/'tools/world_build.py')
    assert {n for n in before if before[n]!=after[n]}=={'coordinate','main'}
    # All worker, depth, source, packaging, receipt validation and fingerprint algorithms are unchanged.
    inventory=json.loads((backup/'reports/release-file-inventory.json').read_text())
    for item in inventory['files']:
        if item['path'] not in changed:
            assert world_build.digest(ROOT/item['path'])==item['sha256'],item['path']
    tests=json.loads((ROOT/'reports/parallel-shards-tests.json').read_text());assert tests['status']=='passed'
    receipts=list((work/'completed').glob('*.json'));assert len(receipts)==snap['completed']
    for p in receipts:assert world_build.completed(work,p.stem,plan)
    new=world_build.fingerprint()
    for p in receipts:
        data=json.loads(p.read_text());data['fingerprint']=new;world_build.atomic(p,data)
    plan['fingerprint']=new;world_build.atomic(work/'plan.json',plan)
    world_build.atomic(work/'preparation-fingerprint.json',dict(fingerprint=new))
    for p in receipts:assert world_build.completed(work,p.stem,plan)
    for item in inventory['files']:
        if item['path'] in changed:
            p=ROOT/item['path'];item.update(bytes=p.stat().st_size,sha256=world_build.digest(p))
    world_build.atomic(ROOT/'reports/release-file-inventory.json',inventory)
    source=json.loads((ROOT/'reports/development-source-snapshot.json').read_text())
    for name in changed+['validation/update_parallel_shards.py','validation/test_parallel_shards.py']:
        source['files'][name]=world_build.digest(ROOT/name)
    source['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    world_build.atomic(ROOT/'reports/development-source-snapshot.json',source)
    report=dict(status='ready_to_resume',old_fingerprint=snap['fingerprint'],new_fingerprint=new,
                completed_shards_preserved=len(receipts),total_shards=len(plan['cells']),pending_shards=len(plan['cells'])-len(receipts),
                default_parallel_shards=8,geometry_and_depth_algorithms_changed=False,raw_archive_modified=False,automatic_world_restart=False,
                tests='reports/parallel-shards-tests.json',backup=backup.relative_to(ROOT).as_posix())
    world_build.atomic(ROOT/'reports/parallel-shards-update.json',report)
    world_build.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,
        completed_shards=len(receipts),planned_shards=len(plan['cells']),production_code_config_fingerprint=new,
        repair='reports/parallel-shards-update.json',raw_archive_modified=False,automatic_world_restart=False))
    world_build.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(receipts),pending=len(plan['cells'])-len(receipts),
        active=[],parallel_shards=8,message='Eight-shard scheduling configured; completed outputs verified and preserved'))
    print(json.dumps(report,indent=2),flush=True)
else:raise SystemExit('Expected prepare or finalize')

"""Preserve completed geometry while fixing Windows background process handles."""
from pathlib import Path
import json,shutil,sys
from portable_env import ROOT
import world_build as w,world_assembly as a
work=ROOT/'work';backup=ROOT/'validation/headless-recovery-before'
changed={'tools/sitecustomize.py','tools/launch_world.py','README.md','HANDOVER.md'}
if sys.argv[1]=='prepare':
    assert not backup.exists(),'Recovery backup already exists'
    plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==w.fingerprint()
    records=[];kinds={};sizes={}
    for i,p in enumerate((work/'assembly/done').glob('*.json')):
        r=json.loads(p.read_text());request=json.loads((work/'assembly/requests'/p.name).read_text());spec=request['spec']
        assert r['signature']==request['signature']==a.signature(spec)
        kind=spec['kind'];kinds[kind]=kinds.get(kind,0)+1
        for f in r['outputs']:
            file=work/f['path'];assert file.stat().st_size==f['bytes'],file
            sizes[kind]=sizes.get(kind,0)+f['bytes']
            if kind=='overview':assert w.digest(file)==f['sha256'],file
        records.append(dict(path=p.relative_to(work).as_posix(),sha256=w.digest(p),record=r))
        if i%500==0:print('Checked geometry checkpoints',i+1,flush=True)
    assert kinds=={'prepare':4465,'overview':341} or kinds=={'overview':341,'prepare':4465},kinds
    names=list(changed)+['work/plan.json','work/preparation-fingerprint.json','work/status.json',
        'reports/release-file-inventory.json','reports/development-source-snapshot.json','reports/offline-release-readiness.json']
    names += [p.relative_to(ROOT).as_posix() for p in (work/'completed').glob('*.json')]
    for n in names:
        src=ROOT/n
        if src.exists():
            dst=backup/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    w.atomic(backup/'snapshot.json',dict(fingerprint=plan['fingerprint'],recipe=a.recipe(),geometry_checkpoints=records,kinds=kinds,bytes_by_kind=sizes))
    print('HEADLESS_RECOVERY_BACKUP_READY',kinds,sizes,flush=True)
elif sys.argv[1]=='finalize':
    snap=json.loads((backup/'snapshot.json').read_text());assert snap['recipe']==a.recipe(),'Geometry recipe changed'
    tests=json.loads((ROOT/'reports/headless-recovery-tests.json').read_text());assert tests['status']=='passed'
    inventory=json.loads((backup/'reports/release-file-inventory.json').read_text())
    for f in inventory['files']:
        path=ROOT/f['path'] if f['path'] not in changed else backup/f['path']
        assert w.digest(path)==f['sha256'],f['path']
    for saved in snap['geometry_checkpoints']:
        assert w.digest(work/saved['path'])==saved['sha256'],'Completed geometry receipt was changed'
    plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==snap['fingerprint'];fp=w.fingerprint()
    for i,p in enumerate((work/'completed').glob('*.json')):
        r=json.loads(p.read_text());assert r==json.loads((backup/'work/completed'/p.name).read_text())
        r['fingerprint']=fp;w.atomic(p,r)
        if i%1000==0:print('Migrated source receipt',i+1,flush=True)
    plan['fingerprint']=fp;w.atomic(work/'plan.json',plan);w.atomic(work/'preparation-fingerprint.json',dict(fingerprint=fp))
    for f in inventory['files']:
        if f['path'] in changed:
            p=ROOT/f['path'];f.update(bytes=p.stat().st_size,sha256=w.digest(p))
    w.atomic(ROOT/'reports/release-file-inventory.json',inventory)
    source=json.loads((ROOT/'reports/development-source-snapshot.json').read_text())
    for name in changed|{'validation/recover_headless.py','validation/probe_background_stdin.py','validation/test_headless_merge.py'}:source['files'][name]=w.digest(ROOT/name)
    w.atomic(ROOT/'reports/development-source-snapshot.json',source)
    report=dict(status='ready_to_resume_merge',old_fingerprint=snap['fingerprint'],new_fingerprint=fp,completed_shards_preserved=4465,
        completed_preparations_preserved=4465,completed_overviews_preserved=341,geometry_recipe_unchanged=True,
        recovered_merge_batches=tests['actual_failed_merge_batches_completed'],raw_archive_modified=False,high_zoom_archives_modified=False,
        automatic_world_restart=False,tests='reports/headless-recovery-tests.json',backup=backup.relative_to(ROOT).as_posix())
    w.atomic(ROOT/'reports/headless-recovery.json',report)
    w.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',completed_shards=4465,planned_shards=4465,
        production_code_config_fingerprint=fp,repair='reports/headless-recovery.json',automatic_world_restart=False))
    w.atomic(work/'status.json',dict(phase='ready_to_resume',completed=4465,total=4465,pending=0,active=[],
        message='Background input handles repaired; all preparation/overviews and completed merge batches retained'))
    print(json.dumps(report,indent=2),flush=True)
else:raise SystemExit('prepare or finalize')

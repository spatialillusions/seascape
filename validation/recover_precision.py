"""Preserve successful work while installing a precision-exception-only repair."""
from pathlib import Path
import ast,json,shutil,sys
from portable_env import ROOT
import world_build as w,world_assembly as a

work=ROOT/'work';backup=ROOT/'validation/precision-recovery-before'
if sys.argv[1]=='prepare':
    assert not backup.exists(),'Inspect existing recovery snapshot before repeating'
    plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==w.fingerprint()
    names=['tools/world_assembly.py','README.md','HANDOVER.md','work/plan.json','work/preparation-fingerprint.json','work/status.json',
           'reports/release-file-inventory.json','reports/development-source-snapshot.json','reports/offline-release-readiness.json']
    names += [p.relative_to(ROOT).as_posix() for p in (work/'completed').glob('*.json')]
    successful=[]
    for p in (work/'assembly/done').glob('*.json'):
        record=json.loads(p.read_text());request=work/'assembly/requests'/p.name
        spec=json.loads(request.read_text())['spec'];assert spec['kind']=='prepare','Unexpected later assembly stage'
        sig=a.signature(spec);assert a.receipt(work,spec['key'],sig)==record
        successful.append(dict(key=spec['key'],spec=spec,record=record))
        names += [p.relative_to(ROOT).as_posix(),request.relative_to(ROOT).as_posix()]
    for n in names:
        src=ROOT/n
        if src.exists():
            dst=backup/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    w.atomic(backup/'snapshot.json',dict(fingerprint=plan['fingerprint'],completed=len(plan['cells']),successful_preparations=successful))
    print('RECOVERY_BACKUP_READY',len(successful),flush=True)
    # No source shard has been rewritten by overview preparation. Check every
    # high-zoom archive and preserve all receipt file lists and source audits.
    for i,(cell,spec) in enumerate(plan['cells'].items()):
        r=json.loads((work/'completed'/f'{cell}.json').read_text());assert r['fingerprint']==plan['fingerprint']
        for f in r['files']:
            if f['path'].endswith('.pmtiles'):
                p=work/'state'/f['path'];assert p.stat().st_size==f['bytes'] and w.digest(p)==f['sha256'],cell
        if i%500==0:print('Verified high-zoom archives',i+1,'/',len(plan['cells']),flush=True)
    w.atomic(backup/'verified.json',dict(status='passed',high_zoom_archives=len(plan['cells'])))
elif sys.argv[1]=='finalize':
    snapshot=json.loads((backup/'snapshot.json').read_text());assert json.loads((backup/'verified.json').read_text())['status']=='passed'
    tests=json.loads((ROOT/'reports/precision-recovery-tests.json').read_text());assert tests['status']=='passed'
    fixture=json.loads((ROOT/'reports/precision-fixture-test.json').read_text());assert fixture['status']=='passed'
    assert w.digest(ROOT/fixture['fixture'])==fixture['sha256']
    old=ast.parse((backup/'tools/world_assembly.py').read_text());new=ast.parse((ROOT/'tools/world_assembly.py').read_text())
    def funs(tree):return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
    before,after=funs(old),funs(new);assert {n for n in before if before[n]!=after[n]}=={'quantize'}
    inventory=json.loads((backup/'reports/release-file-inventory.json').read_text());changed={'tools/world_assembly.py','README.md','HANDOVER.md'}
    for f in inventory['files']:
        if f['path'] not in changed:assert w.digest(ROOT/f['path'])==f['sha256'],f['path']
        else:assert w.digest(backup/f['path'])==f['sha256']
    for job in snapshot['successful_preparations']:
        key=job['key'];record=job['record'];spec=job['spec']
        for f in record['outputs']:
            p=work/f['path'];assert p.stat().st_size==f['bytes'] and w.digest(p)==f['sha256']
        sig=a.signature(spec);record['signature']=sig
        w.atomic(work/'assembly/done'/f'{key}.json',record)
        w.atomic(work/'assembly/requests'/f'{key}.json',dict(signature=sig,spec=spec))
    fp=w.fingerprint();plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==snapshot['fingerprint']
    for i,p in enumerate((work/'completed').glob('*.json')):
        r=json.loads(p.read_text());assert r==json.loads((backup/'work/completed'/p.name).read_text())
        r['fingerprint']=fp;w.atomic(p,r)
        if i%1000==0:print('Migrated source receipt metadata',i+1,flush=True)
    plan['fingerprint']=fp;w.atomic(work/'plan.json',plan);w.atomic(work/'preparation-fingerprint.json',dict(fingerprint=fp))
    for f in inventory['files']:
        if f['path'] in changed:
            p=ROOT/f['path'];f.update(bytes=p.stat().st_size,sha256=w.digest(p))
    w.atomic(ROOT/'reports/release-file-inventory.json',inventory)
    source=json.loads((ROOT/'reports/development-source-snapshot.json').read_text())
    for n in changed|{'validation/recover_precision.py','validation/test_precision_recovery.py','validation/isolate_precision_failure.py','validation/save_precision_fixture.py'}:source['files'][n]=w.digest(ROOT/n)
    source['files'][fixture['fixture']]=fixture['sha256']
    w.atomic(ROOT/'reports/development-source-snapshot.json',source)
    report=dict(status='ready_to_resume',completed_shards_preserved=len(plan['cells']),prepared_jobs_preserved=len(snapshot['successful_preparations']),
        failed_job='prepare-4-3-3',failed_job_replay=tests['actual_failed_job_passed'],old_fingerprint=snapshot['fingerprint'],new_fingerprint=fp,
        total_prepared_jobs=len(list((work/'assembly/done').glob('prepare-*.json'))),
        raw_archive_modified=False,high_zoom_archives_modified=False,automatic_world_restart=False,tests='reports/precision-recovery-tests.json',
        actual_geometry_regression='reports/precision-fixture-test.json',backup=backup.relative_to(ROOT).as_posix())
    w.atomic(ROOT/'reports/precision-recovery.json',report)
    w.atomic(ROOT/'reports/offline-release-readiness.json',dict(status='ready_to_resume',full_planet_started=True,completed_shards=len(plan['cells']),planned_shards=len(plan['cells']),production_code_config_fingerprint=fp,repair='reports/precision-recovery.json',automatic_world_restart=False))
    w.atomic(work/'status.json',dict(phase='ready_to_resume',total=len(plan['cells']),completed=len(plan['cells']),pending=0,active=[],message=f'Precision fallback repaired; {len(snapshot["successful_preparations"])} successful preparation jobs preserved'))
    print(json.dumps(report,indent=2),flush=True)
else:raise SystemExit('prepare or finalize')

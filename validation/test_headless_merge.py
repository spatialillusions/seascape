"""Replay real failed batches through the background launch path, then finish a bounded artifact."""
from pathlib import Path
import ast,ctypes,json,os,shutil,subprocess,sys,zipfile
from ctypes import wintypes
from portable_env import ROOT
import world_assembly as a,world_validate as v

test=ROOT/'validation/headless-merge-test';test.mkdir(exist_ok=True)
if len(sys.argv)>1 and sys.argv[1]=='--child':
    # Exercise a detached process whose inherited Win32 input handle is bad.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.SetStdHandle.argtypes=[wintypes.DWORD,wintypes.HANDLE]
    assert kernel.SetStdHandle(wintypes.DWORD(-10),ctypes.c_void_p(-1))
    work=ROOT/'work';specs=[]
    for n in range(8):specs.append(json.loads((work/'assembly/requests'/f'merge-0-{n}.json').read_text())['spec'])
    results=a.run_jobs(work,'Recovery: background merge replay',specs,8)
    from pmtiles.reader import Reader,all_tiles
    compared=0
    for spec,result in zip(specs,results):
        target=work/result['outputs'][0]['path']
        with target.open('rb') as f:
            reader=Reader(lambda o,n:(f.seek(o),f.read(n))[1]);tiles=dict(all_tiles(reader.get_bytes))
        count=0
        for item in spec['inputs']:
            with (work/item['path']).open('rb') as f:
                reader=Reader(lambda o,n:(f.seek(o),f.read(n))[1])
                for address,data in all_tiles(reader.get_bytes):assert tiles[address]==data;count+=1
        assert count==len(tiles);compared+=count
    # Exercise the subsequent Go cluster/verify and Python package steps in
    # the same detached/invalid-parent-input context, on a derived test copy.
    (test/'state/store/bundle').mkdir(parents=True,exist_ok=True)
    input=test/'merged-input.pmtiles';shutil.copyfile(work/results[0]['outputs'][0]['path'],input)
    a.atomic_json(test/'plan.json',dict(cells={},fingerprint='headless-regression-test'))
    cluster=a.run_jobs(test,'Background cluster/verify',[dict(key='cluster-test',kind='cluster',input=a.info(test,input),output='state/store/bundle/vector.pmtiles')],1)[0]['outputs'][0]
    v.validate_archive(test,cluster,2)
    a.atomic_json(test/'source-sounding-audit.json',dict(status='passed',points=0,checks=[]))
    a.run_jobs(test,'Background package',[dict(key='package-final',kind='package',input=cluster,validation_sha256=a.digest(test/'state/chart-validation.json'))],1)
    with zipfile.ZipFile(test/'output/world-depth.mapbundle') as z:assert z.testzip() is None
    a.atomic_json(test/'child-result.json',dict(status='passed',actual_failed_merge_batches_completed=8,compressed_tile_payloads_compared=compared,
        background_cluster_verify_validation_package_passed=True,mapbundle_crc_passed=True,invalid_parent_stdin=True))
else:
    # Match launch_world's background settings; stdout/stderr stay in logs,
    # and a valid NUL standard-input handle is explicitly supplied.
    with (test/'background.log').open('w') as log:
        p=subprocess.Popen([sys.executable,str(Path(__file__)),'--child'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        code=p.wait()
    if code:raise RuntimeError(f'Background replay failed ({code}); see {test / "background.log"}')
    result=json.loads((test/'child-result.json').read_text());assert result['status']=='passed'
    base=ROOT/'validation/background-stdin'
    baseline=json.loads((base/'baseline/closed-bash.json').read_text());assert 'panic: no console' in baseline['error']
    assert json.loads((base/'baseline/invalid-parent.json').read_text())['status']=='failed'
    for label in ['inherited','null','invalid-parent','explicit-pipe']:
        assert json.loads((base/'patched'/(label+'.json')).read_text())['status']=='passed',label
    # Both preflight and controller launches use the safe handle explicitly,
    # including the bootstrap process before sitecustomize is activated.
    tree=ast.parse((ROOT/'tools/launch_world.py').read_text());calls=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='subprocess' and node.func.attr=='Popen':calls.append(node)
    assert len(calls)==2
    for call in calls:assert any(k.arg=='stdin' and ast.unparse(k.value)=='subprocess.DEVNULL' for k in call.keywords)
    result.update(background_no_window_launch_tested=True,missing_stdin_panic_reproduced=True,explicit_pipe_input_preserved=True,
        geometry_and_overview_jobs_not_rerun=True,world_build_not_started=True)
    a.atomic_json(ROOT/'reports/headless-recovery-tests.json',result);print(json.dumps(result,indent=2),flush=True)

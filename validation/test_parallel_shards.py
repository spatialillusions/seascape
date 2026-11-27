"""Exercise the actual coordinator with eight synthetic workers, then resume it."""
from pathlib import Path
import concurrent.futures,json,shutil,tempfile,threading,types
from unittest.mock import patch
from portable_env import ROOT
import world_build as w

assert w.shard_slots(24,108,0)==4
assert w.shard_slots(24,108,8)==8
assert w.shard_slots(30,108,12)==12
for bad in [-1,129]:
    try:w.shard_slots(24,108,bad)
    except ValueError:pass
    else:raise AssertionError('Invalid concurrency accepted')

base=ROOT/'validation/parallel-shards-test';base.mkdir(exist_ok=True)
work=Path(tempfile.mkdtemp(prefix='run-',dir=base));(work/'state').mkdir();(work/'completed').mkdir()
fp='synthetic-scheduler-test';cells={f'test-{i}':dict(core=[],source_files=[],estimated_scratch_bytes=0) for i in range(8)}
w.atomic(work/'plan.json',dict(fingerprint=fp,cells=cells,stems=[]))
barrier=threading.Barrier(8,timeout=30);lock=threading.Lock();running=0;peak=0;launches=[];statuses=[]
real_atomic=w.atomic
def atomic(path,data):
    if Path(path).name=='status.json':statuses.append(data.copy())
    return real_atomic(path,data)
def run(command,scratch,env,log,*args,**kwargs):
    global running,peak
    command=list(map(str,command))
    if '--worker' not in command:return
    cell=command[command.index('--worker')+1]
    with lock:
        running+=1;peak=max(peak,running);launches.append(cell)
    barrier.wait()
    real_atomic(work/'completed'/f'{cell}.json',dict(fingerprint=fp,files=[],sounding_audits=[]))
    with lock:running-=1

old_cwd=Path.cwd()
try:
    import psutil
    with patch('world_assembly.assemble'),patch.object(w,'fingerprint',return_value=fp),patch.object(w,'build_environment',return_value={}),patch.object(w,'run',side_effect=run),patch.object(w,'atomic',side_effect=atomic),patch.object(psutil,'virtual_memory',return_value=types.SimpleNamespace(available=64*w.GIB)):
        w.coordinate(work,24,108,8)
        assert peak==8 and len(launches)==8
        assert any(x.get('parallel_shards')==8 and len(x.get('active',[]))==8 for x in statuses)
        w.coordinate(work,24,108,8)
        assert len(launches)==8,'Resume repeated completed synthetic workers'
    # Production worker function and all its algorithms are separately checked during metadata migration.
    assert '--parallel-shards' in (ROOT/'tools/launch_world.py').read_text()
    assert '$ParallelShards = 8' in (ROOT/'Start-World.ps1').read_text()
    report=dict(status='passed',actual_coordinator_peak_workers=peak,synthetic_shards_completed=8,
        completed_shards_reused_on_resume=8,explicit_8_and_12_override_old_4_slot_heuristic=True,
        auto_mode_retains_old_heuristic=True,invalid_values_rejected=True,production_bathymetry_not_run=True)
    real_atomic(ROOT/'reports/parallel-shards-tests.json',report)
    print(json.dumps(report,indent=2),flush=True)
finally:
    __import__('os').chdir(old_cwd)

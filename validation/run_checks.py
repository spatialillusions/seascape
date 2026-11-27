"""Run reusable checks in the installed, offline Windows environment."""
from pathlib import Path
import argparse, subprocess, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from portable_env import environment

CHECKS={
    'fingerprint':'validation/test_fingerprint.py',
    'deep':'validation/test_deep_fast.py',
    'water':'validation/check_selected_lake_domain.py',
    'status':'validation/test_atomic_and_skip_paths.py',
    'worker':'validation/test_skip_worker.py',
    'scheduler':'validation/test_parallel_shards.py',
    'assembly':'validation/test_world_assembly.py',
    'integration':'validation/test_world_integration.py',
    'sources':'validation/test_real_sources.py',
}
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checks',nargs='*',help='Names: '+', '.join(CHECKS))
    args=parser.parse_args()
    selected=args.checks or ['fingerprint','deep','water','status','worker','scheduler']
    for name in selected:
        if name not in CHECKS:parser.error('Unknown check: '+name)
    work=ROOT/'validation/check-run'
    env=environment(work)
    for name in selected:
        print('RUN_CHECK',name,flush=True)
        result=subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',str(ROOT/CHECKS[name])],env=env,cwd=ROOT)
        if result.returncode:raise SystemExit(result.returncode)
    print('ALL_CHECKS_PASSED '+', '.join(selected),flush=True)

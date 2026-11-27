from pathlib import Path
import json,os,sys,subprocess,time,hashlib
from portable_env import ROOT,environment
test=ROOT/'validation/encoder-replay'
if '--worker' not in sys.argv:
    env=environment(test);env.update(VECTOR_SIMPLIFICATION='0',VECTOR_SIMPLIFICATION_MAXZOOM='0',VECTOR_PRESERVE_TINY_POLYGONS='1',TIPPECANOE_MAX_THREADS='4')
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',__file__,'--worker',*sys.argv[1:]],env=env).returncode)
import contour_run,utils
invocation=json.loads((test/'invocation.json').read_text());label='new' if '--new' in sys.argv else 'old'
archive=test/(label+'.pmtiles');binary=ROOT/'source-archive/native-runtime-build/tippecanoe/tippecanoe.exe' if label=='new' else ROOT/'validation/encoder-recovery-before/runtime/cygwin/bin/tippecanoe.exe'
assert binary.is_file(),binary
run=utils.run_monitored
def use_binary(command,*args,**kwargs):
    command[0]=str(binary);run(command,*args,**kwargs)
utils.run_monitored=use_binary
started=time.monotonic()
try:
    if '--validate-only' not in sys.argv:
        contour_run._tippecanoe_run(invocation['layers'],invocation['minz'],invocation['maxz'],str(archive),invocation['variable_depth'])
        contour_run._filter_owned_subtree(str(archive),'4-15-3')
    else:assert archive.is_file() and (test/(label+'-result.json')).exists()
    expected=json.loads((test/'expected-ids.json').read_text());seen=contour_run._seen_ids(str(archive))
    missing={name:[key for key in ids if int(key) not in seen] for name,ids in expected.items()}
    assert not any(missing.values()),{k:len(v) for k,v in missing.items()}
    subprocess.run([str(ROOT/'runtime/pmtiles.exe'),'verify',str(archive)],check=True)
    from chart_validate import _validate
    product=_validate(str(archive),str(test/(label+'-profile.json')))
    report=dict(status='passed',encoder=label,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),elapsed_seconds=time.monotonic()-started,expected_feature_ids={k:len(v) for k,v in expected.items()},all_expected_ids_present=True,product=product)
except BaseException as error:
    report=dict(status='failed',encoder=label,error=str(error),elapsed_seconds=time.monotonic()-started)
    (test/(label+'-result.json')).write_text(json.dumps(report,indent=2));raise
(test/(label+'-result.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

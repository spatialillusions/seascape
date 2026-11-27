"""Fast follow-up checks against the completed regional integration artifact."""
from pathlib import Path
import ast,json,subprocess,os
from unittest.mock import patch
from portable_env import ROOT
import world_assembly as a,world_validate as v,contour_run

report=json.loads((ROOT/'reports/assembly-tests.json').read_text());assert report['status']=='passed'
work=ROOT/report['test_work'];archive=a.info(work,work/'state/store/bundle/vector.pmtiles')
expected=v.index_archive(work,archive)
(work/'assembly/validation-index.json').write_text('{"archive_sha256":"corrupt"}')
rebuilt=v.index_archive(work,archive)
assert rebuilt==expected
stamp=json.loads((work/'assembly/validation-index.receipt.json').read_text())
assert stamp['index_sha256']==a.digest(work/'assembly/validation-index.json')

fixture=ROOT/'validation/assembly-tests/progress-display';fixture.mkdir(exist_ok=True)
a.atomic_json(fixture/'status.json',dict(phase='assembly',assembly_step='Packaging',assembly_completed=1,assembly_total=3,
    active=['package-final'],parallel_jobs=8,completed_shards=4465,free_gb=100,
    job_details={'package-final':dict(stage_detail='Writing mapbundle',bytes_done=1024**3,bytes_total=2*1024**3)}))
shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
out=subprocess.run([str(shell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'Status.ps1'),'-WorkDir',str(fixture)],capture_output=True,text=True,check=True).stdout
for text in ['Assembly: Packaging','1 / 3 jobs completed','Active jobs: 1','Parallel limit: 8','1.00 / 2.00 GiB','4465']:assert text in out,(text,out)
print(out,flush=True)

tree=ast.parse((ROOT/'validation/assembly-before/repo/pipelines/contour_run.py').read_text())
node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_tippecanoe_run')
namespace=dict(contour_run.__dict__);namespace['_archive_metadata']=lambda p:{}
exec(compile(ast.Module(body=[node],type_ignores=[]),'<original encoder helper>','exec'),namespace)
with patch.object(contour_run.utils,'run_monitored') as call,patch.object(contour_run,'_archive_metadata',return_value={}):
    for variable in (False,True):
        namespace['_tippecanoe_run']([('ocean','fake.geojsons')],0,7,'fake.pmtiles',variable)
        old=call.call_args.args[0]
        contour_run._tippecanoe_run([('ocean','fake.geojsons')],0,7,'fake.pmtiles',variable)
        assert call.call_args.args[0]==old,'Original encoder defaults changed'
    contour_run._tippecanoe_run([('ocean','fake.geojsons')],0,7,'fake.pmtiles',False,maximum_tile_bytes=8*1024**2)
    cmd=call.call_args.args[0];assert cmd[cmd.index('--maximum-tile-bytes')+1]=='8388608'

report.update(validation_index_corruption_rebuilt=True,powershell_progress_display_checked=True,
              original_encoder_default_commands_unchanged=True,overview_cap_bytes=8*1024**2)
a.atomic_json(ROOT/'reports/assembly-tests.json',report)
print('CHECKPOINT_AND_PROGRESS_TESTS_PASSED',flush=True)

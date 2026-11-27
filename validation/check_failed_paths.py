from pathlib import Path
import json,os,subprocess,sys,hashlib
from portable_env import ROOT
import sitecustomize
work=ROOT/'work';test=ROOT/'validation/windows-namespace';test.mkdir(parents=True,exist_ok=True)
import world_build
frozen=json.loads((work/'plan.json').read_text())
if '--snapshot' in sys.argv:
    assert world_build.fingerprint()==frozen['fingerprint'],'Unexpected pre-existing code/input difference'
    receipts=list((work/'completed').glob('*.json'))
    for p in receipts:assert world_build.completed(work,p.stem,frozen)
    snapshot=test/'before';snapshot.mkdir(exist_ok=True)
    for p in [ROOT/'tools/sitecustomize.py',work/'plan.json',work/'preparation-fingerprint.json',*receipts]:
        target=snapshot/('sitecustomize.py' if p.suffix=='.py' else ('receipt-'+p.name if p.parent.name=='completed' else p.name))
        target.write_bytes(p.read_bytes())
    (test/'before.json').write_text(json.dumps(dict(fingerprint=frozen['fingerprint'],completed=len(receipts),sitecustomize_sha256=hashlib.sha256((ROOT/'tools/sitecustomize.py').read_bytes()).hexdigest(),cells=len(frozen['cells'])),indent=2))
    print('RECOVERY_SNAPSHOT_VALIDATED',len(receipts),len(frozen['cells']),flush=True);raise SystemExit(0)
source=work/'state/store/source/gebco/gebco_2026_n0.0_s-90.0_w-180.0_e-90.0_geotiff.tif';assert source.is_file()
folder=test/'scratch/merge/seascape-merge';folder.mkdir(parents=True,exist_ok=True)
listing=folder/'0-file-list.txt';listing.write_text(source.as_posix()+'\n')
vrt=folder/'0.vrt'
prefix='//?/'+folder.as_posix().replace('/seascape-merge','\\seascape-merge')
command=f'gdalbuildvrt -overwrite -input_file_list {prefix}/0-file-list.txt {prefix}/0.vrt'
result=subprocess.run(command,shell=True,capture_output=True,text=True)
(test/('command-before.json' if '--before' in sys.argv else 'command-after.json')).write_text(json.dumps(dict(command=command,normalized=sitecustomize.shell_paths(command),exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr),indent=2))
if '--before' in sys.argv:
    assert result.returncode!=0,'Expected old adapter to reproduce failure';print('ORIGINAL_FAILURE_REPRODUCED',flush=True);raise SystemExit(0)
assert result.returncode==0,result.stderr
import rasterio
with rasterio.open(vrt) as src:
    assert src.count>=1 and src.crs is not None
    sample=src.read(1,window=rasterio.windows.Window(0,0,16,16));assert sample.shape==(16,16)
cases={r'\\?\J:\folder\file.tif':'J:/folder/file.tif','//?/J:/folder\\file.tif':'J:/folder/file.tif',b'\\\\?\\J:\\folder\\file.tif':b'J:/folder/file.tif',r'\\?\UNC\server\share\file.tif':'//server/share/file.tif'}
for value,want in cases.items():assert sitecustomize.forward_path(value)==want,(value,sitecustomize.forward_path(value),want)
assert sitecustomize.shell_paths('echo "EPSG:3857"')=='echo "EPSG:3857"'
(ROOT/'reports/windows-namespace-regression.json').write_text(json.dumps(dict(status='passed',original_failure_reproduced=True,actual_source=str(source),gdalbuildvrt_passed=True,real_source_pixels_read=sample.size,path_cases=len(cases)),indent=2));print('NAMESPACE_REAL_SOURCE_REGRESSION_PASSED',flush=True)

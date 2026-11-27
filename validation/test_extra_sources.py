from pathlib import Path
import os,sys,subprocess,json,hashlib,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from portable_env import ROOT,environment
work=ROOT/'validation/extra-sources'
if '--worker' not in sys.argv:
    env=environment(work)
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',__file__,'--worker'],cwd=work/'state',env=env).returncode)
import offline_archive,config
records=offline_archive.records();checks=[]
for sid in ['uk_multibeam','litto3d_bretagne','great_lakes','dgm_w']:
    candidates=sorted([v for (s,k),v in records.items() if s==sid],key=lambda x:x[2]);url,raw,size=candidates[0]
    folder=Path('store/source')/sid;folder.mkdir(parents=True,exist_ok=True);(folder/'items.txt').write_text(url+'\n')
    surface=config.load_metadata(sid).get('offset_surface')
    if surface:
        Path('store/datum').mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/'support/datum'/f'{surface}.tif',Path('store/datum')/f'{surface}.tif')
    before=hashlib.file_digest(raw.open('rb'),'sha256').hexdigest()
    with (work/(sid+'.log')).open('w') as log:
        subprocess.run([sys.executable,'-u',str(ROOT/'repo/pipelines/source_prep.py'),sid,'2'],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([sys.executable,str(ROOT/'repo/pipelines/source_catalog.py'),sid,'--hash-recipe'],stdout=log,stderr=subprocess.STDOUT,check=True)
    assert hashlib.file_digest(raw.open('rb'),'sha256').hexdigest()==before
    files=json.loads((folder/'catalog.json').read_text())['properties']['seascape:files'];assert files
    checks.append(dict(source=sid,raw_bytes=size,registered_files=len(files),raw_unchanged=True))
    (work/'report.json').write_text(json.dumps(dict(status='running',checks=checks),indent=2))
    print('EXTRA_SOURCE_PASSED',sid,flush=True)
(work/'report.json').write_text(json.dumps(dict(status='passed',checks=checks),indent=2))

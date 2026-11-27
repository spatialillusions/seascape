"""Offline real-archive recipe tests, using separate bounded inventories."""
from pathlib import Path
import os,sys,json,subprocess,hashlib
from portable_env import ROOT,environment
WORK=ROOT/'validation/real-sources'
if '--worker' not in sys.argv:
    env=environment(WORK);env['LANDMASK']=(ROOT/'support/coastline/land.fgb').as_posix()
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',str(Path(__file__).resolve()),'--worker'],cwd=WORK/'state',env=env).returncode)
import offline_archive,rasterio,config
records=offline_archive.records();results=[]
cases=[('gldb',None),('lake_tahoe',None),('african_great_lakes',None),('kartverket_50m',2),('cudem_pacific_guam',1),('noaa_estuarine',1),('bodensee',None),('noaa_s102',2)]
for sid,limit in cases:
    assets=sorted([row for (source,key),row in records.items() if source==sid],key=lambda row:row[2])
    if limit:assets=assets[:limit]
    assert assets,sid
    folder=Path('store/source')/sid;folder.mkdir(parents=True,exist_ok=True)
    (folder/'items.txt').write_text('\n'.join(r[0] for r in assets)+'\n')
    before={str(row[1]):hashlib.sha256(row[1].read_bytes()).hexdigest() for row in assets}
    meta=config.load_metadata(sid);script='source_mirror.py' if meta.get('raw') else 'source_prep.py'
    command=[sys.executable,'-u',str(ROOT/'repo/pipelines'/script),sid]
    if not meta.get('raw'):command+=['2']
    log=WORK/(sid+'.log')
    with log.open('w') as output:
        result=subprocess.run(command,stdout=output,stderr=subprocess.STDOUT)
        if result.returncode:raise RuntimeError(f'{sid} prep failed; see {log}')
        subprocess.run([sys.executable,str(ROOT/'repo/pipelines/source_catalog.py'),sid,'--hash-recipe'],stdout=output,stderr=subprocess.STDOUT,check=True)
    for row in assets:assert hashlib.sha256(row[1].read_bytes()).hexdigest()==before[str(row[1])],'Raw archive mutated'
    catalog=json.loads((folder/'catalog.json').read_text())
    files=catalog['properties']['seascape:files'];assert files
    results.append(dict(source=sid,raw_assets=len(assets),registered_files=len(files),raw_sha256_unchanged=True))
    (WORK/'report.json').write_text(json.dumps(dict(status='running',checks=results),indent=2))
    print('REAL_RECIPE_PASSED',sid,len(files),flush=True)
(WORK/'report.json').write_text(json.dumps(dict(status='passed',checks=results),indent=2))

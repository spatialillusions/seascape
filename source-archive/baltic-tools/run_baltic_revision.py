"""Unattended Baltic v2 rebuild, validation, MapBundle packaging and review client.

Keeps the first deliverable unchanged in revisions/v1. No automatic planet build.
Prevent system idle sleep only while this job runs; the screen may turn off.
"""
from pathlib import Path
import ctypes,datetime,hashlib,json,os,shutil,socket,subprocess,sys,traceback
import run_chart

ROOT=Path('E:/seascape-build/baltic')
WORKSPACE=Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20')
OUT=WORKSPACE/'outputs/baltic-depth-v2'
REV=ROOT/'revisions/v2'
TOOLS=Path(__file__).parent
def call(command):
    print('RUN',command,flush=True)
    subprocess.run(command,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
def status(phase,**details):
    value=dict(revision='v2',phase=phase,scope='baltic',product='vector depth overlay',max_stored_zoom=13,updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**details)
    p=REV/'status.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2));os.replace(tmp,p)
    for p in [ROOT/'build-status.json',ROOT.parent/'build-status.json']:
        tmp=p.with_suffix('.revision-tmp');tmp.write_text(json.dumps(value,indent=2));os.replace(tmp,p)
    print(json.dumps(value),flush=True)
def main():
    import msvcrt
    lock=(ROOT/'revision-v2.lock').open('a+b')
    lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:raise SystemExit('A Baltic revision 2 controller is already active')
    REV.mkdir(parents=True,exist_ok=True)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        # Take this snapshot only once. A failed v2 retry must not relabel its
        # partially rebuilt state as the original pilot.
        v1=ROOT/'revisions/v1'
        if not (v1/'snapshot-complete.json').exists():
            status('preserving_original')
            v1.mkdir(exist_ok=True)
            for f in ['depth-baltic-z13.pmtiles','baltic-depth-z13.mapbundle','validated.json']:
                if (ROOT/f).exists():shutil.copy2(ROOT/f,v1/f)
            for kind in ['depare','contour']:
                shutil.copytree(ROOT/'state/store'/kind,v1/kind,dirs_exist_ok=True)
            for f in ['chart-validation.json','source-sounding-validation.json']:
                shutil.copy2(ROOT/'state'/f,v1/f)
            (v1/'snapshot-complete.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                'files':{f:dict(bytes=(v1/f).stat().st_size,sha256=hashlib.sha256((v1/f).read_bytes()).hexdigest()) for f in ['depth-baltic-z13.pmtiles','baltic-depth-z13.mapbundle']}},indent=2))
        marker=ROOT/'validated.json'
        if marker.exists():marker.unlink() # v1 is preserved; v2 still requires visual review
        OUT.mkdir(exist_ok=True)
        for f in ['index.html','serve.py','Start-client.ps1','Noto-Sans-OFL.txt','revision-comparison.html','fjallbacka-before.svg','fjallbacka-after.svg','fjallbacka-revision-comparison.png',
                  'coast-fix-comparison.html','coast-fix-before.svg','coast-fix-after.svg','coast-fix-comparison.png']:
            src=WORKSPACE/'outputs/baltic-depth'/f
            if src.exists():shutil.copy2(src,OUT/f)
        shutil.copytree(WORKSPACE/'outputs/baltic-depth/vendor',OUT/'vendor',dirs_exist_ok=True)
        # Separate review server: the original client remains on 8766.
        p=OUT/'serve.py';p.write_text(p.read_text().replace('8766','8768'))
        p=OUT/'Start-client.ps1';p.write_text(p.read_text().replace('8766','8768'))
        p=OUT/'index.html';p.write_text(p.read_text(encoding='utf-8').replace('<h1>Baltic depth overlay</h1>','<h1>Baltic depth overlay · revision 2</h1>').replace('<option value="20,59,5">','<option value="11.235,58.595,13">Fjällbacka smoothing review</option><option value="20,59,5">').replace("q.get('lon')||20","q.get('lon')||11.235").replace("q.get('lat')||59","q.get('lat')||58.595").replace("q.get('zoom')||5","q.get('zoom')||13"),encoding='utf-8')
        p.write_text(p.read_text(encoding='utf-8').replace('&gt;30 m / unknown','&gt;30 m').replace('Land is transparent.','Land and missing-depth areas are transparent.'),encoding='utf-8')
        hashes={str(p.relative_to(Path('E:/seascape'))):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('E:/seascape/pipelines').glob('*.py')}
        (REV/'code-hashes.json').write_text(json.dumps(hashes,indent=2))
        status('building',review_folder=str(OUT))
        call([sys.executable,'-u',str(TOOLS/'run_chart.py'),'--mode','baltic'])
        built=json.loads((ROOT/'build-status.json').read_text())
        if built['phase']=='stopped':
            status('stopped');return
        assert built['phase']=='built','The workflow did not publish a newly validated archive'
        status('checking_seams_and_source_soundings')
        base=run_chart.DOCKER+['run','--rm','--init','--cpus','4','--memory','16g']
        for source,dest in [(Path('E:/seascape'),'/app'),(ROOT/'state','/state'),(ROOT,'/result'),(TOOLS,'/tools')]:
            base+=['--mount',f'type=bind,source={run_chart.linux(source)},target={dest}']
        base+=['--mount','type=bind,source=/var/cache/seascape/baltic/masks,target=/masks,readonly',
               '-e','LANDMASK=/masks/land.fgb','-e','WATERMASK=/masks/water.fgb','-e','BBOX=9,53,31,66',
               '-e','CHART_OVERLAY=1','-e','MAX_CHILD_Z=13','-e','PYTHONPATH=/app/pipelines','-e','OPENBLAS_NUM_THREADS=1','-w','/state',run_chart.IMAGE]
        call(base+['python','/tools/check_baltic_revision.py'])
        logs=list((ROOT/'state/tmp/logs/depare').glob('*.log'))
        text='\n'.join(p.read_text(errors='replace') for p in logs)
        quality=dict(status='technical_checks_passed_visual_review_pending',
            chaikin_passes=text.count('chart smooth: pass '),
            unsmoothed_coverage_fallbacks=text.count('retained original'),
            note='Local topology guards preserve small features. Inspect the rendered Baltic result before planet generation.',
            coast_diagnosis=json.loads((WORKSPACE/'work/coast-diagnosis.json').read_text()),
            preview=json.loads((WORKSPACE/'work/chart-revision-preview.json').read_text()))
        (REV/'quality-report.json').write_text(json.dumps(quality,indent=2))
        assert quality['chaikin_passes']>0,'No production coverage received Chaikin smoothing'
        assert quality['unsmoothed_coverage_fallbacks']==0,'Production silently retained unsmoothed coverage'
        status('packaging',quality=quality)
        call([sys.executable,str(TOOLS/'package_baltic.py'),'--out',str(OUT),'--revision','v2'])
        # The official, unmodified MapBundle protocol must open the archive and
        # fetch real tiles at every test zoom, including the stored z13 leaves.
        check=base[:]
        index=check.index(run_chart.IMAGE)
        check[index:index]=['--mount',f'type=bind,source={run_chart.linux(WORKSPACE/"work/mapbundle-protocol")},target=/protocol']
        # Existing checker uses /result for the deliverable, so mount its output
        # at the expected location instead of modifying library/protocol code.
        mount_index=check.index(f'type=bind,source={run_chart.linux(ROOT)},target=/result')
        check[mount_index]=f'type=bind,source={run_chart.linux(OUT)},target=/result'
        call(check+['node','/protocol/check-baltic-bundle.mjs'])
        for f in ['quality-report.json','seam-validation.json','coastal-coverage-validation.json','status.json']:
            if (REV/f).exists():shutil.copy2(REV/f,OUT/f)
        for f in ['chart-validation.json','source-sounding-validation.json']:
            shutil.copy2(ROOT/'state'/f,OUT/f)
        status('ready_for_visual_review',mapbundle=str(OUT/'baltic-depth-z13.mapbundle'),review_url='http://127.0.0.1:8768/?lon=11.235&lat=58.595&zoom=13',planet_started=False)
        shutil.copy2(REV/'status.json',OUT/'status.json')
        (OUT/'README.txt').write_text('Baltic depth overlay, revision 2\n\nOpen Start-client.ps1, then choose Fjallbacka smoothing review.\nThe MapBundle can also be loaded into your own client.\n\nOriginal deliverable: E:/seascape-build/baltic/revisions/v1\nRevision status: E:/seascape-build/baltic/revisions/v2/status.json\nInspect quality-report.json and seam-validation.json.\nTechnical validation passed; visual review is still required before the planet build.\nLand remains transparent; beige in the comparison image is a test backdrop.\n',encoding='utf-8')
        # No validated.json marker until the user has reviewed this revision.
        with socket.socket() as probe:
            listening=probe.connect_ex(('127.0.0.1',8768))==0
        if not listening:
            log=(OUT/'server.log').open('a');err=(OUT/'server.errors.log').open('a')
            subprocess.Popen([sys.executable,'-u',str(OUT/'serve.py')],stdout=log,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
    except BaseException as error:
        status('needs_attention',error=str(error),traceback=traceback.format_exc());raise
    finally:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':main()

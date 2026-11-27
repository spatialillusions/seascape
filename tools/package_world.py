"""Package validated local depth vectors with local style/fonts/provenance."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,zipfile,time
from portable_env import ROOT

def package(work):
    work=Path(work).resolve();out=work/'output';out.mkdir(exist_ok=True)
    validation=json.loads((work/'state/chart-validation.json').read_text());assert validation['status']=='passed'
    audit=json.loads((work/'source-sounding-audit.json').read_text());assert audit['status']=='passed'
    style=json.loads((ROOT/'repo/style/chart-overlay.json').read_text())
    style.update(name='World depth overlay · S-4',metadata={'max_stored_zoom':13,'unknown_depth':'transparent','land':'transparent','water_domain':'Oceans, seas and source-supported large lakes'})
    config={'options':{'paths':{'styles':'styles','pmtiles':'data','fonts':'fonts'}},'data':{'depth':{'pmtiles':'depth.pmtiles'}},'styles':{'depth':{'style':'depth.json'}}}
    target=out/'world-depth.mapbundle';temporary=target.with_suffix('.mapbundle.part')
    archive=work/'state/store/bundle/vector.pmtiles'
    from atomic_files import atomic_json
    last=0
    def progress(stage,done,total):
        nonlocal last
        if (work/'STOP').exists():raise RuntimeError('Packaging stopped; completed assembly checkpoints retained')
        if shutil.disk_usage(work).free<40*1024**3:raise RuntimeError('Packaging reached free-space reserve')
        now=time.monotonic()
        if now-last>=2 or done==total:
            atomic_json(work/'assembly/progress/package-final.json',dict(stage_detail=stage,bytes_done=done,bytes_total=total),best_effort=True);last=now
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as bundle:
        bundle.writestr('config.json',json.dumps(config));bundle.writestr('styles/depth.json',json.dumps(style))
        with archive.open('rb') as source,bundle.open('data/depth.pmtiles','w',force_zip64=True) as destination:
            done=0;total=archive.stat().st_size;progress('Writing mapbundle',0,total)
            for block in iter(lambda:source.read(8*1024**2),b''):
                destination.write(block);done+=len(block);progress('Writing mapbundle',done,total)
        assets=ROOT/'source-archive/baltic-tools/assets'
        bundle.write(assets/'Noto-Sans-Regular-0-255.pbf','fonts/Noto Sans Regular/0-255.pbf')
        bundle.write(assets/'Noto-Sans-OFL.txt','licenses/Noto-Sans-OFL.txt')
        for src,name in [(work/'state/chart-validation.json','validation.json'),(work/'source-sounding-audit.json','source-sounding-validation.json'),
                         (work/'plan.json','build-plan.json'),
                         (ROOT/'support/coastline/conversion.json','coastline.json'),(ROOT/'reports/water-domain-policy.json','water-domain.json')]:
            bundle.write(src,'metadata/'+name)
        metadata={p.parent.name:json.loads(p.read_text()) for p in Path(os.environ.get('SOURCES_DIR',ROOT/'repo/sources')).glob('*/metadata.json')}
        bundle.writestr('metadata/source-metadata.json',json.dumps(metadata))
        for filename in ['selected-lakes.json','preflight.json']:
            if (work/filename).exists():bundle.write(work/filename,'metadata/'+filename)
        for path in sorted((ROOT/'support/datum').glob('*.json')):bundle.write(path,'metadata/datum/'+path.name)
        bundle.write(ROOT/'repo/LICENSE','licenses/seascape-LICENSE.txt')
    with zipfile.ZipFile(temporary) as bundle:
        done=0;total=sum(i.file_size for i in bundle.infolist());progress('Checking mapbundle CRC',0,total)
        for item in bundle.infolist():
            with bundle.open(item) as source:
                for block in iter(lambda:source.read(8*1024**2),b''):
                    done+=len(block);progress('Checking mapbundle CRC',done,total)
    os.replace(temporary,target)
    h=hashlib.sha256()
    with target.open('rb') as stream:
        done=0;total=target.stat().st_size;progress('Checksumming mapbundle',0,total)
        for chunk in iter(lambda:stream.read(8*1024**2),b''):
            h.update(chunk);done+=len(chunk);progress('Checksumming mapbundle',done,total)
    report=dict(file=target.name,bytes=target.stat().st_size,sha256=h.hexdigest(),format='MapBundle 2.0 / ZIP STORE',pmtiles=archive.relative_to(work).as_posix())
    atomic_json(out/'manifest.json',report);print(json.dumps(report),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);package(p.parse_args().work)

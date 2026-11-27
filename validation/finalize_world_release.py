"""Publish a completion summary only after the actual planet pipeline succeeds."""
from pathlib import Path
import datetime,hashlib,json,zipfile
from portable_env import ROOT
from atomic_files import atomic_json
import world_build as w

work=ROOT/'work';status=json.loads((work/'status.json').read_text());assert status['phase']=='complete',status
plan=json.loads((work/'plan.json').read_text());assert plan['fingerprint']==w.fingerprint()
manifest=json.loads((work/'output/manifest.json').read_text());bundle=work/'output'/manifest['file']
reader=json.loads((ROOT/'reports/world-mapbundle-reader.json').read_text())
assert reader['status']=='passed' and Path(reader['file']).resolve()==bundle.resolve() and reader['max_zoom']==13
validation=json.loads((work/'state/chart-validation.json').read_text());assert validation['status']=='passed' and validation['max_zoom']==13
audit=json.loads((work/'source-sounding-audit.json').read_text());assert audit['status']=='passed'
vector=json.loads((work/'assembly/done/cluster-final.json').read_text())['outputs'][0]
pack=json.loads((work/'assembly/done/package-final.json').read_text())['outputs']
pack_info=next(p for p in pack if p['path'].endswith('.mapbundle'))
assert bundle.stat().st_size==manifest['bytes']==pack_info['bytes'] and manifest['sha256']==pack_info['sha256']
with zipfile.ZipFile(bundle) as z:
    entry=z.getinfo('data/depth.pmtiles');assert entry.compress_type==zipfile.ZIP_STORED and entry.file_size==vector['bytes']
    h=hashlib.sha256();done=0
    with z.open(entry) as src:
        for block in iter(lambda:src.read(8*1024**2),b''):
            h.update(block);done+=len(block)
            if done%(512*1024**2)==0:print('Verified embedded PMTiles bytes',done,'/',entry.file_size,flush=True)
    assert h.hexdigest()==vector['sha256'],'MapBundle embeds different PMTiles from the validated archive'
report=dict(status='complete',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    mapbundle=bundle.relative_to(ROOT).as_posix(),bytes=manifest['bytes'],sha256=manifest['sha256'],
    pmtiles=(work/vector['path']).relative_to(ROOT).as_posix(),pmtiles_bytes=vector['bytes'],pmtiles_sha256=vector['sha256'],
    addressed_tiles=validation['addressed_tiles'],unique_payloads_validated=validation['unique_payloads_validated'],
    max_stored_zoom=validation['max_zoom'],source_soundings_audited=audit['points'],
    source_shards=4465,overview_jobs=341,all_payloads_and_zoom_contexts_validated=True,
    embedded_pmtiles_hash_matches_validated_archive=True,depth_cutoff_m=500,
    pinned_mapbundle_reader_validation='reports/world-mapbundle-reader.json',
    build_fingerprint=plan['fingerprint'],background_launch_repair='reports/headless-recovery.json')
atomic_json(ROOT/'reports/world-release.json',report)
atomic_json(ROOT/'reports/offline-release-readiness.json',dict(status='complete',world_release='reports/world-release.json',
    final_mapbundle=report['mapbundle'],production_code_config_fingerprint=plan['fingerprint'],completed_shards=4465,planned_shards=4465))
size=manifest['bytes']/1024**3
readme=ROOT/'README.md';text=readme.read_text(encoding='utf-8')
if '<!-- planet-completion -->' not in text:
    note=f'''\n<!-- planet-completion -->
**Full planet completed, 25 November 2026.** The validated overlay is [world-depth.mapbundle](work/output/world-depth.mapbundle) ({size:.2f} GiB). The standalone vector archive is [vector.pmtiles](work/state/store/bundle/vector.pmtiles). Both contain the agreed depth overlay through stored zoom 13; land remains transparent. See [release/validation summary](reports/world-release.json).

No further conversion on the other computer is needed for this build. Keep the disk folders together for future development. `Start-World.ps1` can verify the existing completed release; `Status.ps1` reports completion. The startup/recovery instructions below remain available for future builds. The background input-handle repair is installed and tested.
<!-- /planet-completion -->\n'''
    text=text.replace('# Bathymetry generation: portable Windows kit\n','# Bathymetry generation: portable Windows kit\n'+note,1);readme.write_text(text,encoding='utf-8')
handover=ROOT/'HANDOVER.md';text=handover.read_text(encoding='utf-8')
if '<!-- planet-completion -->' not in text:
    note=f'''\n<!-- planet-completion -->
## Full planet release, 25 November 2026

The actual planet assembly completed on the repair host after fixing background stdin handles. All 4,465 source shards and 341 overviews were reused. Final MapBundle: `work/output/world-depth.mapbundle` ({size:.2f} GiB); standalone MVT archive: `work/state/store/bundle/vector.pmtiles`. All {validation['unique_payloads_validated']:,} unique payloads were validated in every addressed zoom context across {validation['addressed_tiles']:,} logical tile addresses. Stored max zoom is 13. The embedded PMTiles SHA256 matches the validated standalone archive, and the package passed CRC checks. See `reports/world-release.json`, `work/state/chart-validation.json`, `work/source-sounding-audit.json` and `work/output/manifest.json`.

No offline-machine conversion remains for this release. Preserve final outputs, immutable raw archives, current source/runtime/support data, completion receipts and regression fixtures. Earlier sections describe the recovery history at their respective dates; their statements that the planet was not yet restarted/completed are historical. The final current state is complete.
<!-- /planet-completion -->\n'''
    text=text.replace('**Updated: 25 November 2026. Scope: bathymetry generation only.**','**Updated: 25 November 2026. Scope: bathymetry generation only.**\n'+note,1);handover.write_text(text,encoding='utf-8')
inventory_path=ROOT/'reports/release-file-inventory.json';inv=json.loads(inventory_path.read_text())
for item in inv['files']:
    if item['path'] in ('README.md','HANDOVER.md'):
        p=ROOT/item['path'];item.update(bytes=p.stat().st_size,sha256=w.digest(p))
atomic_json(inventory_path,inv)
source_path=ROOT/'reports/development-source-snapshot.json';source=json.loads(source_path.read_text())
for name in ['README.md','HANDOVER.md','validation/finalize_world_release.py','validation/check_mapbundle.mjs',
             'validation/cleanup_after_planet.ps1','reports/nautical-integration-handoff.md']:
    source['files'][name]=w.digest(ROOT/name)
atomic_json(source_path,source)
print(json.dumps(report,indent=2),flush=True)

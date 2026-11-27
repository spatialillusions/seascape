"""Package only the depth overlay, style, numeric glyphs and provenance as MapBundle 2."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import urllib.request
import zipfile
import argparse

ROOT = Path('E:/seascape-build/baltic')
WORKSPACE = Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20')
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,default=WORKSPACE/'outputs/baltic-depth')
parser.add_argument('--revision',default='original')
args=parser.parse_args()
OUT = args.out.resolve()
OUT.mkdir(parents=True, exist_ok=True)
archive = ROOT / 'depth-baltic-z13.pmtiles'
validation = json.loads((ROOT / 'state/chart-validation.json').read_text())
assert validation['status'] == 'passed'
sounding_audit=json.loads((ROOT/'state/source-sounding-validation.json').read_text())
assert sounding_audit['status']=='passed'
expected={p.stem for p in (ROOT/'state/store/soundings').glob('*.geojsons') if p.stat().st_size}
assert {item['stem'] for item in sounding_audit['tiles']}==expected, 'Repeat sounding audit after all tiles finish'
style = json.loads(Path('E:/seascape/style/chart-overlay.json').read_text())
style.update(name='Baltic depth overlay · S-4', center=[20,59], zoom=5, metadata={
    'bounds':[9,53,31,66], 'max_stored_zoom':13, 'land':'transparent', 'unknown_depth':'transparent', 'white_fill':'known depths beyond 30m',
    'fill_colours':'Sampled screen RGB from the S-4 illustration; not an IHO normative RGB definition'})
style['sources']['depth']['bounds'] = [9,53,31,66]
font_name = 'fonts/Noto Sans Regular/0-255.pbf'
assets=Path(__file__).parent/'assets'
font=(assets/'Noto-Sans-Regular-0-255.pbf').read_bytes()
license_path = OUT/'Noto-Sans-OFL.txt'
if not license_path.exists():
    shutil.copyfile(assets/'Noto-Sans-OFL.txt',license_path)
config = {'options':{'paths':{'styles':'styles','pmtiles':'data','fonts':'fonts'}},
          'data':{'depth':{'pmtiles':'depth.pmtiles'}},'styles':{'depth':{'style':'depth.json'}}}
provenance = json.loads((ROOT/'provenance.json').read_text())
provenance.update(product='Baltic vector depth overlay', max_stored_zoom=13,
                  revision=args.revision,
                  white_fill='Known 30m-and-deeper sea depth bands only; unknown data, land and inland waters remain transparent',
                  source_metadata={p.name:json.loads((p/'metadata.json').read_text()) for p in (ROOT/'sources').iterdir() if p.is_dir()},
                  contour_levels_low=[5,30,50,100,200,300,400,500],
                  contour_levels_high=[2,5,10,20,30,50,100,200,300,400,500],
                  sources_attribution=['GEBCO Compilation Group / BODC: public domain',
                     'EMODnet Bathymetry Consortium: CC BY 4.0',
                     'OpenStreetMap contributors (land and water masks): ODbL'],
                  soundings='Unblurred normalized mosaic samples; displayed labels rounded toward shallower depths',
                  limitations='Source resolution and vertical reference vary. This derived overlay is not an official nautical chart.',
                  validation=validation,source_sounding_audit=sounding_audit)
if args.revision!='original':
    provenance.update(smoothing='Water-normalized Gaussian (shallow sigma 1.5 source pixels, deep 4); significant compact shoal maxima retained; two shared-chain Chaikin passes with local topology protection',
                      coast_boundary='Derived 0 m shoreline boundary uses a -0.01 m computational tie-break so flat datum is classified as shallow water, followed by exact vector sea clipping; this is not a measured sounding')
    quality=ROOT/'revisions'/args.revision/'quality-report.json'
    if quality.exists():provenance['quality_report']=json.loads(quality.read_text())
target = OUT/'baltic-depth-z13.mapbundle'
temporary = target.with_suffix('.mapbundle.part')
with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as bundle:
    bundle.writestr('config.json',json.dumps(config,indent=2))
    bundle.write(archive,'data/depth.pmtiles')
    bundle.writestr('styles/depth.json',json.dumps(style,indent=2))
    bundle.writestr(font_name,font)
    bundle.write(license_path,'licenses/Noto-Sans-OFL.txt')
    bundle.writestr('provenance.json',json.dumps(provenance,indent=2))
    bundle.write(ROOT/'state/chart-validation.json','validation.json')
    bundle.write(ROOT/'state/source-sounding-validation.json','source-sounding-validation.json')
with zipfile.ZipFile(temporary) as bundle:
    assert all(f.compress_type==zipfile.ZIP_STORED for f in bundle.infolist())
    assert bundle.testzip() is None
os.replace(temporary,target)
shutil.copyfile(target,ROOT/target.name)
sha=hashlib.sha256()
with target.open('rb') as f:
    for chunk in iter(lambda:f.read(8*1024**2),b''):sha.update(chunk)
(OUT/'bundle-manifest.json').write_text(json.dumps(dict(file=target.name,bytes=target.stat().st_size,
    sha256=sha.hexdigest(),format='MapBundle 2.0 / ZIP STORE',overlay_only=True),indent=2))
print(target,target.stat().st_size,sha.hexdigest(),flush=True)

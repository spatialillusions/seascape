"""Crop existing archived grids for an isolated Baltic pilot; never change raw originals."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import zipfile

ROOT = Path('E:/seascape-build/baltic')
WORK = Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20/work')
IMAGE = 'ghcr.io/openwatersio/seascape@sha256:5d773453e3218a0fcb10f9f7c6cf981a215f8341294f63b91c5ca18c86f9d078'
ROOT.mkdir(exist_ok=True)
(ROOT / 'inputs').mkdir(exist_ok=True)
db = sqlite3.connect('file:E:/seascape-data/manifest.sqlite?mode=ro', uri=True)
rows = db.execute("SELECT url,path,sha256 FROM assets WHERE source='emodnet'").fetchall()
selected = [r for r in rows if any('/' + name + '_2024.' in r[0] for name in ['C5','C6','C7','D5','D6','D7'])]
assert len(selected) == 6, selected

def extract(row):
    url, path, sha = row
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.tif')]
        assert len(names) == 1
        info = z.getinfo(names[0]); dest = ROOT / 'inputs' / Path(names[0]).name
        if not dest.exists() or dest.stat().st_size != info.file_size:
            part = dest.with_suffix('.tif.part')
            with z.open(names[0]) as src, part.open('wb') as out:
                shutil.copyfileobj(src, out, 8 * 1024**2)
            os.replace(part, dest)
        print('Extracted', dest.name, dest.stat().st_size, flush=True)
    return dict(url=url, archive=path, archive_sha256=sha, extracted=str(dest))

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    provenance = list(pool.map(extract, selected))
(ROOT / 'inputs/emodnet-files.txt').write_text(''.join('/pilot/inputs/' + Path(r['extracted']).name + '\n' for r in provenance))
container = ['wsl','-d','Ubuntu','-u','root','--exec','docker','run','--rm','--init','--cpus','2','--memory','4g',
             '--mount','type=bind,source=/mnt/e/seascape-build/baltic,target=/pilot',
             '--mount','type=bind,source=/mnt/c/Users/mbc/Documents/Codex/2026-11-02/can-x20/work,target=/checks,readonly',IMAGE]
def run(args):
    subprocess.run(container + args, check=True)
if not (ROOT / 'inputs/emodnet-baltic.tif').exists():
    run(['gdalbuildvrt','-overwrite','-a_srs','EPSG:4326','-input_file_list','/pilot/inputs/emodnet-files.txt','/pilot/inputs/emodnet.vrt'])
    run(['gdal_translate','-projwin','8','67','32','52','-co','TILED=YES','-co','COMPRESS=ZSTD','-co','BIGTIFF=IF_SAFER',
         '/pilot/inputs/emodnet.vrt','/pilot/inputs/emodnet-baltic.tif'])
if not (ROOT / 'inputs/gebco-baltic.tif').exists():
    source = WORK / 'depth-test/gebco_2026_n90.0_s0.0_w0.0_e90.0_geotiff.tif'
    assert source.exists(), source
    run(['gdal_translate','-projwin','8','67','32','52','-co','TILED=YES','-co','COMPRESS=ZSTD',
         '/checks/depth-test/' + source.name,'/pilot/inputs/gebco-baltic.tif'])
    original = db.execute("SELECT url,path,sha256 FROM assets WHERE source='gebco'").fetchone()
    provenance.append(dict(url=original[0],archive=original[1],archive_sha256=original[2],extracted=str(source)))
for sid in ['emodnet','gebco']:
    descriptor = ROOT / 'sources' / sid
    descriptor.mkdir(parents=True, exist_ok=True)
    meta = json.loads((Path('E:/seascape/sources') / sid / 'metadata.json').read_text())
    meta.pop('unpack', None)
    meta['pilot_crop'] = '8,52,32,67; values retained at original raster grid; output scope 9,53,31,66'
    (descriptor / 'metadata.json').write_text(json.dumps(meta, indent=2))
    url = 'file:///pilot/' + sid + '-baltic.tif'
    (descriptor / 'file_list.txt').write_text(url + '\n')
    store = ROOT / 'state/store/source' / sid
    (store / 'raw').mkdir(parents=True, exist_ok=True)
    (store / 'items.txt').write_text(url + '\n')
    destination = store / 'raw' / hashlib.sha256(url.encode()).hexdigest()[:16]
    if not destination.exists():
        os.link(ROOT / 'inputs' / (sid + '-baltic.tif'), destination)
(ROOT / 'provenance.json').write_text(json.dumps(dict(sources=provenance, bbox=[9,53,31,66], crop=[8,52,32,67]), indent=2))
print('Baltic pilot inputs ready', flush=True)

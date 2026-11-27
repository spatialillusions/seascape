from pathlib import Path
import shutil,json,hashlib,urllib.request,zipfile,io
root=Path('D:/seascape-world')
shutil.copytree('E:/seascape',root/'repo',dirs_exist_ok=True,
                ignore=shutil.ignore_patterns('.git','.venv','node_modules','store','build','__pycache__','.snakemake'))
paths=[p for p in (root/'repo/pipelines').glob('*.py')]+[root/'repo/Snakefile',root/'repo/pipelines/build.smk']
(root/'reports/source-snapshot.json').write_text(json.dumps({str(p.relative_to(root/'repo')):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},indent=2))
url='https://github.com/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Windows_x86_64.zip'
data=urllib.request.urlopen(url).read()
with zipfile.ZipFile(io.BytesIO(data)) as archive:
    for f in archive.namelist():
        if f.endswith('pmtiles.exe'):(root/'runtime/pmtiles.exe').write_bytes(archive.read(f))
print('Code snapshot and Windows PMTiles CLI ready',flush=True)

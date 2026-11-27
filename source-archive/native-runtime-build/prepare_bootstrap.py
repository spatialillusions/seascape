from pathlib import Path
import tarfile,zipfile,sqlite3,json,hashlib,urllib.request
work=Path(__file__).resolve().parent
root=Path('D:/seascape-world')
with tarfile.open(work/'micromamba-win64.tar.bz2') as archive:
    member=next(m for m in archive if m.name.endswith('micromamba.exe'))
    if not (root/'tools/micromamba.exe').exists():
        (root/'tools/micromamba.exe').write_bytes(archive.extractfile(member).read())
with tarfile.open(work/'tippecanoe-0badb242.tar.gz') as archive:
    for m in archive:
        parts=Path(m.name).parts[1:]
        if not parts or parts[0] in ('tests','.github') or not m.isfile():continue
        dest=(work/'tippecanoe'/Path(*parts)).resolve()
        if not dest.is_relative_to(work.resolve()):raise ValueError('Unsafe source archive member')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(archive.extractfile(m).read())
conn=sqlite3.connect('file:D:/seascape-data/manifest.sqlite?mode=ro',uri=True)
rows=conn.execute('SELECT source,url,path,status,bytes,sha256 FROM assets').fetchall()
result={'assets':len(rows),'complete':sum(r[3]=='complete' for r in rows),
        'bytes':sum(r[4] or 0 for r in rows),'sources':len({r[0] for r in rows}),
        'missing':[],'wrong_size':[],'stored_path_examples':[r[2] for r in rows[:3]]}
for sid,url,stored,status,size,sha in rows:
    p=Path(stored.replace('\\','/'))
    parts=p.parts
    if 'raw' not in parts:
        result['missing'].append({'source':sid,'path':stored,'reason':'no raw-relative archive path'});continue
    p=Path('D:/seascape-data').joinpath(*parts[parts.index('raw'):])
    if not p.is_file():result['missing'].append(str(p))
    elif p.stat().st_size!=size:result['wrong_size'].append(str(p))
(root/'reports/archive-audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ['missing','wrong_size']}),flush=True)
print('missing',len(result['missing']),'wrong_size',len(result['wrong_size']),flush=True)

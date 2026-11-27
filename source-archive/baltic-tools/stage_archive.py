"""Seed a separate build store from the completed, frozen raw-data archive."""
from pathlib import Path
import sqlite3,json,os,time,urllib.parse,hashlib
ROOT=Path('E:/seascape-build')
STATE=ROOT/'state'
ARCHIVE=Path('E:/seascape-data')
REPO=Path('E:/seascape')
c=sqlite3.connect(ARCHIVE/'manifest.sqlite')
rows=c.execute('SELECT source,url,path,status,bytes,sha256 FROM assets ORDER BY source,url').fetchall()
assert all(r[3]=='complete' for r in rows),'Archive has incomplete files'
done=0;summary={}
for sid in sorted({r[0] for r in rows}):
    data=[r for r in rows if r[0]==sid]
    meta=json.loads((REPO/'sources'/sid/'metadata.json').read_text())
    root=STATE/'store/source'/sid
    (root/'raw').mkdir(parents=True,exist_ok=True)
    (root/'items.txt').write_text(''.join(r[1]+'\n' for r in data),encoding='utf-8')
    for _,url,original,_,size,digest in data:
        original=Path(original)
        assert original.resolve().is_relative_to((ARCHIVE/'raw').resolve())
        assert original.is_file() and original.stat().st_size==size,(sid,str(original))
        if meta.get('raw'):
            key=urllib.parse.unquote(urllib.parse.urlsplit(url).path.lstrip('/'))
            dest=root/'objects'/key
        else:
            dest=root/'raw'/hashlib.sha256(url.encode()).hexdigest()[:16]
        assert dest.resolve().is_relative_to(root.resolve()),'Unsafe destination path'
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():os.link(original,dest)
        assert os.path.samefile(original,dest),'Existing build input is not the archived file'
        done+=1
    summary[sid]={'files':len(data),'bytes':sum(r[4] for r in data)}
    print('Staged',sid,len(data),'files;',done,'of',len(rows),flush=True)
    (ROOT/'staging-status.json').write_text(json.dumps({'phase':'staging','files':done,'sources':summary},indent=2))
(ROOT/'staging-status.json').write_text(json.dumps({'phase':'staged','files':done,'sources':summary,'total_bytes':sum(r[4] for r in rows)},indent=2))
print('Archive staging complete; originals retained. Raw/staged transforms must continue to replace files atomically.',flush=True)

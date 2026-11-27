from pathlib import Path
import sqlite3,tarfile,json,hashlib
root=Path('D:/seascape-data')
conn=sqlite3.connect(root.joinpath('manifest.sqlite').as_uri()+'?mode=ro',uri=True)
row=conn.execute('SELECT path,bytes,status FROM assets WHERE source=?',('gldb',)).fetchone()
assert row and row[2]=='complete'
parts=Path(row[0].replace('\\','/')).parts
archive=root.joinpath(*parts[parts.index('raw'):]);assert archive.stat().st_size==row[1]
matches=[]
with tarfile.open(archive,'r:*') as tar:
    for member in tar:
        if member.isfile() and member.size<2*1024**2 and member.name.lower().endswith(('.txt','.dat','.csv')):
            content=tar.extractfile(member).read().decode('utf-8',errors='replace')
            for line in content.splitlines():
                if any(term in line.lower() for term in ['vanern','vattern','vänern','vättern','caspian']):
                    matches.append(dict(member=member.name,line=line))
report=dict(source='gldb',archive=str(archive),bytes=row[1],sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),inventory_matches=matches,
            native_grid_arcseconds=30,reference='Depth below local lake surface; actual variable-depth components only. No modeled means/default fills.',
            caspian='Inclusion requested; genuine source coverage and lake-level normalization must be verified separately.')
Path('D:/seascape-world/reports/lake-source-audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)

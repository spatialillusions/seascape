import json,sqlite3
from pathlib import Path
repo=Path('D:/seascape-world/repo')
c=sqlite3.connect('file:D:/seascape-data/manifest.sqlite?mode=ro',uri=True)
out=[]
for sid,count,size in c.execute('select source,count(*),sum(bytes) from assets group by source order by sum(bytes) desc'):
 meta=json.loads((repo/'sources'/sid/'metadata.json').read_text())
 out.append(dict(source=sid,assets=count,bytes=size,raw=meta.get('raw'),unpack=meta.get('unpack'),datum=meta.get('offset_surface')))
print(json.dumps(out,indent=2))
Path('D:/seascape-world/reports/source-inventory.json').write_text(json.dumps(out,indent=2))

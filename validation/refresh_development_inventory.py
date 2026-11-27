from pathlib import Path
import hashlib,json,datetime
root=Path(__file__).resolve().parent.parent
p=root/'reports/development-source-snapshot.json';report=json.loads(p.read_text())
files=report['files']
for folder in [root/'tools',root/'repo/pipelines',root/'validation']:
    for path in folder.glob('*.py'):files[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
for path in list(root.glob('*.ps1'))+[root/'README.md',root/'HANDOVER.md']:
    files[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
report['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
p.write_text(json.dumps(report,indent=2));print('DEVELOPMENT_INVENTORY_REFRESHED',len(files))

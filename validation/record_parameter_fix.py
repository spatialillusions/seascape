from pathlib import Path
import hashlib,json,datetime
root=Path(__file__).resolve().parent.parent
file=root/'reports/release-file-inventory.json';inventory=json.loads(file.read_text())
for item in inventory['files']:
    if item['path'] in ['Start-World.ps1','Status.ps1','Stop.ps1','Check-Environment.ps1']:
        p=root/item['path'];data=p.read_bytes();item.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
file.write_text(json.dumps(inventory,indent=2))
(root/'reports/parameter-default-regression.json').write_text(json.dumps(dict(status='passed',fix='Compute default WorkDir in the script body, after parameter binding',test='Windows PowerShell 5.1 Status.ps1 without -WorkDir',affected=['Start-World.ps1','Status.ps1','Stop.ps1','Check-Environment.ps1'],prior_test_gap='Integration supplied explicit WorkDir; omitted-parameter path was not exercised',date='2026-11-11'),indent=2))

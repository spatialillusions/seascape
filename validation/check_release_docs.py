from pathlib import Path
import json,re,py_compile
root=Path(__file__).resolve().parent.parent
missing=[];checked=[]
for name in ['README.md','HANDOVER.md']:
    text=(root/name).read_text(encoding='utf-8')
    for target in re.findall(r'\]\(([^)]+)\)',text):
        if target.startswith(('http:','https:','#')):continue
        path=root/target.split('#')[0]
        checked.append(str(path))
        if not path.exists():missing.append(str(path))
assert not missing,missing
compiled=0
for folder in [root/'repo/pipelines',root/'tools']:
    for file in folder.glob('*.py'):
        # Compile without creating cache files or changing the frozen input tree.
        compile(file.read_bytes(),str(file),'exec');compiled+=1
for file in (root/'support/datum').glob('*.json'):json.loads(file.read_text())
assert json.loads((root/'reports/water-domain-policy.json').read_text())['status'].startswith('implemented')
report=dict(status='passed',local_links=len(checked),missing=missing,python_files_compiled=compiled)
(root/'reports/documentation-check.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

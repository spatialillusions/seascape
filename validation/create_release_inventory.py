from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'tools'))
import psutil,rasterio,pyogrio,shapely,scipy
files=list((root/'runtime').rglob('*'))
files=[p for p in files if p.is_file() and p.suffix.lower() in ['.exe','.dll','.pyd','._pth']]
files+=list((root/'tools').glob('*.py'))+list((root/'repo/pipelines').glob('*.py'))+list(root.glob('*.ps1'))
files+=[p for p in (root/'repo/sources').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
files+=[root/'README.md',root/'HANDOVER.md',root/'repo/style/chart-overlay.json']
records=[]
for p in sorted(set(files)):
    with p.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    records.append(dict(path=p.relative_to(root).as_posix(),bytes=p.stat().st_size,sha256=digest))
loaded=[];security_injected=[]
for mapping in psutil.Process().memory_maps():
    path=Path(mapping.path)
    if path.suffix.lower() not in ['.dll','.pyd']:continue
    if path.is_relative_to(root):continue
    if str(path).lower().startswith('c:\\windows\\'):continue
    if str(path).lower().startswith('c:\\programdata\\microsoft\\windows defender\\platform\\') and path.name.lower()=='mpoav.dll':
        security_injected.append(str(path));continue
    loaded.append(str(path))
assert not loaded,'Unexpected external scientific runtime dependency: '+repr(loaded)
report=dict(status='passed',files=records,file_count=len(records),unexpected_loaded_dlls=loaded,host_antimalware_injected=security_injected,
            scope='Portable binaries and active application/source recipes; docs; excludes immutable raw archive and archived prototypes')
(root/'reports/release-file-inventory.json').write_text(json.dumps(report,indent=2))
print('RELEASE_INVENTORY_PASSED',len(records),flush=True)

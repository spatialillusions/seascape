from pathlib import Path
import ast,hashlib,json,re
root=Path(__file__).resolve().parent.parent
tools=['portable_env.py','sitecustomize.py','offline_archive.py','offline_preflight.py','launch_world.py','world_build.py','prepare_selected_lakes.py','package_world.py']
files=[root/'tools'/name for name in tools]+list((root/'repo/pipelines').glob('*.py'))
bad=[]
for path in files:
    tree=ast.parse(path.read_bytes(),str(path))
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.match(r'^[a-zA-Z]:[\\/]',node.value):
            bad.append(dict(file=path.relative_to(root).as_posix(),line=node.lineno,path=node.value))
for path in root.glob('*.ps1'):
    if re.search(r'''['"][a-zA-Z]:[\\/]''',path.read_text()):bad.append(dict(file=path.name,path='absolute drive literal'))
pth=root/'runtime/python/python313._pth'
assert not re.search(r'(?m)^[a-zA-Z]:[\\/]',pth.read_text())
assert not bad,bad
relocated=root/'reports/relocated-startup-tests.json';assert json.loads(relocated.read_text())['status']=='passed'
testkit=Path(json.loads(relocated.read_text())['kit'])
different=[]
for file in [root/'tools'/name for name in tools]+list(root.glob('*.ps1'))+[root/'repo/pipelines/source_fetch.py']:
    peer=testkit/file.relative_to(root)
    if peer.read_bytes()!=file.read_bytes():different.append(str(file))
assert not different,('Tested relocated code differs',different)
result=dict(status='passed',python_modules_scanned=len(files),absolute_drive_path_literals=bad,embedded_python_paths_relative=True,
            relocated_executable_code_matches=True,historical_provenance_paths='Retained as records, not execution paths')
(root/'reports/portable-path-audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

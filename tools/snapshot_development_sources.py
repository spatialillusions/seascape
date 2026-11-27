"""Preserve development sources without replacing the native working tree."""
from pathlib import Path
import shutil,json,hashlib,subprocess,datetime
root=Path('D:/seascape-world');dest=root/'source-archive';dest.mkdir(exist_ok=True)
ignored=shutil.ignore_patterns('.venv','node_modules','store','build','dist','__pycache__','.snakemake','.git')
shutil.copytree('E:/seascape',dest/'seascape-linux-snapshot',dirs_exist_ok=True,ignore=ignored)
shutil.copytree('E:/seascape-build/tools',dest/'baltic-tools',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
shutil.copytree('D:/nautical-charts/vendor/maplibre-mapbundle-protocol-93aeebe7ac623c7a5fe4284f601599df8e283b6b',dest/'mapbundle-protocol',dirs_exist_ok=True,ignore=shutil.ignore_patterns('node_modules','.git'))
shutil.copytree('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20/work/windows-port',dest/'native-runtime-build',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
work=Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20/work')
archive=dest/'development-scripts';archive.mkdir(exist_ok=True)
for path in work.iterdir():
    if path.is_file() and path.suffix.lower() in ['.py','.ps1','.js','.json','.html','.svg','.md','.txt']:
        shutil.copy2(path,archive/path.name)
if not (root/'repo/.git').exists():shutil.copytree('E:/seascape/.git',root/'repo/.git')
commit=subprocess.check_output(['git','-C','E:/seascape','rev-parse','HEAD'],text=True).strip()
records={}
for folder in [root/'repo/pipelines',root/'tools',dest]:
    for path in folder.rglob('*'):
        if path.is_file() and path.suffix.lower() in ['.py','.ps1','.js','.ts','.cpp','.c','.hpp','.h','.smk','.md','.json']:
            records[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
(root/'reports/development-source-snapshot.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),upstream_commit=commit,upstream='https://github.com/openwatersio/seascape.git',native_tree='repo',note='Native changes are uncommitted and differ intentionally from the Linux reference snapshot. Keep repo AND tools when moving development.',files=records),indent=2))
print('DEVELOPMENT_SOURCES_SNAPSHOTTED',len(records),flush=True)

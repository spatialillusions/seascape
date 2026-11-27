from pathlib import Path
import subprocess,os,shutil,json,hashlib
source=Path(__file__).resolve().parent/'tippecanoe'
dest=Path('D:/seascape-world/runtime/cygwin/bin')
env=os.environ.copy();env['PATH']='C:/cygwin64/bin;'+env['PATH']
files=set()
for name in ['tippecanoe','tippecanoe-decode','tippecanoe-enumerate']:
 p=source/(name+'.exe')
 if not p.is_file():raise FileNotFoundError(p)
 files.add(p)
 out=subprocess.check_output(['C:/cygwin64/bin/cygcheck.exe',str(p)],env=env,text=True,errors='replace')
 for line in out.splitlines():
  q=Path(line.strip())
  if q.is_file() and q.parent==Path('C:/cygwin64/bin'):files.add(q)
for p in files:shutil.copy2(p,dest/p.name)
Path('D:/seascape-world/reports/tippecanoe-build.json').write_text(json.dumps(dict(
 source='https://github.com/felt/tippecanoe/tree/0badb242bea6f77c8e388898868801f3f3a9088b',
 orphan_hole_fix='remove_ring_and_points instead of throwing, matching the Linux image',
 cygwin_build_flags='-D_GNU_SOURCE -std=c++17 -O3; make -j2',
 files={p.name:hashlib.sha256((dest/p.name).read_bytes()).hexdigest() for p in files}),indent=2))
print('PORTABLE_TIPPECANOE_BUNDLED',flush=True)

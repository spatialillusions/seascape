from pathlib import Path
import subprocess,os,shutil,json
dest=Path('D:/seascape-world/runtime/cygwin/bin');dest.mkdir(parents=True,exist_ok=True)
env=os.environ.copy();env['PATH']='C:/cygwin64/bin;'+env['PATH']
names='bash sh cat mkdir mv cp ln rm sort head tail sed awk gawk find grep unzip tar gzip ls chmod dirname basename tee env pwd df du touch which printf seq wc tr readlink xargs uname true false sleep'.split()
source=Path('C:/cygwin64/bin')
files=set();missing=[]
for n in names:
 p=source/(n+'.exe')
 if not p.exists():missing.append(n);continue
 out=subprocess.check_output([str(source/'cygcheck.exe'),str(p)],env=env,text=True,errors='replace')
 files.add(p)
 for line in out.splitlines():
  q=Path(line.strip())
  if q.is_file() and q.parent==source:files.add(q)
for p in files:shutil.copy2(p,dest/p.name)
for directory in ['tmp','etc','usr']:(dest.parent/directory).mkdir(exist_ok=True)
print('Bundled',len(files),'files; unavailable optional utilities:',missing,flush=True)
Path('D:/seascape-world/reports/cygwin-tools.json').write_text(json.dumps(sorted(str(p) for p in files),indent=2))

from pathlib import Path
import subprocess,sys
from portable_env import ROOT,environment
work=ROOT/'native-smoke'
env=environment(work)
command=[str(ROOT/'runtime/python/python.exe'),*sys.argv[1:]]
raise SystemExit(subprocess.run(command,cwd=work/'state',env=env).returncode)

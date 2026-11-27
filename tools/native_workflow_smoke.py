from pathlib import Path
import subprocess
from portable_env import ROOT,environment
work=ROOT/'workflow-smoke';env=environment(work)
snake=work/'Snakefile'
python=(ROOT/'runtime/python/python.exe').as_posix()
bash=(ROOT/'runtime/cygwin/bin/bash.exe').as_posix()
check=(ROOT/'repo/pipelines/chart_check.py').as_posix()
snake.write_text(f'''from snakemake.shell import shell
shell.executable(r"{bash}")
rule all:
    input: "profile.ok"
rule native_profile:
    output: "profile.ok"
    shell: '\\"{python}\\" \\"{check}\\" > profile.log 2>&1 && printf passed > {{output}}'
''')
command=[str(ROOT/'runtime/python/python.exe'),'-m','snakemake','-s',str(snake),'--cores','1',
         '--scheduler','greedy','--printshellcmds','--show-failed-logs','--latency-wait','5']
raise SystemExit(subprocess.run(command,cwd=work/'state',env=env).returncode)

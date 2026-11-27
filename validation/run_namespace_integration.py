from pathlib import Path
root=Path(__file__).resolve().parent.parent
source=(root/'tools/test_world_integration.py').read_text()
first=source.index('command=[str(Path(os.environ')
last=source.index('\n',first)
source=source[:first]+"command=[str(python),'-u',str(root_placeholder/'tools/world_build.py'),'--work',chr(92)*2+'?'+chr(92)+str(work),'--cores','4','--memory-gb','24']".replace('root_placeholder','ROOT')+source[last:]
first=source.index('    if not duplicate_checked')
last=source.index("    if list((work/'completed')",first)
source=source[:first]+source[last:]
source=source.replace('result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT);log.flush()',"(work/'STOP').unlink()\nresult=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT);log.flush()")
source=source.replace("ROOT/'reports/world-integration.json'","ROOT/'reports/namespace-integration.json'")
source=source.replace('powershell_launcher=True','powershell_launcher=False,forced_win32_namespace=True')
script=root/'validation/namespace_world_integration.py';script.write_text(source)
import subprocess
raise SystemExit(subprocess.run([str(root/'runtime/python/python.exe'),'-u',str(script)]).returncode)

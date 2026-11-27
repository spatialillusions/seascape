import psutil
targets=[]
for p in psutil.process_iter(['pid','cmdline']):
    command=' '.join(p.info['cmdline'] or []).replace('\\','/').lower()
    if ('world_build.py' in command and '/validation/world-integration' in command) or ('/tools/test_world_integration.py' in command):targets.append(p)
for p in targets:
    try:
        for child in p.children(recursive=True):
            try:child.terminate()
            except psutil.NoSuchProcess:pass
        p.terminate();print('STOPPED_BOUNDED_FIXTURE_ONLY',p.pid,flush=True)
    except psutil.NoSuchProcess:pass

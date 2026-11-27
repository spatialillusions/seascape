import psutil
for p in psutil.process_iter(['pid','cmdline']):
    cmd=' '.join(p.info['cmdline'] or [])
    if 'offline_preflight.py' in cmd and 'validation' in cmd and 'world-integration' in cmd:
        p.terminate();print('STOPPED_OWN_BOUNDED_PREFLIGHT',p.pid,flush=True)

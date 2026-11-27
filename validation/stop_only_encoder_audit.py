import psutil
for process in psutil.process_iter(['pid','cmdline']):
    command=' '.join(process.info['cmdline'] or [])
    if 'audit_failed_encoder_soundings.py' not in command:continue
    try:
        for child in process.children(recursive=True):
            try:child.terminate()
            except psutil.NoSuchProcess:pass
        process.terminate();print('STOPPED_REDUNDANT_DISPLAY_MASK_AUDIT',process.pid,flush=True)
    except psutil.NoSuchProcess:pass

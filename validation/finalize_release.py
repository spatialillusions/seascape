from pathlib import Path
import json,hashlib,datetime,psutil
from portable_env import ROOT
from world_build import fingerprint
paths=['reports/world-integration.json','reports/deep-fast-tests.json','reports/covering-index-tests.json',
       'reports/lake-datum-tests.json','reports/mapbundle-reader-tests.json','reports/shard-seam-tests.json',
       'reports/powershell-controls.json','reports/documentation-check.json','reports/release-file-inventory.json',
       'validation/real-sources/report.json','validation/extra-sources/report.json','work/preflight.json',
       'reports/relocated-startup-tests.json','reports/portable-path-audit.json']
checks={}
for name in paths:
    record=json.loads((ROOT/name).read_text(encoding='utf-8-sig'));assert record['status']=='passed',name
    checks[name]='passed'
inventory=json.loads((ROOT/'reports/release-file-inventory.json').read_text())
for item in inventory['files']:
    p=ROOT/item['path']
    assert p.exists() and p.stat().st_size==item['bytes'],str(p)
    if not item['path'].startswith('runtime/'):
        assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'],str(p)
relocation=json.loads((ROOT/'reports/relocated-startup-tests.json').read_text())
work=Path(relocation['kit'])/'validation/world-integration'
log=(work/'logs/controller.log').read_text();assert 'Validated build is already complete' in log
pid=json.loads((work/'controller-pid.json').read_text())['pid']
try:
    process=psutil.Process(pid)
    assert 'world_build.py' not in ' '.join(process.cmdline()),'Test controller still running'
except psutil.NoSuchProcess:pass
assert not (ROOT/'work/plan.json').exists(),'Unexpected default planet plan'
report=dict(status='ready_for_offline_launch',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            production_code_config_fingerprint=fingerprint(),checks=checks,background_launcher_completed_output_reused=True,
            native_windows=True,network_required=False,installer_required=False,full_planet_started=False,
            limits=['Full-planet duration/working-set/final size unmeasured','Recipe samples cover twelve sources, not every file of all 34 sources'],
            startup_diagnostics=True,relocated_startup_tests=True,
            start_command='powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Start-World.ps1',
            progress_command='powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Status.ps1 -Watch')
(ROOT/'reports/offline-release-readiness.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)

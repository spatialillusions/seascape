from pathlib import Path
import json,shutil,datetime
from portable_env import ROOT
import world_build
work=ROOT/'work';frozen=json.loads((work/'plan.json').read_text())
assert world_build.fingerprint()==frozen['fingerprint'],'Unexpected source/input edits before recovery'
backup=ROOT/'validation/status-recovery-before';assert not backup.exists(),'Snapshot already exists'
backup.mkdir()
for relative in ['tools/world_build.py','tools/launch_world.py','repo/pipelines/deep_fast.py','Status.ps1','reports/release-file-inventory.json','work/plan.json','work/preparation-fingerprint.json','work/status.json']:
    destination=backup/relative;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/relative,destination)
receipts=list((work/'completed').glob('*.json'))
for receipt in receipts:
    assert world_build.completed(work,receipt.stem,frozen)
    destination=backup/'receipts'/receipt.name;destination.parent.mkdir(exist_ok=True);shutil.copy2(receipt,destination)
(backup/'snapshot.json').write_text(json.dumps(dict(fingerprint=frozen['fingerprint'],completed=len(receipts),total=len(frozen['cells']),validated_output_hashes=True,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2))
print('STATUS_RECOVERY_SNAPSHOT',len(receipts),flush=True)

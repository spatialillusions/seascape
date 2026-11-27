from pathlib import Path
import json,shutil,datetime
from portable_env import ROOT
import world_build
work=ROOT/'work';plan=json.loads((work/'plan.json').read_text());assert world_build.fingerprint()==plan['fingerprint']
backup=ROOT/'validation/encoder-recovery-before';assert not backup.exists();backup.mkdir()
paths=['runtime/cygwin/bin/tippecanoe.exe','reports/tippecanoe-build.json','reports/release-file-inventory.json','work/plan.json','work/preparation-fingerprint.json','work/status.json','source-archive/native-runtime-build/tippecanoe/main.cpp']
for name in paths:
    dst=backup/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dst)
receipts=list((work/'completed').glob('*.json'))
for p in receipts:
    assert world_build.completed(work,p.stem,plan)
    dst=backup/'receipts'/p.name;dst.parent.mkdir(exist_ok=True);shutil.copy2(p,dst)
(backup/'snapshot.json').write_text(json.dumps(dict(fingerprint=plan['fingerprint'],completed=len(receipts),total=len(plan['cells']),output_hashes_validated=True,binary_sha256=world_build.digest(ROOT/'runtime/cygwin/bin/tippecanoe.exe'),created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2))
print('ENCODER_RECOVERY_SNAPSHOT',len(receipts),flush=True)

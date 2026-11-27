from pathlib import Path
import json,os,sys,subprocess,shutil
from portable_env import ROOT,environment
test=ROOT/'validation/encoder-replay'
if '--worker' not in sys.argv:
    env=environment(test);env.update(LANDMASK=(ROOT/'support/coastline/land.fgb').as_posix(),CHART_LAKEMASK=(ROOT/'work/state/store/selected-lakes.fgb').as_posix())
    raise SystemExit(subprocess.run([str(ROOT/'runtime/python/python.exe'),'-u',__file__,'--worker'],env=env).returncode)
os.chdir(ROOT/'work/shards/4-15-3/state')
import mosaic,world_build
stem='4-15-3-8';target=Path(f'store/source-window/{stem}.tif');target.parent.mkdir(parents=True,exist_ok=True)
uncut=Path(str(target)+'.tmp.tif')
# Audit depth values against the unblurred normalized mosaic directly.
# The later display-land cut replaces pixels with a positive sentinel and
# cannot change any negative value from which a sounding was selected.
if uncut.exists():shutil.copy2(uncut,target)
else:mosaic.window_dem(stem,target.as_posix())
audit=world_build.audit_soundings(stem)
(test/'source-sounding-audit.json').write_text(json.dumps(dict(status='passed',audit=audit),indent=2));print(json.dumps(audit),flush=True)

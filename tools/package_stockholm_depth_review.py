from pathlib import Path
import json,zipfile,shutil,hashlib
root=Path('D:/seascape-world/stockholm-depth-test');out=root/'review';out.mkdir(exist_ok=True)
client=Path('C:/Users/mbc/Documents/Codex/2026-11-02/can-x20/outputs/baltic-depth')
shutil.copytree(client/'vendor',out/'vendor',dirs_exist_ok=True)
server=(client/'serve.py').read_text().replace('8766','8770')
(out/'serve.py').write_text(server)
style=json.loads(Path('D:/seascape-world/repo/style/chart-overlay.json').read_text())
style.update(name='Stockholm depth alignment test',center=[18.97,59.29],zoom=13)
style['sources']['depth']['bounds']=[18.82,59.18,19.12,59.40]
config={'options':{'paths':{'styles':'styles','pmtiles':'data','fonts':'fonts'}},'data':{'depth':{'pmtiles':'depth.pmtiles'}},'styles':{'depth':{'style':'depth.json'}}}
target=out/'stockholm-depth-test.mapbundle'
with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as bundle:
    bundle.writestr('config.json',json.dumps(config))
    bundle.writestr('styles/depth.json',json.dumps(style))
    bundle.write(root/'state/store/bundle/stockholm-depth-test.pmtiles','data/depth.pmtiles')
    bundle.write(Path('D:/seascape-world/source-archive/baltic-tools/assets/Noto-Sans-Regular-0-255.pbf'),'fonts/Noto Sans Regular/0-255.pbf')
    bundle.write(Path('D:/seascape-world/source-archive/baltic-tools/assets/Noto-Sans-OFL.txt'),'licenses/Noto-Sans-OFL.txt')
    bundle.write(root/'test-inputs.json','provenance.json')
    bundle.write(root/'chart-validation.json','chart-validation.json')
reference=Path('D:/nautical-charts/output/stockholm-canonical-reference.mapbundle')
assert hashlib.sha256(reference.read_bytes()).hexdigest()=='7d91a2a88bc5e2859ecc576593e187e03f0885fa945881d76ffe0314bd9888c2'
shutil.copy2(reference,out/'stockholm-nautical-reference.mapbundle')
shutil.copy2(Path('D:/nautical-charts/research/stockholm-reference/landmask-4326.geojson'),out/'land.geojson')
print(target,target.stat().st_size,flush=True)

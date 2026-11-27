from pathlib import Path
import urllib.request,hashlib,json,time
folder=Path(__file__).resolve().parent/'docker-update'
folder.mkdir(exist_ok=True)
url='https://desktop.docker.com/win/main/amd64/245422/Docker%20Desktop%20Installer.exe'
expected='cd6273d9eaa4f07fa7593fc6813d37e1004381cebc3f26047a2554fa5db24388'
dest=folder/'Docker Desktop Installer.exe'
if dest.exists():
    with dest.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else None
    if digest==expected:print('Installer already verified',flush=True);raise SystemExit(0)
digest=hashlib.sha256();size=0
with urllib.request.urlopen(url,timeout=120) as response,(folder/'installer.part').open('wb') as out:
    total=int(response.headers.get('Content-Length',0))
    while True:
        chunk=response.read(8*1024**2)
        if not chunk:break
        out.write(chunk);digest.update(chunk);size+=len(chunk)
        if size%(64*1024**2)==0:print('Downloaded',size,'of',total,'bytes',flush=True)
assert digest.hexdigest()==expected,'Official checksum mismatch'
(folder/'installer.part').replace(dest)
(folder/'verification.json').write_text(json.dumps({'version':'4.98.0','url':url,'sha256':expected,'bytes':size},indent=2))
print('Verified official Docker Desktop 4.98.0 installer:',dest,size,'bytes',flush=True)

"""Resumable WSL/Linux Docker launcher for the vector chart overlay, never raster tiles."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path('E:/seascape-build')
REPO = Path('E:/seascape')
IMAGE = 'ghcr.io/openwatersio/seascape@sha256:5d773453e3218a0fcb10f9f7c6cf981a215f8341294f63b91c5ca18c86f9d078'
DOCKER = ['wsl', '-d', 'Ubuntu', '-u', 'root', '--exec', 'docker']
MASK_BASE = 'https://data.openwaters.io/bathymetry/landmask/'


def linux(path):
    p = Path(path).resolve()
    return '/mnt/' + p.drive[0].lower() + '/' + '/'.join(p.parts[1:])


def run(args, **kwargs):
    return subprocess.run(args, check=True, creationflags=subprocess.CREATE_NO_WINDOW, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['baltic', 'planet'], default='baltic')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--cores', type=int, default=4)
    args = parser.parse_args()
    if args.mode == 'planet':
        contract_path = ROOT / 'coastline-contract.json'
        contract = json.loads(contract_path.read_text()) if contract_path.exists() else {}
        if contract.get('status') != 'validated':
            raise RuntimeError('World build blocked pending the shared nautical/depth coastline contract: ' + str(contract_path))
    scope = ROOT / args.mode
    scope.mkdir(exist_ok=True)
    state = scope / 'state' if args.mode == 'baltic' else ROOT / 'state'
    sources = scope / 'sources' if args.mode == 'baltic' else REPO / 'sources'
    if not sources.is_dir():
        raise RuntimeError(f'Prepare {args.mode} inputs first: {sources}')
    if args.mode == 'baltic':
        # Restore consumed pilot raw links when resuming or forcing source prep.
        for descriptor in sources.iterdir():
            if not descriptor.is_dir():
                continue
            for url in (descriptor / 'file_list.txt').read_text().splitlines():
                dest = state / 'store/source' / descriptor.name / 'raw' / hashlib.sha256(url.encode()).hexdigest()[:16]
                if not dest.exists():
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    os.link(scope / 'inputs' / (descriptor.name + '-baltic.tif'),dest)
    import msvcrt
    lock = (ROOT / 'build.lock').open('a+b')
    lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise SystemExit('Another build launcher is already running')
    status_path = scope / 'build-status.json'

    def status(phase, **details):
        value = dict(updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                     product='vector depth overlay', scope=args.mode, phase=phase,
                     max_stored_zoom=13, **details)
        temp = status_path.with_suffix('.tmp')
        temp.write_text(json.dumps(value, indent=2)); os.replace(temp, status_path)
        temp = ROOT / 'build-status.tmp'
        temp.write_text(json.dumps(value, indent=2)); os.replace(temp, ROOT / 'build-status.json')
        print(json.dumps(value), flush=True)

    name = 'seascape-chart-' + args.mode
    try:
        for p, reserve in [(ROOT, 100 * 1024**3), (Path('C:/'), 30 * 1024**3)]:
            if shutil.disk_usage(p).free < reserve:
                raise RuntimeError(f'Free-space reserve reached on {p}')
        # An already healthy engine needs no systemd transaction. Probe it
        # first, especially when resuming after a container shutdown.
        try:
            info = json.loads(run(DOCKER + ['info', '--format', '{{json .}}'],
                                  capture_output=True, text=True, timeout=30).stdout)
        except (subprocess.SubprocessError, ValueError):
            run(['wsl', '-d', 'Ubuntu', '-u', 'root', '--exec', 'systemctl', 'start', 'docker'], timeout=60)
            info = json.loads(run(DOCKER + ['info', '--format', '{{json .}}'],
                                  capture_output=True, text=True, timeout=30).stdout)
        memory = info['MemTotal'] // 1024**3
        if info['OSType'] != 'linux' or memory < 24:
            raise RuntimeError(f'Need Linux Docker with >=24 GiB RAM; got {memory} GiB')
        present = subprocess.run(DOCKER + ['image', 'inspect', IMAGE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if present.returncode:
            status('pulling_toolchain'); run(DOCKER + ['pull', IMAGE])
        env = dict(CHART_OVERLAY='1', MAX_CHILD_Z='13', MACROTILE_Z='8', NUM_OVERVIEWS='4',
                   LOCAL_ARCHIVE_ONLY='1', SOURCES_DIR='/sources', PYTHONDONTWRITEBYTECODE='1',
                   GDAL_NUM_THREADS='2', GDAL_CACHEMAX='256', OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1',
                   NUMEXPR_MAX_THREADS='2', POLARS_MAX_THREADS='2', MIRROR_HEADER_WORKERS='2',
                   SMOOTH_DEM_SIGMA='1.5', SMOOTH_DEM_SIGMA_DEEP='4', SMOOTH_MASK_SIGMA='1',
                   SMOOTH_POND_FILL_MM2='0', CPL_VSIL_CURL_USE_HEAD='NO',
                   GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_TIMEOUT='60',
                   VECTOR_SCRATCH='/scratch/vector', MERGE_SCRATCH='/scratch/merge')
        if args.mode == 'baltic':
            env['BBOX'] = '9,53,31,66'
        for key, filename in [('LANDMASK', 'land.fgb'), ('WATERMASK', 'water.fgb'), ('LANDRASTER', 'land-z8.tif')]:
            local = (scope / 'masks' / filename) if (scope / 'masks' / filename).is_file() else ROOT / 'masks' / filename
            env[key] = '/masks/' + filename if local.is_file() else '/vsicurl/' + MASK_BASE + filename
        scratch = scope / 'scratch'
        for p in [state, scratch / 'vector', scratch / 'merge', ROOT / 'masks']:
            p.mkdir(parents=True, exist_ok=True)
        masks_mount = scope / 'masks' if (scope / 'masks').is_dir() else ROOT / 'masks'
        if not args.dry_run and all((masks_mount / f).is_file() for f in ['land.fgb','water.fgb','land-z8.tif']):
            # The indexed masks are hot random-access inputs. Keep originals on E:
            # and cache their working copies on WSL's native filesystem to avoid
            # thousands of slow 9P seeks into Windows-hosted files.
            hot = '/var/cache/seascape/' + args.mode + '/masks'
            status('caching_masks')
            run(['wsl','-d','Ubuntu','-u','root','--exec','mkdir','-p',hot])
            for filename in ['land.fgb','water.fgb','land-z8.tif']:
                run(['wsl','-d','Ubuntu','-u','root','--exec','cp','-u','--preserve=timestamps',linux(masks_mount / filename),hot+'/'+filename])
            masks_mount = hot
        container = DOCKER + ['run', '--rm', '--init', '--name', name, '--cpus', str(args.cores),
                              '--memory', str(min(28, memory - 2)) + 'g']
        for source, dest, readonly in [(REPO, '/app', True), (sources, '/sources', True),
                                        (state, '/state', False), (scratch, '/scratch', False),
                                        (ROOT.parent / 'seascape-data', '/archive', True),
                                        (masks_mount, '/masks', True)]:
            host_path = source if isinstance(source,str) and source.startswith('/') else linux(source)
            container += ['--mount', f'type=bind,source={host_path},target={dest}' + (',readonly' if readonly else '')]
        for key, value in env.items():
            container += ['--env', key + '=' + value]
        container += ['--workdir', '/state', IMAGE]
        command = container + ['python', '-m', 'snakemake', '-s', '/app/Snakefile', 'vector_join',
                               '--config', 'workdir=/state', 'tmp=/state/tmp', '--cores', str(args.cores),
                               '--resources', f'mem_gb={min(24, memory - 4)}', '--rerun-incomplete', '--printshellcmds']
        if args.dry_run:
            command += ['--dry-run']
        locks = state / '.snakemake/locks'
        if not args.dry_run and locks.is_dir() and any(locks.iterdir()):
            active = run(DOCKER + ['ps','--format','{{.Names}}'],capture_output=True,text=True).stdout.splitlines()
            if name in active:
                raise RuntimeError('The previous build container is still active; do not unlock its workflow')
            # The Windows build lock is held, and the previous named container
            # has exited. Release only Snakemake's stale interruption lock.
            status('recovering_interrupted_workflow')
            unlock = container[:]
            unlock[unlock.index(name)] = name + '-unlock'
            run(unlock + ['snakemake','-s','/app/Snakefile','--config','workdir=/state','--unlock'])
        (scope / 'run-config.json').write_text(json.dumps(dict(command=command, environment=env,
                            image=IMAGE, originals='Retained in E:/seascape-data'), indent=2))
        if (ROOT / 'STOP').exists() and not args.dry_run:
            status('stopped'); return
        status('dry_run' if args.dry_run else 'building')
        workflow_log = (scope / 'workflow.log').open('a', encoding='utf-8', buffering=1)
        process = subprocess.Popen(command, stdout=workflow_log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        while process.poll() is None:
            if ((ROOT / 'STOP').exists() and not args.dry_run) or shutil.disk_usage(ROOT).free < 100 * 1024**3:
                run(DOCKER + ['stop', '--time', '30', name], timeout=60)
                process.wait(timeout=60); status('stopped'); return
            time.sleep(5)
        if process.returncode:
            workflow_log.close()
            raise RuntimeError(f'Vector workflow failed ({process.returncode}); see the rule log')
        workflow_log.close()
        if args.dry_run:
            status('dry_run_passed'); return
        output = state / 'store/bundle/vector.pmtiles'
        verify = container[:]
        verify[verify.index(name)] = name + '-verify'
        status('deduplicating_tiles')
        run(verify + ['python', '/app/pipelines/chart_cluster.py', '/state/store/bundle/vector.pmtiles'])
        run(verify + ['pmtiles', 'verify', '/state/store/bundle/vector.pmtiles'])
        run(verify + ['python', '/app/pipelines/chart_validate.py', '/state/store/bundle/vector.pmtiles',
                      '/state/chart-validation.json'])
        final = scope / ('depth-' + args.mode + '-z13.pmtiles')
        partial = final.with_suffix('.pmtiles.part')
        shutil.copyfile(output, partial); os.replace(partial, final)
        digest = hashlib.sha256()
        with final.open('rb') as f:
            for chunk in iter(lambda: f.read(8 * 1024**2), b''):
                digest.update(chunk)
        status('built', final_file=str(final), bytes=final.stat().st_size, sha256=digest.hexdigest(),
               next='MapLibre visual verification and mapbundle packaging')
    except Exception as error:
        status('needs_attention', error=str(error)); raise


if __name__ == '__main__':
    main()

"""Reject datasets, generated archives, secrets files and oversized source additions."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = {'.mapbundle', '.pmtiles', '.mbtiles', '.pbf', '.gpkg', '.sqlite', '.db',
        '.tif', '.tiff', '.vrt', '.shp', '.shx', '.dbf', '.fgb', '.pdf',
        '.zip', '.7z', '.part', '.partial'}


def problem(name, size):
    path = Path(name)
    if set(path.parts[:-1]) & {'work', 'runtime', 'node_modules', 'output', 'dist', 'builds'}:
        return 'generated/runtime directory'
    glyph = (name.startswith('resources/fonts/') or
             name.startswith('source-archive/baltic-tools/assets/')) and path.suffix == '.pbf'
    if size > 2 * 1024 * 1024:
        return 'source file exceeds 2 MiB; store large assets outside Git'
    if path.name.startswith('.env') and path.name != '.env.example':
        return 'machine-local environment file'
    if path.suffix.lower() in DATA and not glyph:
        return 'dataset or generated/archive file'
    if path.name in {'id_rsa', 'id_ed25519'} or path.suffix in {'.pem', '.pfx', '.p12'}:
        return 'credential/key file'
    return None


def main(root=ROOT):
    names = subprocess.check_output(
        ['git', '-C', str(root), 'ls-files', '--cached', '--others', '--exclude-standard', '-z']
    ).decode('utf-8').split('\0')
    errors = []
    for name in sorted(set(names) - {''}):
        path = root / name
        if path.is_file() and (reason := problem(name, path.stat().st_size)):
            errors.append(f'{name}: {reason}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print('Git content passed: source, metadata and licensed glyphs only; no datasets or bundles.')


if __name__ == '__main__':
    main()

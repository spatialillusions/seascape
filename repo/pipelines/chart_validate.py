"""Stream every encoded feature and enforce the chart product's storage contract."""
import collections
import json
import os
import shutil
import tempfile
from pathlib import Path
import subprocess
import sys

from pmtiles.reader import Reader, MmapSource

LOW = {5, 30, 50, 100, 200, 300, 400, 500}
HIGH = LOW | {2, 10, 20}


def _validate(archive, report):
    with open(archive, 'rb') as f:
        reader = Reader(MmapSource(f))
        header = reader.header()
        layers = {v['id'] for v in reader.metadata().get('vector_layers', [])}
    assert header['max_zoom'] <= 13, header
    assert int(header['tile_type'].value) == 1, header
    assert 'ocean' in layers, layers
    command = ['tippecanoe-decode', '-c', '-f', archive]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
    counts = collections.Counter()
    levels = collections.defaultdict(set)
    try:
        for line in process.stdout:
            line = line.strip().rstrip(',')
            if not line.startswith('{'):
                continue
            try:
                feature = json.loads(line)
            except json.JSONDecodeError:
                continue
            if feature.get('type') != 'Feature':
                continue
            tc = feature.get('tippecanoe', {})
            layer = tc.get('layer')
            # -c emits individual features carrying their tile zoom range;
            # it omits the enclosing FeatureCollection's zoom property.
            first, last = tc.get('minzoom'), tc.get('maxzoom')
            assert isinstance(first, int) and isinstance(last, int), tc
            assert 0 <= first <= last <= 13, tc
            props = feature.get('properties', {})
            counts[layer] += 1
            if layer == 'contours':
                value = props['depth_abs_m']
                for zoom in range(first, last + 1):
                    assert value in (LOW if zoom <= 10 else HIGH), (zoom, props)
                    levels[zoom].add(value)
            elif layer == 'soundings':
                assert 0 < props['depth_m'] <= 500, props
            elif layer == 'depare':
                assert 0 <= props['drval1'] < props['drval2'] <= 30, props
            elif layer == 'ocean':
                assert not props, props
                assert feature.get('id') is None, 'Ocean feature IDs prevent payload reuse'
            else:
                raise AssertionError(f'Unexpected chart layer: {layer}')
    except BaseException:
        process.terminate(); process.wait(); raise
    if process.wait():
        raise RuntimeError('tippecanoe-decode failed')
    assert counts['ocean'] > 0, counts
    result = dict(status='passed', coverage='all encoded features',
                  max_zoom=header['max_zoom'], feature_instances=dict(counts),
                  contour_levels_by_zoom={str(z): sorted(v) for z, v in levels.items()},
                  addressed_tiles=header['addressed_tiles_count'], unique_tile_payloads=header['tile_contents_count'])
    Path(report).write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)
    return result


def validate(archive,report):
    size=os.path.getsize(archive)
    free=shutil.disk_usage(tempfile.gettempdir()).free
    if os.path.realpath(archive).startswith('/state/') and free>2*size+20*1024**3:
        with tempfile.TemporaryDirectory(prefix='chart-validate-') as folder:
            native=os.path.join(folder,'depth.pmtiles')
            shutil.copyfile(archive,native)
            return _validate(native,report)
    return _validate(archive,report)


if __name__ == '__main__':
    validate(sys.argv[1], sys.argv[2])

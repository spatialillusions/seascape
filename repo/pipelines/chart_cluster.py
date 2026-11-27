"""Globally deduplicate payloads after concatenating independently built shards."""
import json
import os
import shutil
import tempfile
from utils import publish
import subprocess
import sys
from pmtiles.tile import deserialize_header, serialize_header


def _cluster_inplace(path):
    with open(path,'r+b') as f:
        raw=f.read(127)
        before=deserialize_header(raw)
        header=dict(before,clustered=False)
        encoded=serialize_header(header)
        # 'Clustered' describes ordering, not unique content. go-pmtiles refuses
        # already-clustered inputs even when separate shards duplicate payloads.
        # Clear only this advisory flag to request a deduplicating rewrite.
        assert raw[:96]==encoded[:96] and raw[97:]==encoded[97:]
        f.seek(0);f.write(encoded)
    subprocess.run(['pmtiles','cluster',path],check=True)
    subprocess.run(['pmtiles','verify',path],check=True)
    with open(path,'rb') as f:after=deserialize_header(f.read(127))
    assert after['addressed_tiles_count']==before['addressed_tiles_count']
    assert after['tile_contents_count']<=before['tile_contents_count']
    assert after['max_zoom']==before['max_zoom'] and after['tile_type']==before['tile_type']
    result=dict(addressed_tiles=after['addressed_tiles_count'],
                unique_payloads_before=before['tile_contents_count'],unique_payloads_after=after['tile_contents_count'])
    print('CHART_GLOBAL_DEDUP',json.dumps(result),flush=True)
    return result


def cluster(path):
    # Keep random tile/directory I/O off Windows-mounted files when it fits.
    size=os.path.getsize(path)
    free=shutil.disk_usage(tempfile.gettempdir()).free
    if os.path.realpath(path).startswith('/state/') and free>3*size+20*1024**3:
        with tempfile.TemporaryDirectory(prefix='chart-cluster-') as folder:
            native=os.path.join(folder,'depth.pmtiles')
            shutil.copyfile(path,native)
            result=_cluster_inplace(native)
            publish(native,path)
            return result
    return _cluster_inplace(path)


if __name__=='__main__':cluster(sys.argv[1])

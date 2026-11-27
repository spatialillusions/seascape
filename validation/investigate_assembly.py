"""Read-only plan/header/receipt inspection; no tile decoding or production changes."""
from pathlib import Path
import collections,json,subprocess
from pmtiles.reader import Reader
from portable_env import ROOT

work=ROOT/'work';plan=json.loads((work/'plan.json').read_text());intervals=[];tiles=0;size=0;empty=0;zoom_counts=collections.Counter()
headers=[]
for cell in plan['cells']:
    z,x,y=map(int,cell.split('-'));prefix=0
    for bit in range(z-1,-1,-1):prefix=(prefix<<2)|(((y>>bit)&1)<<1)|((x>>bit)&1)
    intervals.append((prefix<<(2*(13-z)),(prefix+1)<<(2*(13-z)),cell))
    receipt=json.loads((work/'completed'/f'{cell}.json').read_text())
    assert receipt['fingerprint']==plan['fingerprint'],cell
    name=f'store/bundle/vector-cell-{cell}.pmtiles';path=work/'state'/name
    item=next(i for i in receipt['files'] if i['path']==name)
    assert path.stat().st_size==item['bytes'],cell
    size+=path.stat().st_size
    if not path.stat().st_size:empty+=1;continue
    with path.open('rb') as f:
        reader=Reader(lambda o,n:(f.seek(o),f.read(n))[1]);h=reader.header()
    assert 8<=h['min_zoom']<=h['max_zoom']<=13,(cell,h)
    tiles+=h['addressed_tiles_count'];zoom_counts[f"{h['min_zoom']}-{h['max_zoom']}"]+=1
    headers.append(str(path))
intervals.sort()
for a,b in zip(intervals,intervals[1:]):assert a[1]<=b[0],('Overlapping shard roots',a,b)
scratch=work/'scratch/tmp/chart-seqs-ne4kxfsf'
sequences={p.name:p.stat().st_size for p in scratch.glob('*.geojsons')}
command=['pmtiles','merge',*headers,str(work/'state/store/bundle/vector.pmtiles')]
report=dict(status='investigated',completed_shards=len(plan['cells']),empty_shards=empty,
    shard_archive_bytes=size,addressed_high_zoom_tiles=tiles,header_zoom_ranges=dict(zoom_counts),
    shard_root_regions_disjoint=True,covered_fraction_of_mercator_world=sum(b-a for a,b,c in intervals)/4**13,
    inspection='Frozen completion receipts and archive sizes/headers; quadtree-root disjointness. No full tile-directory or payload checksum scan in this inspection.',
    high_zoom_join='Existing pmtiles merge copies encoded tile payloads without GeoJSON/Tippecanoe',
    stalled_step='bundle-shallow --stable: builds global z0-7 overview from retained coarse FlatGeobuf geometry',
    global_geojson_sequences=sequences,global_geojson_bytes=sum(sequences.values()),
    shallow_archive_exists=(work/'state/store/bundle/vector-shallow.pmtiles').exists(),
    estimated_windows_merge_command_characters=len(subprocess.list2cmdline(command)),
    windows_merge_command_requires_batching=len(subprocess.list2cmdline(command))>32767,
    completed_archives_modified=False,production_code_modified=False)
target=ROOT/'reports/assembly-investigation.json';target.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)

"""Real coastal overview, immutable-tile merge, restart, validation and package tests."""
from pathlib import Path
import gzip,json,math,os,shutil,struct,subprocess,tempfile,zipfile
from unittest.mock import patch
from portable_env import ROOT
import world_assembly as a,world_validate as v,world_build as w

owned=set()
for spec in a.overview_jobs([]):
    cz,cx,cy=spec['root']
    for z in range(spec['minz'],spec['maxz']+1):
        for x in range(cx<<(z-cz),(cx+1)<<(z-cz)):
            for y in range(cy<<(z-cz),(cy+1)<<(z-cz)):
                address=(z,x,y);assert address not in owned;owned.add(address)
assert len(owned)==(4**8-1)//3

def uint(n):
    data=bytearray()
    while n>=128:data.append((n&127)|128);n>>=7
    data.append(n);return bytes(data)
def field(n,wire,data):return uint((n<<3)|wire)+(uint(len(data))+data if wire==2 else uint(data) if wire==0 else data)
def tile(layer,props,identity=None):
    feature=b'' if identity is None else field(1,0,identity)
    tags=b''.join(uint(i)+uint(i) for i in range(len(props)))
    commands=b'\x09\x00\x00' if layer=='soundings' else b'\x09\x00\x00\x0a\x02\x02' if layer=='contours' else b'\x09\x00\x00\x12\x02\x00\x01\x02\x0f'
    feature+=field(2,2,tags)+field(3,0,1 if layer=='soundings' else 2 if layer=='contours' else 3)+field(4,2,commands)
    body=field(15,0,2)+field(1,2,layer.encode())+field(2,2,feature)+field(5,0,4096)
    for key in props:body+=field(3,2,key.encode())
    for val in props.values():body+=field(4,2,field(3,1,struct.pack('<d',val)))
    return gzip.compress(field(3,2,body),mtime=0)

for data,mask in [(tile('soundings',{'depth_m':500}),1<<13),(tile('contours',{'depth_abs_m':2}),1<<11),(tile('ocean',{}),sum(1<<z for z in range(14)))]:v.check_payload(data,mask)
for data,mask in [(tile('soundings',{'depth_m':500.1}),1<<13),(tile('contours',{'depth_abs_m':2}),(1<<10)|(1<<11)),(tile('ocean',{},1),1<<8),(tile('ocean',{'rank':1}),1<<8),(b'\x1a\xff',1<<8)]:
    try:v.check_payload(data,mask)
    except (AssertionError,KeyError,EOFError):pass
    else:raise AssertionError('Invalid payload passed')

import shapely
from shapely.geometry import box,Polygon,Point
p=Polygon([(0,0),(10,0),(10,10),(0,10)],holes=[[(3,3),(7,3),(7,7),(3,7)]])
q=a.quantize(p,1,'depare');assert not q.covers(Point(5,5)) and q.is_valid
left=a.quantize(box(.1,0,5.1,10),1,'depare');right=a.quantize(box(5.1,0,10.1,10),1,'depare')
assert left.intersection(right).area==0 and shapely.union_all([left,right]).area==100
assert a.quantize(Point(.123,.456),10,'soundings').equals_exact(Point(.123,.456),0)

test=ROOT/'validation/assembly-tests';test.mkdir(exist_ok=True)
work=Path(tempfile.mkdtemp(prefix='run-',dir=test));(work/'state').mkdir();(work/'completed').mkdir();(work/'logs').mkdir()
prod=ROOT/'work';plan=json.loads((prod/'plan.json').read_text());cells=['8-136-76','8-141-75']
mini=dict(fingerprint='regional-assembly-test',cells={c:plan['cells'][c] for c in cells},stems=[plan['cells'][c]['core'][0] for c in cells])
a.atomic_json(work/'plan.json',mini)
high_before={};specs=[]
for i,c in enumerate(cells):
    record=json.loads((prod/'completed'/f'{c}.json').read_text());coarse=[]
    for item in record['files']:
        if any(t in item['path'] for t in ['-t4.fgb','-t6.fgb','-t7.fgb','.geojsons','.pmtiles','.ids.json']):
            src=prod/'state'/item['path'];dst=work/'state'/item['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        if any(t in item['path'] for t in ['-t4.fgb','-t6.fgb','-t7.fgb','.geojsons']):coarse.append(item)
        if item['path'].endswith('.pmtiles'):high_before[c]=a.digest(prod/'state'/item['path'])
    a.atomic_json(work/'completed'/f'{c}.json',record)
    specs.append(dict(key='prepare-'+c,kind='prepare',cell=c,stem=mini['cells'][c]['core'][0],index=i,source_files=coarse))
lake=prod/'state/store/selected-lakes.fgb'
if lake.exists():shutil.copy2(lake,work/'state/store/selected-lakes.fgb')
mask_signature=a.digest(ROOT/'support/coastline/conversion.json')+a.digest(ROOT/'reports/water-domain-policy.json')+(a.digest(lake) if lake.exists() else 'no-selected-lakes')
for spec in specs:spec['mask_signature']=mask_signature
os.environ.update(w.build_environment(work))
prepared=a.run_jobs(work,'Test coastal preparation',specs,2)
assert all(r['outputs'] for r in prepared)
jobs=[s for s in a.overview_jobs(cells) if s['key'] in ('overview-3-4-2','overview-4-8-4')]
assert len(jobs)==2
low=a.run_jobs(work,'Test overview encoding',jobs,2)
assert all(r['outputs'][0]['bytes'] for r in low)
mtimes={s['key']:(work/r['outputs'][0]['path']).stat().st_mtime_ns for s,r in zip(jobs,low)}
again=a.run_jobs(work,'Test overview reuse',jobs,2)
assert all((work/r['outputs'][0]['path']).stat().st_mtime_ns==mtimes[s['key']] for s,r in zip(jobs,again))

# A damaged output cannot be mistaken for a completed job.
damaged=work/low[0]['outputs'][0]['path'];damaged.write_bytes(b'not pmtiles')
assert a.receipt(work,jobs[0]['key'],a.signature(jobs[0])) is None
a.run_jobs(work,'Test damaged-job retry',[jobs[0]],1)
(work/'STOP').write_text('test stop')
try:
    try:a.run_jobs(work,'Test stopped resume',[{**jobs[0],'key':'must-not-start'}],1)
    except RuntimeError as e:assert 'Stopped' in str(e)
    else:raise AssertionError('Stop request ignored')
finally:(work/'STOP').unlink()

# Complete the real assembly path on the bounded coastal inputs.
a.atomic_json(work/'source-sounding-audit.json',dict(status='passed',checks=[],points=0))
with patch.object(a,'overview_jobs',return_value=jobs):a.assemble(work,2)
output=work/'state/store/bundle/vector.pmtiles'
from pmtiles.reader import Reader,all_tiles
from pmtiles.tile import zxy_to_tileid,TileType,Compression
from pmtiles.writer import Writer
compared=0
with output.open('rb') as f:
    merged=Reader(lambda o,n:(f.seek(o),f.read(n))[1])
    for c in cells:
        src=work/'state/store/bundle'/f'vector-cell-{c}.pmtiles'
        assert a.digest(src)==high_before[c]
        with src.open('rb') as original:
            reader=Reader(lambda o,n:(original.seek(o),original.read(n))[1])
            for (z,x,y),data in all_tiles(reader.get_bytes):
                assert merged.get(z,x,y)==data,(c,z,x,y);compared+=1
    for (z,x,y),data in all_tiles(merged.get_bytes):
        if z<8:
            assert (z==3 and x==4 and y==2) or (4<=z<=7 and x>>(z-4)==8 and y>>(z-4)==4),(z,x,y)

# Independent reference decoder must accept the same regional product.
import chart_validate
reference=chart_validate._validate(str(output),str(work/'reference-validation.json'))
parallel=json.loads((work/'state/chart-validation.json').read_text())
assert parallel['addressed_tiles']==reference['addressed_tiles']
assert parallel['feature_instances']==reference['feature_instances'],(parallel,reference)
assert parallel['contour_levels_by_zoom']==reference['contour_levels_by_zoom']
with zipfile.ZipFile(work/'output/world-depth.mapbundle') as bundle:
    assert bundle.testzip() is None
    assert a.hashlib.sha256(bundle.read('data/depth.pmtiles')).hexdigest()==a.digest(output)
before=a.digest(output);mtime=(work/'output/world-depth.mapbundle').stat().st_mtime_ns
with patch.object(a,'overview_jobs',return_value=jobs):a.assemble(work,2)
assert a.digest(output)==before and (work/'output/world-depth.mapbundle').stat().st_mtime_ns==mtime

# A merge must reject duplicate addresses instead of silently coalescing them.
archive=a.info(work,output)
try:a.run_jobs(work,'Test duplicate refusal',[dict(key='duplicate-test',kind='merge',inputs=[archive,archive],output='assembly/duplicate.pmtiles')],1)
except RuntimeError:pass
else:raise AssertionError('Overlapping archives accepted')

# Force >32 inputs through the bounded fan-in path using distinct tile addresses.
tiny=work/'assembly/tiny';tiny.mkdir();archives=[];payload=tile('ocean',{})
header=dict(tile_type=TileType.MVT,tile_compression=Compression.GZIP,min_lon_e7=-1800000000,min_lat_e7=-850000000,max_lon_e7=1800000000,max_lat_e7=850000000,center_zoom=8,center_lon_e7=0,center_lat_e7=0)
for i in range(40):
    path=tiny/f'{i}.pmtiles'
    with path.open('wb') as f:
        writer=Writer(f);writer.write_tile(zxy_to_tileid(8,i,120),payload);writer.finalize(header,dict(vector_layers=[dict(id='ocean',fields={})]))
    archives.append(a.info(work,path))
level=0
while len(archives)>1:
    specs=[]
    for n,start in enumerate(range(0,len(archives),a.FAN_IN)):
        specs.append(dict(key=f'tiny-merge-{level}-{n}',kind='merge',inputs=archives[start:start+a.FAN_IN],output=f'assembly/tiny-merged-{level}-{n}.pmtiles'))
    result=a.run_jobs(work,'Test bounded fan-in',specs,2);archives=[f for r in result for f in r['outputs']];level+=1
with (work/archives[0]['path']).open('rb') as f:
    reader=Reader(lambda o,n:(f.seek(o),f.read(n))[1]);assert reader.header()['addressed_tiles_count']==40
    for i in range(40):assert reader.get(8,i,120)==payload

report=dict(status='passed',real_coastal_cells=cells,parallel_worker_limit_tested=2,
    completed_high_zoom_payloads_compared_byte_for_byte=compared,reference_decoder_counts_and_levels_match=True,
    checkpoint_reuse_and_full_assembly_resume=True,damaged_output_rebuilt=True,stop_request_honored=True,
    disjoint_overview_ownership=True,duplicate_addresses_rejected=True,forty_input_batched_merge_passed=True,
    shared_precision_seams_and_island_holes_checked=True,invalid_depth_zoom_and_white_id_fixtures_rejected=True,
    mapbundle_crc_and_embedded_pmtiles_verified=True,test_work=work.relative_to(ROOT).as_posix(),production_world_not_started=True)
a.atomic_json(ROOT/'reports/assembly-tests.json',report);print(json.dumps(report,indent=2),flush=True)

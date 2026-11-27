"""Validate each unique MVT payload once, in all of its addressed zoom contexts.

Only protobuf attributes are decoded; no GeoJSON or geometry re-encoding. The
PMTiles directory is traversed as runs, never expanded into millions of tiles.
"""
from pathlib import Path
import collections,gzip,json,struct,math
from atomic_files import atomic_json
from portable_env import ROOT

LOW={5,30,50,100,200,300,400,500}
HIGH=LOW|{2,10,20}

def varint(data,pos):
    value=0;shift=0
    while True:
        assert pos<len(data),'Truncated protobuf varint'
        b=data[pos];pos+=1;value|=(b&127)<<shift
        if not b&128:return value,pos
        shift+=7;assert shift<70,'Invalid protobuf varint'

def fields(data):
    pos=0
    while pos<len(data):
        tag,pos=varint(data,pos);number,wire=tag>>3,tag&7;assert number>0
        if wire==0:value,pos=varint(data,pos)
        elif wire in (1,5):
            n=8 if wire==1 else 4;assert pos+n<=len(data);value=data[pos:pos+n];pos+=n
        elif wire==2:
            n,pos=varint(data,pos);assert pos+n<=len(data);value=data[pos:pos+n];pos+=n
        else:raise AssertionError('Unsupported protobuf wire type')
        yield number,wire,value

def value(data):
    result=[]
    for n,w,v in fields(data):
        if n==1:assert w==2;result.append(v.decode('utf-8'))
        elif n==2:assert w==5;result.append(struct.unpack('<f',v)[0])
        elif n==3:assert w==1;result.append(struct.unpack('<d',v)[0])
        elif n in (4,5,6,7):
            assert w==0
            if n==4 and v>=1<<63:v-=1<<64
            if n==6:v=(v>>1)^-(v&1)
            result.append(bool(v) if n==7 else v)
    assert len(result)==1,'MVT value must have exactly one typed value'
    return result[0]

def geometry_commands(data,kind):
    pos=0;points=0;closed=True;paths=0
    while pos<len(data):
        command,pos=varint(data,pos);op,count=command&7,command>>3
        assert count>0
        if op==1:
            if paths and kind==2:assert points>=2
            if paths and kind==3:assert closed
            assert kind==1 or count==1
            points=count;closed=False;paths+=1
        elif op==2:
            assert kind in (2,3) and paths and not closed
            points+=count
        elif op==7:
            assert kind==3 and count==1 and not closed and points>=3
            closed=True;continue
        else:raise AssertionError('Invalid MVT geometry command')
        for _ in range(count*2):
            coordinate,pos=varint(data,pos);assert coordinate<=0xffffffff
    assert paths>0
    if kind==2:assert points>=2
    if kind==3:assert closed

def features(data):
    for n,w,layer in fields(data):
        if n!=3:continue
        assert w==2
        name=None;keys=[];values=[];encoded=[];extent=4096;version=None
        for k,wire,v in fields(layer):
            if k==1:name=v.decode('utf-8')
            elif k==2:encoded.append(v)
            elif k==3:keys.append(v.decode('utf-8'))
            elif k==4:values.append(value(v))
            elif k==5:extent=v
            elif k==15:version=v
        assert version in (1,2) and extent>0
        assert name in ('ocean','depare','contours','soundings'),name
        for raw in encoded:
            props={};has_id=False;geometry=b'';kind=None
            for k,wire,v in fields(raw):
                if k==1:assert wire==0;has_id=True
                elif k==2:
                    assert wire==2;tags=[];pos=0
                    while pos<len(v):tag,pos=varint(v,pos);tags.append(tag)
                    assert len(tags)%2==0
                    for i in range(0,len(tags),2):
                        assert tags[i]<len(keys) and tags[i+1]<len(values),'Invalid MVT attribute index'
                        props[keys[tags[i]]]=values[tags[i+1]]
                elif k==3:kind=v
                elif k==4:assert wire==2;geometry=v
            assert geometry and kind in (1,2,3),'Missing MVT geometry/type'
            geometry_commands(geometry,kind)
            yield name,props,has_id,kind

def check_payload(encoded,zoom_mask):
    data=gzip.decompress(encoded) if encoded.startswith(b'\x1f\x8b') else encoded
    counts=collections.Counter();levels=collections.defaultdict(set)
    assert zoom_mask and not zoom_mask>>14
    def number(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
    for layer,props,has_id,kind in features(data):
        counts[layer]+=1
        if layer=='contours':
            assert kind==2
            depth=props['depth_abs_m']
            assert number(depth)
            for z in range(14):
                if zoom_mask&(1<<z):assert depth in (LOW if z<=10 else HIGH),(z,props);levels[z].add(depth)
        elif layer=='soundings':assert kind==1 and number(props['depth_m']) and 0<props['depth_m']<=500,props
        elif layer=='depare':assert kind==3 and number(props['drval1']) and number(props['drval2']) and 0<=props['drval1']<props['drval2']<=30,props
        elif layer=='ocean':assert kind==3 and not props and not has_id,'White-water payload has attributes/ID'
    return counts,levels

def index_archive(work,archive):
    from pmtiles.reader import Reader
    from pmtiles.tile import deserialize_directory,tileid_to_zxy
    import world_assembly as a
    file=work/archive['path'];index=work/'assembly/validation-index.json'
    sig=archive['sha256'];stamp=work/'assembly/validation-index.receipt.json'
    if index.exists() and stamp.exists():
        try:
            saved=json.loads(stamp.read_text())
            if saved['archive_sha256']==sig and saved['index_sha256']==a.digest(index):
                previous=json.loads(index.read_text())
                if previous['archive_sha256']==sig:return previous
        except (OSError,json.JSONDecodeError,KeyError):pass
    payloads={};addressed=0;last=-1;entries=0
    with file.open('rb') as f:
        r=Reader(lambda o,n:(f.seek(o),f.read(n))[1]);header=r.header();metadata=r.metadata()
        assert header['max_zoom']<=13 and int(header['tile_type'].value)==1
        assert 'ocean' in {v['id'] for v in metadata.get('vector_layers',[])}
        def directory(offset,length,depth=0):
            assert depth<4 and 0<=offset<=file.stat().st_size-length
            for e in deserialize_directory(r.get_bytes(offset,length)):
                if e.run_length:yield e
                else:yield from directory(header['leaf_directory_offset']+e.offset,e.length,depth+1)
        for e in directory(header['root_offset'],header['root_length']):
            assert e.tile_id>last,'Overlapping/unordered tile directory'
            end=e.tile_id+e.run_length-1;last=end
            z0=tileid_to_zxy(e.tile_id)[0];z1=tileid_to_zxy(end)[0];assert 0<=z0<=z1<=13
            mask=sum(1<<z for z in range(z0,z1+1));offset=e.offset
            assert offset>=0 and e.length>0 and offset+e.length<=header['tile_data_length']
            if offset in payloads:
                p=payloads[offset];assert p[0]==e.length;p[1]|=mask;p[2]+=e.run_length
            else:payloads[offset]=[e.length,mask,e.run_length]
            addressed+=e.run_length;entries+=1
            if entries%10000==0:
                if (work/'STOP').exists():raise RuntimeError('Validation indexing stopped; checkpoints retained')
                a.status(work,'Validation — indexing tile runs',addressed,header['addressed_tiles_count'])
        assert addressed==header['addressed_tiles_count']
        assert len(payloads)==header['tile_contents_count'],('Unreferenced or aliased payloads',len(payloads),header['tile_contents_count'])
    result=dict(archive_sha256=sig,base=header['tile_data_offset'],addressed_tiles=addressed,max_zoom=header['max_zoom'],
                rows=[[offset,*data] for offset,data in sorted(payloads.items())])
    atomic_json(index,result);atomic_json(stamp,dict(archive_sha256=sig,index_sha256=a.digest(index)));return result

def validate_batch(work,spec):
    counts=collections.Counter();instances=collections.Counter();levels=collections.defaultdict(set)
    with (work/spec['archive']['path']).open('rb') as f:
        for offset,length,mask,repeats in spec['rows']:
            f.seek(spec['base']+offset);encoded=f.read(length);assert len(encoded)==length
            c,lv=check_payload(encoded,mask);counts.update(c)
            instances.update({k:v*repeats for k,v in c.items()})
            for z,values in lv.items():levels[z].update(values)
    out=work/'assembly/validation'/(spec['key']+'.json')
    atomic_json(out,dict(status='passed',payloads=len(spec['rows']),unique_payload_features=dict(counts),feature_instances=dict(instances),levels={str(z):sorted(v) for z,v in levels.items()}))
    return [out]

def validate_archive(work,archive,slots):
    import world_assembly as a
    a.status(work,'Validation — reading tile directory',0,1)
    index=index_archive(work,archive);specs=[]
    for start in range(0,len(index['rows']),1000):
        specs.append(dict(key=f'validate-{start//1000}',kind='validate',archive=archive,base=index['base'],rows=index['rows'][start:start+1000]))
    results=a.run_jobs(work,'Payload validation',specs,slots)
    counts=collections.Counter();instances=collections.Counter();levels=collections.defaultdict(set)
    for result in results:
        r=json.loads((work/result['outputs'][0]['path']).read_text());assert r['status']=='passed';counts.update(r['unique_payload_features']);instances.update(r['feature_instances'])
        for z,values in r['levels'].items():levels[z].update(values)
    assert counts['ocean']>0
    report=dict(status='passed',coverage='Every unique MVT payload in every addressed zoom context',max_zoom=index['max_zoom'],
                unique_payloads_validated=len(index['rows']),addressed_tiles=index['addressed_tiles'],feature_instances=dict(instances),
                contour_levels_by_zoom={z:sorted(v) for z,v in levels.items()},parallel_jobs=slots)
    atomic_json(work/'state/chart-validation.json',report)

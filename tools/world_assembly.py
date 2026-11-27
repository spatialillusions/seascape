"""Portable, checkpointed overview preparation/encoding and encoded-tile assembly.

Production high-zoom archives are immutable. Overview ownership is by output
tile address, not by source shard. All requests/checkpoints contain relative paths.
"""
from pathlib import Path
import argparse,collections,concurrent.futures,datetime,hashlib,json,math,os,shutil,sys,time
from functools import lru_cache
from atomic_files import atomic_json
from portable_env import ROOT

GIB=1024**3
WORLD=20037508.342789244
FAN_IN=32

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()

@lru_cache(maxsize=1)
def recipe():
    return ''.join(digest(p) for p in [Path(__file__),ROOT/'repo/pipelines/chart_ocean.py',ROOT/'repo/pipelines/contour_run.py'])

def signature(spec):
    extra=''
    if spec['kind']=='validate':extra=digest(ROOT/'tools/world_validate.py')
    if spec['kind']=='package':extra=digest(ROOT/'tools/package_world.py')
    return hashlib.sha256((recipe()+extra+json.dumps(spec,sort_keys=True)).encode()).hexdigest()

def info(work,path):
    path=Path(path);return dict(path=path.relative_to(work).as_posix(),bytes=path.stat().st_size,sha256=digest(path))

def receipt(work,key,sig):
    p=work/'assembly/done'/f'{key}.json'
    if not p.exists():return None
    try:record=json.loads(p.read_text())
    except (OSError,json.JSONDecodeError):return None
    if record['signature']!=sig:return None
    for f in record['outputs']:
        p=work/f['path']
        if not p.is_file() or p.stat().st_size!=f['bytes'] or digest(p)!=f['sha256']:return None
    return record

@lru_cache(maxsize=8)
def shard_count(work):
    plan=work/'plan.json'
    return len(json.loads(plan.read_text())['cells']) if plan.exists() else 0

def status(work,step,completed,total,active=(),**extra):
    atomic_json(work/'status.json',dict(phase='assembly',completed_shards=extra.pop('completed_shards',shard_count(work)),
        assembly_step=step,assembly_completed=completed,assembly_total=total,active=list(active),
        free_gb=round(shutil.disk_usage(work).free/GIB,1),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**extra),best_effort=True)

def run_jobs(work,step,specs,slots):
    """Separate Python processes keep GEOS/serialization CPU work off the GIL."""
    import psutil,world_build
    specs=list(specs);done={};pending=[];active={};errors=[]
    for i,spec in enumerate(specs):
        key=spec['key'];sig=signature(spec);hit=receipt(work,key,sig)
        if hit:done[key]=hit
        else:pending.append((spec,sig))
        if i%100==0:status(work,step+' — checking checkpoints',len(done),len(specs),checked=i)
    def launch(spec,sig):
        key=spec['key'];request=work/'assembly/requests'/f'{key}.json'
        (work/'assembly/progress'/f'{key}.json').unlink(missing_ok=True)
        atomic_json(request,dict(spec=spec,signature=sig))
        scratch=work/'assembly/scratch'/key;(scratch/'state').mkdir(parents=True,exist_ok=True)
        env=world_build.build_environment(work)
        for k in ['TMP','TEMP','TMPDIR']:env[k]=(scratch/'tmp').as_posix()
        (scratch/'tmp').mkdir(exist_ok=True)
        env.update(SEASCAPE_STOP_FILE=(work/'STOP').as_posix(),CHART_MASK_CACHE_SIZE='1',TIPPECANOE_MAX_THREADS='2')
        world_build.run([world_build.PYTHON,'-u',Path(__file__).resolve(),'--work',work,'--job',request],scratch,env,work/'logs'/f'assembly-{key}.log')
        result=receipt(work,key,sig)
        if result is None:raise RuntimeError('Missing or damaged assembly checkpoint: '+key)
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,slots)) as pool:
        while pending or active:
            if (work/'STOP').exists():raise RuntimeError('Stopped by user; assembly checkpoints retained')
            while pending and not errors and len(active)<slots and psutil.virtual_memory().available>8*GIB:
                reserve=sum(s.get('scratch_bytes',GIB) for s in active.values())
                if shutil.disk_usage(work).free-reserve-pending[0][0].get('scratch_bytes',GIB)<64*GIB:break
                spec,sig=pending.pop(0);active[pool.submit(launch,spec,sig)]=spec
            details={}
            for s in active.values():
                p=work/'assembly/progress'/(s['key']+'.json')
                if p.exists():
                    try:details[s['key']]=json.loads(p.read_text())
                    except (OSError,json.JSONDecodeError):pass
            status(work,step,len(done),len(specs),[s['key'] for s in active.values()],parallel_jobs=slots,job_details=details)
            if not active:
                if errors:raise RuntimeError('; '.join(errors))
                if pending:raise RuntimeError('Insufficient live RAM/disk for assembly job; checkpoints retained')
                break
            finished,_=concurrent.futures.wait(active,timeout=3,return_when=concurrent.futures.FIRST_COMPLETED)
            for future in finished:
                spec=active.pop(future)
                try:done[spec['key']]=future.result()
                except BaseException as e:errors.append(str(e))
    if errors:raise RuntimeError('; '.join(errors))
    status(work,step,len(done),len(specs))
    return [done[s['key']] for s in specs]

def bounds(z,x,y):
    side=2*WORLD/2**z
    return (-WORLD+x*side,WORLD-(y+1)*side,-WORLD+(x+1)*side,WORLD-y*side)

def intersects(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]

def overview_jobs(cells):
    """85 individual z0–3 tiles + 256 disjoint z4 subtrees through z7."""
    for z in range(5):
        for x in range(2**z):
            for y in range(2**z):
                maxz=7 if z==4 else z
                b=bounds(z,x,y);pad=2*WORLD/2**maxz/512*8
                clip=[b[0]-pad,b[1]-pad,b[2]+pad,b[3]+pad]
                selected=[c for c in cells if intersects(bounds(*map(int,c.split('-'))),clip)]
                yield dict(key=f'overview-{z}-{x}-{y}',kind='overview',root=[z,x,y],minz=z,maxz=maxz,bounds=clip,cells=selected)

def parts(g,kind):
    if g.is_empty:return []
    if g.geom_type in kind:return [g]
    return [p for sub in getattr(g,'geoms',[]) for p in parts(sub,kind)]

def quantize(g,grid,layer):
    """One global grid; only remove collinear vertices after precision reduction.

    No independent nonzero Douglas-Peucker movement of shared depth boundaries.
    Point coordinates/source depths remain unchanged until ordinary MVT encoding.
    """
    import shapely
    if layer=='soundings':return g
    if not shapely.is_valid(g):g=shapely.make_valid(g)
    kind={'Polygon','MultiPolygon'} if layer in ('depare','ocean') else {'LineString','MultiLineString'}
    original=g
    try:
        g=shapely.set_precision(g,grid,mode='valid_output')
        g=shapely.simplify(g,0,preserve_topology=True)
        pieces=parts(g,kind)
        if not pieces:return shapely.GeometryCollection()
        if len(pieces)==1:return pieces[0]
        return shapely.union_all(pieces)
    except shapely.errors.GEOSException as error:
        # GEOS can fail when rounding valid coastal rings into coincident
        # edges. Precision reduction is an overview size optimization, never
        # permission to drop a band, erase a hole, or move a sounding. Retain
        # this valid input at full precision; the encoder applies its usual
        # tile grid. Other features follow the original path unchanged.
        import logging
        logging.warning('OVERVIEW_PRECISION_FALLBACK layer=%s grid_m=%s type=%s: preserving full-precision geometry (%s)',layer,grid,original.geom_type,error)
        assert shapely.is_valid(original),'Cannot preserve an invalid overview input'
        if original.geom_type in kind:return original
        pieces=parts(original,kind)
        if not pieces:return shapely.GeometryCollection()
        if len(pieces)==1:return pieces[0]
        restored=shapely.union_all([shapely.set_precision(p,0) for p in pieces],grid_size=0)
        assert shapely.is_valid(restored),'Full-precision dimension repair failed'
        return restored

def prepare_cell(work,spec):
    import geopandas as gpd,shapely,chart_ocean,contour_run
    from pyproj import Transformer
    from shapely.ops import transform
    from shapely.geometry import shape
    # FGB spatial queries may return a whole continental polygon. Restrict its
    # geometry to this stem BEFORE union/difference, rather than repeatedly
    # dissolving unrelated coastline on the other side of the continent.
    def bounded_mask(path,bbox):
        frame=chart_ocean.read_fgb(path,bbox=tuple(bbox),columns=[])
        assert frame.crs is not None and frame.crs.to_epsg()==3857
        pieces=[]
        for g in frame.geometry:
            part=shapely.clip_by_rect(g,*bbox)
            if not shapely.is_valid(part):part=shapely.make_valid(part)
            pieces.extend(chart_ocean.polygon_parts(part))
        return shapely.union_all(pieces)
    chart_ocean.mask_geometry=bounded_mask
    cell=spec['cell'];stem=spec['stem'];out=work/'assembly/prepared'/cell;out.mkdir(parents=True,exist_ok=True)
    xy=Transformer.from_crs(4326,3857,always_xy=True).transform
    rows=collections.defaultdict(list);fid=spec['index']*(1<<24);start=fid
    for tier,last in [(4,5),(6,6),(7,7)]:
        grid=2*WORLD/2**last/4096
        for folder,layer,columns in [('depare','depare',('drval1','drval2','sys','rank')),('contour','contours',('depth_m','depth_abs_m','sys'))]:
            path=work/'state/store'/folder/f'{stem}-t{tier}.fgb'
            if not path.stat().st_size:continue
            print('READING_TIER',cell,tier,layer,flush=True)
            frame=chart_ocean.read_fgb(str(path))
            if frame.empty:continue
            print('CLIPPING_TIER',cell,tier,layer,len(frame),flush=True)
            water=chart_ocean.ocean_clip_for_file(str(path),frame)
            for row in frame.itertuples():
                if getattr(row,'sys',None)!='m':continue
                if layer=='depare' and not getattr(row,'drval1',-1)>=0:continue
                if layer=='contours' and not 0<getattr(row,'depth_abs_m',0)<=500:continue
                geometry=chart_ocean.clip_geometry(row.geometry,water)
                geometry=quantize(transform(xy,geometry),grid,layer)
                if geometry.is_empty:continue
                props={k:contour_run._json_scalar(getattr(row,k)) for k in columns if getattr(row,k,None) is not None}
                white=layer=='depare' and props['drval1']>=30
                target='ocean' if white else layer
                if white:props={}
                rows[target].append(dict(geometry=geometry,minz=0 if white and tier==4 else tier,maxz=last,props=json.dumps(props),fid=0 if white else fid))
                fid+=1
            print('PREPARED_TIER',cell,tier,layer,len(frame),flush=True)
    source=work/'state/store/soundings'/f'{stem}.geojsons'
    # The same exact effective-water mask used for fills/contours gates soundings.
    ocean=None
    with source.open() as f:
        for line in f:
            ft=json.loads(line);tc=ft.get('tippecanoe',{});lo=tc.get('minzoom',0);hi=min(tc.get('maxzoom',7),7)
            if lo>hi:continue
            if ocean is None:ocean=chart_ocean.ocean_clip_for_file(str(work/'state/store/depare'/f'{stem}-t4.fgb'))
            point=shape(ft['geometry'])
            if not ocean.covers(point):continue
            assert 0<ft['properties']['depth_m']<=500
            rows['soundings'].append(dict(geometry=transform(xy,point),minz=lo,maxz=hi,props=json.dumps(ft['properties']),fid=fid));fid+=1
    assert fid-start<1<<24,'Overview ID reservation exhausted'
    outputs=[];counts={}
    for layer in ['ocean','depare','contours','soundings']:
        path=out/(layer+'.fgb');counts[layer]=len(rows[layer])
        if rows[layer]:
            tmp=out/(layer+'.part.fgb')
            gpd.GeoDataFrame(rows[layer],geometry='geometry',crs=3857).to_file(tmp,driver='FlatGeobuf',index=False)
            os.replace(tmp,path);outputs.append(path)
        else:path.unlink(missing_ok=True)
    summary=out/'summary.json';atomic_json(summary,dict(cell=cell,features=counts));outputs.append(summary)
    return outputs

def encode_overview(work,spec):
    import geopandas as gpd,shapely,contour_run
    from pyproj import Transformer
    from shapely.geometry import box,mapping
    from shapely.ops import transform
    from pmtiles.reader import Reader,all_tiles
    from pmtiles.writer import Writer
    from pmtiles.tile import zxy_to_tileid
    scratch=work/'assembly/scratch'/spec['key'];scratch.mkdir(parents=True,exist_ok=True)
    ll=Transformer.from_crs(3857,4326,always_xy=True).transform
    rectangle=box(*spec['bounds']);grid=2*WORLD/2**spec['maxz']/4096
    layers=[]
    for layer in ['ocean','depare','contours','soundings']:
        seq=scratch/(layer+'.geojsons');n=0
        with seq.open('w') as f:
            for cell in spec['cells']:
                path=work/'assembly/prepared'/cell/(layer+'.fgb')
                if not path.exists():continue
                frame=gpd.read_file(path,bbox=tuple(spec['bounds']),where=f"minz <= {spec['maxz']} AND maxz >= {spec['minz']}")
                for row in frame.itertuples():
                    geom=quantize(row.geometry.intersection(rectangle),grid,layer)
                    if geom.is_empty:continue
                    feat=dict(type='Feature',properties=json.loads(row.props),geometry=mapping(transform(ll,geom)),
                        tippecanoe=dict(minzoom=max(int(row.minz),spec['minz']),maxzoom=min(int(row.maxz),spec['maxz'])))
                    if layer!='ocean':feat['id']=int(row.fid)
                    f.write(json.dumps(feat,separators=(',',':'))+'\n');n+=1
        if n:layers.append((layer,str(seq)))
    out=work/'assembly/overview'/(spec['key']+'.pmtiles');out.parent.mkdir(parents=True,exist_ok=True)
    if not layers:out.write_bytes(b'');return [out]
    encoded=scratch/'encoded.pmtiles'
    # This is only the coarse display pyramid; data/shoreline at z8–13 is immutable.
    # Global/archipelago overview tiles must not coalesce away depth bands to
    # meet the old 500KB ceiling. Keep explicit headroom; the existing strategy
    # guard still fails rather than publishing any as-needed feature changes.
    contour_run._tippecanoe_run(layers,spec['minz'],spec['maxz'],str(encoded),False,maximum_tile_bytes=8*1024**2)
    tmp=out.with_suffix('.part.pmtiles');cz,cx,cy=spec['root'];count=0
    with encoded.open('rb') as src,tmp.open('wb') as dst:
        r=Reader(lambda o,n:(src.seek(o),src.read(n))[1]);header=r.header();metadata=r.metadata();writer=Writer(dst)
        for (z,x,y),data in all_tiles(r.get_bytes):
            if spec['minz']<=z<=spec['maxz'] and z>=cz and x>>(z-cz)==cx and y>>(z-cz)==cy:
                writer.write_tile(zxy_to_tileid(z,x,y),data);count+=1
        if count:
            keys=['tile_type','tile_compression','min_lon_e7','min_lat_e7','max_lon_e7','max_lat_e7','center_zoom','center_lon_e7','center_lat_e7']
            writer.finalize({k:header[k] for k in keys},metadata)
        else:writer.tile_f.close()
    os.replace(tmp,out)
    # Scratch is regenerated on interruption; published archives/checkpoints are retained.
    for seq in scratch.glob('*.geojsons'):seq.unlink()
    encoded.unlink(missing_ok=True)
    return [out]

def merge_batch(work,spec):
    import contour_run,subprocess
    inputs=[work/f['path'] for f in spec['inputs']]
    out=work/spec['output'];out.parent.mkdir(parents=True,exist_ok=True)
    if len(inputs)==1:
        shutil.copyfile(inputs[0],out);return [out]
    tmp=out.with_suffix('.part.pmtiles');lead=out.with_suffix('.lead.pmtiles')
    try:
        contour_run._union_layers_lead([str(p) for p in inputs],str(lead))
        cmd=[str(ROOT/'runtime/pmtiles.exe'),'merge',str(lead),*[str(p) for p in inputs[1:]],str(tmp)]
        assert len(subprocess.list2cmdline(cmd))<24000,'Merge command exceeds portable limit'
        tmp.unlink(missing_ok=True)
        subprocess.run(cmd,check=True)
        expected=sum(contour_run._tile_count(str(p)) for p in inputs)
        assert contour_run._tile_count(str(tmp))==expected,'Merge lost/duplicated tile addresses'
        subprocess.run([str(ROOT/'runtime/pmtiles.exe'),'verify',str(tmp)],check=True)
        os.replace(tmp,out)
    finally:
        lead.unlink(missing_ok=True);Path(str(lead)+'.json').unlink(missing_ok=True)
    return [out]

def execute(work,request):
    data=json.loads(request.read_text());spec=data['spec'];assert signature(spec)==data['signature']
    print('ASSEMBLY_JOB_START',spec['key'],spec['kind'],flush=True)
    os.chdir(work/'state')
    if spec['kind']=='prepare':outputs=prepare_cell(work,spec)
    elif spec['kind']=='overview':outputs=encode_overview(work,spec)
    elif spec['kind']=='merge':outputs=merge_batch(work,spec)
    elif spec['kind']=='validate':
        import world_validate
        outputs=world_validate.validate_batch(work,spec)
    elif spec['kind']=='cluster':
        import chart_cluster,subprocess
        out=work/spec['output'];tmp=out.with_suffix('.part.pmtiles')
        shutil.copyfile(work/spec['input']['path'],tmp)
        chart_cluster.cluster(str(tmp));os.replace(tmp,out);outputs=[out]
    elif spec['kind']=='package':
        import package_world
        package_world.package(work);outputs=[work/'output/world-depth.mapbundle',work/'output/manifest.json']
    else:raise ValueError('Unknown assembly job '+spec['kind'])
    atomic_json(work/'assembly/done'/(spec['key']+'.json'),dict(signature=data['signature'],outputs=[info(work,p) for p in outputs]))

def assemble(work,slots):
    plan=json.loads((work/'plan.json').read_text());cells=sorted(plan['cells']);prepared=[];high=[]
    lake=work/'state/store/selected-lakes.fgb'
    mask_signature=digest(ROOT/'support/coastline/conversion.json')+digest(ROOT/'reports/water-domain-policy.json')+(digest(lake) if lake.exists() else 'no-selected-lakes')
    for i,cell in enumerate(cells):
        record=json.loads((work/'completed'/f'{cell}.json').read_text())
        stem,=plan['cells'][cell]['core']
        coarse=[f for f in record['files'] if '-t4.fgb' in f['path'] or '-t6.fgb' in f['path'] or '-t7.fgb' in f['path'] or f['path'].endswith('.geojsons')]
        prepared.append(dict(key='prepare-'+cell,kind='prepare',cell=cell,stem=stem,index=i,source_files=coarse,mask_signature=mask_signature))
        file=next(f for f in record['files'] if f['path'].endswith('.pmtiles'))
        if file['bytes']:high.append({**file,'path':'state/'+file['path']})
    ready=run_jobs(work,'Overview preparation',prepared,slots)
    # The digest of prepared checkpoints changes whenever the recipe/inputs change.
    preparation_signature=hashlib.sha256(''.join(r['signature'] for r in ready).encode()).hexdigest()
    specs=[{**s,'prepared_signature':preparation_signature} for s in overview_jobs(cells)]
    low=run_jobs(work,'Overview encoding',specs,slots)
    archives=[f for r in low for f in r['outputs'] if f['bytes']]+high
    assert archives,'Nothing to assemble'
    level=0
    while len(archives)>1:
        specs=[]
        for n,start in enumerate(range(0,len(archives),FAN_IN)):
            group=archives[start:start+FAN_IN];key=f'merge-{level}-{n}'
            specs.append(dict(key=key,kind='merge',inputs=group,output=f'assembly/merged/{key}.pmtiles',scratch_bytes=sum(f['bytes'] for f in group)*3))
        results=run_jobs(work,f'Tile merge — level {level+1}',specs,slots)
        archives=[f for r in results for f in r['outputs']];level+=1
    final=run_jobs(work,'Payload deduplication',[dict(key='cluster-final',kind='cluster',input=archives[0],output='state/store/bundle/vector.pmtiles',scratch_bytes=archives[0]['bytes']*3)],1)[0]['outputs'][0]
    import world_validate
    world_validate.validate_archive(work,final,slots)
    run_jobs(work,'Packaging',[dict(key='package-final',kind='package',input=final,validation_sha256=digest(work/'state/chart-validation.json'),scratch_bytes=final['bytes']*2)],1)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--job',type=Path,required=True);a=p.parse_args()
    execute(a.work.resolve(),a.job.resolve())

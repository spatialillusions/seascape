"""Independent read-only GPKG envelope scan, bypassing every spatial index."""
from pathlib import Path
import sqlite3,math,json,time,argparse,hashlib
import shapely
from shapely.geometry import Point
parser=argparse.ArgumentParser()
parser.add_argument('--source',default='D:/nautical-charts/coastline/source/planet-261026-coastline-strict.gpkg')
parser.add_argument('--sha256')
parser.add_argument('--report',default='D:/seascape-world/reports/coast-independent-wkb-points.json')
args=parser.parse_args()
source=Path(args.source);initial_stat=source.stat();digest=None
if args.sha256:
    h=hashlib.sha256()
    with source.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024**2),b''):h.update(chunk)
    digest=h.hexdigest()
    assert digest==args.sha256,'Master hash mismatch'
    print('SOURCE_HASH_VERIFIED',digest,flush=True)
conn=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
def merc(lon,lat):
    return 6378137*math.radians(lon),6378137*math.log(math.tan(math.pi/4+math.radians(lat)/2))
samples=[('North America',-100,40,True),('South America',-60,-10,True),('Canada',-120,50,True),('Chile',-70,-30,True),('Europe',10,48,True),('Pacific',-140,0,False),('Atlantic',-30,0,False),('Lake Superior',-87,47.5,True),('Lake Baikal',108,53.5,True)]
checks=[dict(name=n,lon=lon,lat=lat,expected_land=expected,xy=merc(lon,lat),candidates=[]) for n,lon,lat,expected in samples]
start=time.time();scanned=0
for fid,blob in conn.execute('SELECT fid,geom FROM land_polygons NOT INDEXED'):
    header=blob[:72]
    assert header[:2]==b'GP'
    flags=header[3];kind=(flags>>1)&7
    assert kind in (1,2,3,4),(fid,'missing/unknown envelope',kind)
    skip=8+[0,32,48,48,64][kind]
    geometry=shapely.from_wkb(blob[skip:])
    left,bottom,right,top=geometry.bounds
    for check in checks:
        x,y=check['xy']
        if left<=x<=right and bottom<=y<=top:
            check['candidates'].append(fid)
            check.setdefault('exact',[]).append(dict(fid=fid,valid=bool(geometry.is_valid),covers=bool(geometry.covers(Point(x,y))),bounds=geometry.bounds))
    scanned+=1
    if scanned%100000==0:print('GEOMETRIES',scanned,round(time.time()-start,1),flush=True)
for check in checks:
    check['actual_land']=any(g['covers'] for g in check.get('exact',[]))
    check['passed']=check['actual_land']==check['expected_land']
assert source.stat().st_mtime_ns==initial_stat.st_mtime_ns and source.stat().st_size==initial_stat.st_size,'Master changed during read'
report=dict(source=str(source),sha256=digest,read_only=True,spatial_index_used=False,header_envelope_used=False,scanned_features=scanned,seconds=time.time()-start,all_samples_passed=all(c['passed'] for c in checks),samples=checks)
out=Path(args.report);out.write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
assert report['all_samples_passed'],'Coverage regression'

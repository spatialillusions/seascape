import sys,time
sys.path.insert(0,'/app/pipelines')
import soundings_run as s
real=s._repair
calls=0
def compare(src,nodata,bbox,pts,z,child_z):
 global calls
 baseline=real(src,nodata,bbox,list(pts),z,child_z,indexed=False)
 indexed=real(src,nodata,bbox,list(pts),z,child_z,indexed=True)
 assert baseline==indexed, 'Indexed repair changed selected soundings'
 calls+=1
 return indexed
s._repair=compare
s._check()
assert calls>=3,calls
print('REPAIR_SPATIAL_INDEX_PARITY_PASSED',calls,flush=True)

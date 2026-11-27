import os,sys
sys.path.insert(0,'/app/pipelines');os.chdir('/state')
import seam_check
seam_check.ON_EDGE_PIXELS=1e-5
print('Strict seam test: only endpoints on the actual boundary count',flush=True)
ok=True
for tier in ['t9','t11','t13']:
 for mode in ['contours','depare']:
  ok=seam_check._run_pair(mode,'6-35-18-10','6-35-19-10',tiers=(tier,tier)) and ok
assert ok,'Baltic seam check failed'
print('BALTIC_SHARED_SEAM_PASSED',flush=True)

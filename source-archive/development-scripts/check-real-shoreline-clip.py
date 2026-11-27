import os,sys,time
sys.path.insert(0,'/app/pipelines');os.chdir('/state')
import contour_run
stem='6-35-17-10'
for tier in [4,6,7,9,11,13]:
 for layer,cols in [('contour',('depth_m','depth_abs_m','sys')),('depare',('drval1','drval2','sys','rank'))]:
  path=f'store/{layer}/{stem}-t{tier}.fgb'
  if not os.path.getsize(path):continue
  print('START',path,flush=True);t=time.monotonic()
  _,ids=contour_run._fgb_to_seq([path],cols,lambda p:tier,f'/tmp/clip-benchmark-{layer}.seq',layer,str,0,13)
  print('PASS',path,'seconds',round(time.monotonic()-t,2),'features',len(ids),flush=True)

import os,sys,tempfile,subprocess,json
sys.path.insert(0,'/app/pipelines');os.chdir('/state')
import contour_run
from pmtiles.reader import Reader,MmapSource
with tempfile.TemporaryDirectory(prefix='chart-wrapper-check-') as d:
 contour_run._cell_archive=lambda cell:d+'/final.pmtiles'
 contour_run._cell_sidecar=lambda cell:d+'/ids.json'
 contour_run.bundle_cell_stable('6-34-18')
 subprocess.run(['pmtiles','verify',d+'/final.pmtiles'],check=True)
 with open(d+'/final.pmtiles','rb') as f:
  h=Reader(MmapSource(f)).header()
  assert h['max_zoom']==13,h
 assert os.path.getsize(d+'/ids.json')>0
 print('NATIVE_VECTOR_WRAPPER_PASSED',h['addressed_tiles_count'],flush=True)

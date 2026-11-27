import chart_ocean
from pathlib import Path
count=0
for tier in [4,6,7]:
 path=f'/state/store/depare/6-33-16-10-t{tier}.fgb'
 frame=chart_ocean.read_fgb(path,bbox=(11.2435,64.3389,11.2438,64.3392))
 water=chart_ocean.ocean_clip_for_file(path,frame)
 for row in frame.itertuples():
  if row.sys!='m' or not (row.drval1>=0 and row.drval2<=30):continue
  result=chart_ocean.clip_geometry(row.geometry,water)
  assert result.is_valid
  count+=1
  print('clipped',tier,row.drval1,row.drval2,flush=True)
assert count
print('ACTUAL_SHORELINE_RETRY_PASSED',count,flush=True)

import json,subprocess
p='/tmp/decoder-probe.geojsons'
open(p,'w').write(json.dumps({'type':'Feature','properties':{'depth_abs_m':5},'geometry':{'type':'Point','coordinates':[20,58]}})+'\n')
subprocess.run(['tippecanoe','-q','-f','-Z','8','-z','8','-l','contours','-o','/tmp/decoder-probe.pmtiles',p],check=True)
for flags in [['-c','-f'],['-c'],[]]:
 r=subprocess.run(['tippecanoe-decode',*flags,'/tmp/decoder-probe.pmtiles'],capture_output=True,text=True,check=True)
 print(repr(flags),r.stdout[:2000],flush=True)

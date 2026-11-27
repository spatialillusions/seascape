import pickle,shapely,numpy as np
from scipy.spatial import cKDTree
from chart_smooth import _pass
with open('/work/coarse-smoothing-failure.pickle','rb') as f:d=pickle.load(f)
for key in ['original','result','candidate']:
 g=d[key]
 print(key,'precision',shapely.get_precision(g),'valid',shapely.coverage_is_valid(g),'invalid-length',shapely.length(shapely.coverage_invalid_edges(g)).sum(),flush=True)
out,coords,sources,parts=_pass(d['result'],.25,d['extra'])
invalid=shapely.coverage_invalid_edges(out)
p=shapely.get_coordinates(invalid)
distance,nearest=cKDTree(coords).query(p)
print('bad coords',len(p),'distance-to-candidate',np.percentile(distance,[0,50,90,100]),'unpinned',sum(int(sources[i]) not in d['extra'] for i in nearest),flush=True)
for g in invalid:
 if not g.is_empty:print(str(g)[:1200],flush=True);break

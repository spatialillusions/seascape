import pickle,shapely
import chart_smooth
with open('/work/coarse-smoothing-failure.pickle','rb') as f:d=pickle.load(f)
out=chart_smooth.round_coverage(d['original'])
assert shapely.coverage_is_valid(out)
assert shapely.is_valid(out).all()
print('ACTUAL_COARSE_PARTITION_PASSED',flush=True)

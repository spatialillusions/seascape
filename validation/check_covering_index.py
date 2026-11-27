from pathlib import Path
import os,json,time,random
import mercantile,mosaic,aggregation_reproject
from portable_env import ROOT
work=ROOT/'validation/covering-index';folder=work/'store/aggregation';folder.mkdir(parents=True,exist_ok=True);os.chdir(work)
stems=[f'8-{x}-{y}-8' for x in range(256) for y in range(256)]
(folder/'covering.txt').write_text('\n'.join(stems)+'\n')
random.seed(17);queries=random.sample(stems,20);start=time.perf_counter()
for stem in queries:
    z,x,y,_=map(int,stem.split('-'))
    for halo in [0,1000,160000]:
        l,b,r,t=aggregation_reproject.buffered_bounds(mercantile.Tile(x,y,z),halo)
        expected=[]
        for other in sorted(stems):
            sz,sx,sy,_=map(int,other.split('-'));v=mercantile.xy_bounds(mercantile.Tile(sx,sy,sz))
            if v.left<r and v.right>l and v.bottom<t and v.top>b:expected.append(other)
        assert mosaic.intersecting_tiles(stem,halo)==expected,(stem,halo)
correctness=time.perf_counter()-start;start=time.perf_counter()
for stem in stems[:10000]:mosaic.intersecting_tiles(stem,160000)
seconds=time.perf_counter()-start
# Cache invalidation after the covering is replaced.
(folder/'covering.txt').write_text('8-100-100-8\n')
assert mosaic.intersecting_tiles('8-100-100-8',1000)==['8-100-100-8']
report=dict(status='passed',covering_stems=65536,brute_force_equivalent_queries=60,indexed_benchmark_queries=10000,indexed_seconds=seconds,correctness_seconds=correctness,cache_invalidation=True)
(ROOT/'reports/covering-index-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

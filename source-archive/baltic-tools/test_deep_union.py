"""Regression: exact white coverage survives a failed optional dissolve."""
import json,tempfile
from pathlib import Path
from unittest.mock import patch
import shapely
from shapely.geometry import Polygon,box,shape
import chart_ocean

island=Polygon([(0,0),(10,0),(10,10),(0,10)],holes=[[(2,2),(2,4),(4,4),(4,2)]])
parts=[island,box(10,0,20,10)]
with patch.object(shapely,'union_all',side_effect=shapely.errors.GEOSException('fixture dissolve failure')):
    fallback=chart_ocean.deep_fill_geometries(parts)
assert all(a.equals_exact(b,0) for a,b in zip(parts,fallback)) and len(fallback)==2
assert not fallback[0].covers(shapely.Point(3,3)), 'Island hole lost'
assert chart_ocean.deep_fill_geometries([])==[]
assert all(g.is_valid for g in chart_ocean.deep_fill_geometries([Polygon([(0,0),(2,2),(0,2),(2,0)])]))

reports=[]
for path in sorted(Path('store/depare').glob('6-33-16-10-t*.fgb')):
    print('TEST_REAL_INPUT',path,flush=True)
    with tempfile.TemporaryDirectory() as directory:
        destination=Path(directory)/'white.geojsonseq'
        n=chart_ocean.write_depth_seq([str(path)],str(destination),8,13)
        emitted=0
        for line in destination.open():
            feature=json.loads(line);g=shape(feature['geometry'])
            assert g.is_valid and not g.is_empty
            assert feature['properties']=={},'Breaks white tile reuse'
            emitted+=1
        assert emitted==n
        reports.append(dict(input=str(path),features=n))
assert len(reports)==6,'Missing failed-cell tier fixtures'
Path('/state/deep-union-regression.json').write_text(json.dumps(dict(status='passed',fixtures=reports),indent=2))
print('DEEP_UNION_REGRESSION_PASSED',flush=True)

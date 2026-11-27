import geopandas as gpd
from shapely.geometry import box
from pathlib import Path
import os
base=Path(os.environ['SEASCAPE_RELOCATION_TEST_ROOT'])
assert base.name.startswith('seascape-relocation-test-')
gpd.GeoDataFrame({'kind':['physical']},geometry=[box(0,0,1,1)],crs=3857).to_file(base/'seascape-world/support/masks/water.fgb',driver='FlatGeobuf')

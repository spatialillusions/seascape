from pathlib import Path
import os
ROOT=Path(__file__).resolve().parent.parent
def environment(work,online=False):
    work=Path(work).resolve();env=os.environ.copy()
    runtime=ROOT/'runtime';python=runtime/'python';gdal=runtime/'gdal'
    paths=[python,python/'Scripts',gdal/'Library/bin',runtime/'cygwin/bin',runtime,Path(os.environ['SystemRoot'])/'System32']
    env.update(PATH=os.pathsep.join(map(str,paths)),SEASCAPE_PORTABLE='1',
               SEASCAPE_ARCHIVE_ROOT=str(ROOT.parent/'seascape-data'),
               SEASCAPE_ROOT=ROOT.as_posix(),SOURCES_DIR=os.environ.get('SEASCAPE_SOURCES_DIR',(ROOT/'repo/sources').as_posix()),
               LOCAL_ARCHIVE_ONLY='1',PROJ_NETWORK='OFF',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',
               GDAL_DATA=(gdal/'Library/share/gdal').as_posix(),
               GDAL_NUM_THREADS='2',GDAL_CACHEMAX='256',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2',
               NUMEXPR_MAX_THREADS='2',POLARS_MAX_THREADS='2',
               TMP=(work/'scratch/tmp').as_posix(),TEMP=(work/'scratch/tmp').as_posix(),TMPDIR=(work/'scratch/tmp').as_posix(),
               CHART_OVERLAY='1',MAX_CHILD_Z='13',MACROTILE_Z='8',NUM_OVERVIEWS='4',
               SMOOTH_DEM_SIGMA='1.5',SMOOTH_DEM_SIGMA_DEEP='4',SMOOTH_MASK_SIGMA='1',SMOOTH_POND_FILL_MM2='0',
               VECTOR_SCRATCH=(work/'scratch/vector').as_posix(),MERGE_SCRATCH=(work/'scratch/merge').as_posix(),
               LANDMASK=(ROOT/'support/masks/land.fgb').as_posix(),
               WATERMASK=(ROOT/'support/masks/water.fgb').as_posix(),
               LANDRASTER=(ROOT/'support/masks/land-z8.tif').as_posix(),
               SEASCAPE_ALLOW_NETWORK='1' if online else '0')
    for name in ['BBOX','SOURCE_VSI_BASE','BASH_ENV','PYTHONPATH','UV_PROJECT_ENVIRONMENT',
                 'PROJ_LIB','PROJ_DATA','GDAL_DRIVER_PATH','GDAL_CONFIG_FILE','GDAL_PAM_PROXY_DIR','CPL_TMPDIR']:
        env.pop(name,None)
    for name in ['scratch/tmp','scratch/vector','scratch/merge','state']:(work/name).mkdir(parents=True,exist_ok=True)
    return env

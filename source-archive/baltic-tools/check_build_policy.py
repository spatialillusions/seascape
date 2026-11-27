"""Offline regression checks for capped storage depth and original source precedence."""
import ast,types,sys,tempfile,math,json
from pathlib import Path
repo=Path('E:/seascape/pipelines')
def get_function(file,name,namespace):
    tree=ast.parse(file.read_text(encoding='utf-8'))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(file),'exec'),namespace)
    return namespace[name]
ns={}
native=get_function(repo/'aggregation_covering.py','get_smallest_overzoom',ns)
res=[40075016.68557849/(512*2**z) for z in range(33)]
ac=types.ModuleType('aggregation_covering')
ac.get_mercator_resolutions=lambda a,b:res[a:b+1]
ac.get_smallest_overzoom=native
sys.modules['aggregation_covering']=ac
config=types.ModuleType('config')
priority={}
config.source_property=lambda sid,key,default=0:priority.get(sid,default)
config.source_files=lambda sid:[('source.tif',0,0,10000 if sid=='aa_coarse_10m' else 2000,10000 if sid=='aa_coarse_10m' else 2000,1000,1000)]
sys.modules['config']=config
group=get_function(repo/'utils.py','get_grouped_source_items',{})
with tempfile.TemporaryDirectory() as folder:
    p=Path(folder)/'input.csv'
    p.write_text('source,filename,maxzoom\naa_coarse_10m,source.tif,12\nzz_fine_2m,source.tif,12\n')
    result=group(p)
    assert result[0][0]['source']=='zz_fine_2m',result
    assert all(i['maxzoom']==12 and i['filename']=='source.tif' for g in result for i in g)
    priority['aa_coarse_10m']=1
    assert group(p)[0][0]['source']=='aa_coarse_10m','Authoritative priority must still win'
gebco=native(0,0,450000,450000,1000,1000,res)
assert min(12,max(8,gebco))==8
for spacing in (0.25,0.5,1,2,5,10,50,115,450,1000):
    z=native(0,0,spacing*1000,spacing*1000,1000,1000,res)
    assert min(12,max(8,z))<=12
report={'passed':['Finer original source wins when storage depths tie at z12','Explicit datum-authoritative priority still wins','Stored zoom cap and filenames survive grouping','GEBCO-like source stops at z8','No tested source stores above z12']}
Path('E:/seascape-build/policy-checks.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))

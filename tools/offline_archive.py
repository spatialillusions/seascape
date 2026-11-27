"""Resolve the frozen archive by URL identity, never by its old E: drive letter."""
from pathlib import Path
from functools import lru_cache
import os,sqlite3,hashlib,urllib.parse

@lru_cache(maxsize=1)
def root():return Path(os.environ['SEASCAPE_ARCHIVE_ROOT']).resolve()

@lru_cache(maxsize=1)
def records():
    connection=sqlite3.connect(root().joinpath('manifest.sqlite').as_uri()+'?mode=ro',uri=True)
    rows=connection.execute('SELECT source,url,path,bytes,status FROM assets ORDER BY source,url').fetchall()
    connection.close();result={}
    for sid,url,stored,size,status in rows:
        if status!='complete':raise RuntimeError('Incomplete archive input: '+url)
        parts=Path(stored.replace('\\','/')).parts
        if 'raw' not in parts:raise ValueError('Unsafe archived path: '+stored)
        relative=parts[parts.index('raw')+1:]
        if not relative or any(p in ('.','..','') or ':' in p for p in relative):
            raise ValueError('Archive path escapes raw/: '+stored)
        # D: is exFAT (no symlinks). Validate components lexically rather than
        # reopening all 11,785 original files for Windows realpath on every
        # shard startup. resolve() below still verifies the requested file/size.
        path=root().joinpath('raw',*relative)
        result[(sid,hashlib.sha256(url.encode()).hexdigest()[:16])]=(url,path,size)
    return result

def urls(source):return [r[0] for (sid,key),r in records().items() if sid==source]

def resolve(source,key):
    if (source,key) not in records():raise FileNotFoundError(f'No frozen archive entry: {source}/{key}')
    url,path,size=records()[(source,key)]
    if not path.is_file() or path.stat().st_size!=size:raise FileNotFoundError('Missing or wrong-sized archived input: '+str(path))
    return path.as_posix()

@lru_cache(maxsize=None)
def object_map(source):
    result={}
    for (sid,h),(url,path,size) in records().items():
        if sid!=source:continue
        u=urllib.parse.urlsplit(url);key=urllib.parse.unquote(u.path.lstrip('/'))
        result[key]=h
        if u.netloc=='s3.amazonaws.com':result[key.split('/',1)[1]]=h
    return result

def object_path(source,key):
    try:return resolve(source,object_map(source)[key])
    except KeyError:raise FileNotFoundError(f'No frozen raw object: {source}/{key}')

"""Process-local Windows adapters. Enabled only by the portable launcher.

The scientific algorithms remain in the copied Seascape repository. This module
provides the POSIX shell used by its CLI calls, portable paths, and safe copying
where Windows/exFAT cannot create hard links. No registry changes are made.
"""
import os
if os.name=='nt' and os.environ.get('SEASCAPE_PORTABLE')=='1':
    import subprocess,glob,tempfile,shutil,re
    from pathlib import Path
    ROOT=Path(__file__).resolve().parent.parent
    BASH=ROOT/'runtime/cygwin/bin/bash.exe'
    # Python wheels bundle their own GDAL version. Never load the standalone
    # CLI's newer driver plugins into rasterio/pyogrio's GDAL library.
    os.environ.pop('GDAL_DRIVER_PATH',None)
    os.environ.pop('PROJ_DATA',None)
    os.environ.pop('PROJ_LIB',None)
    _Popen=subprocess.Popen
    def forward_path(path):
        if isinstance(path,bytes):return os.fsencode(forward_path(os.fsdecode(path)))
        path=os.fspath(path).replace('\\','/')
        # Win32 device namespaces cannot cross the Cygwin/Bash boundary.
        # Preserve ordinary drive and UNC addressing, not the //?/ marker.
        if re.match(r'(?i)^//\?/[A-Z]:/',path):return path[4:]
        if path.lower().startswith('//?/unc/'):return '//'+path[8:]
        return path
    def shell_paths(command):
        # Only drive-rooted path tokens are normalized; SQL/JSON escapes are
        # otherwise preserved. Configured build roots must not contain spaces.
        command=re.sub(r'(?i)(?:\\\\\?\\UNC\\|//\?/UNC/)[^\s\'";|<>]*',lambda m:forward_path(m.group()),command)
        return re.sub(r'(?i)(?:(?:\\\\\?\\|//\?/))?\b[A-Z]:[\\/][^\s\'";|<>]*',lambda m:forward_path(m.group()),command)
    class PortablePopen(_Popen):
        def __init__(self,args,*pos,**kw):
            # Background Windows processes may inherit an unusable console
            # input handle. Cygwin then closes fd 0 and Go's modernc libc
            # panics during initialization, even for PMTiles commands that
            # never read input. These build tools are noninteractive. Supply
            # a real NUL handle while preserving explicit pipes/file inputs.
            if len(pos)>=3:
                if pos[2] is None:pos=pos[:2]+(subprocess.DEVNULL,)+pos[3:]
            elif kw.get('stdin') is None:kw['stdin']=subprocess.DEVNULL
            child_env=dict(kw.get('env') or os.environ)
            for name in ['SEASCAPE_ROOT','SEASCAPE_ARCHIVE_ROOT','SEASCAPE_SHARED_SOURCE_ROOT','SEASCAPE_STOP_FILE',
                         'SOURCES_DIR','LANDMASK','LANDRASTER','WATERMASK','CHART_LAKEMASK','TMP','TEMP','TMPDIR',
                         'VECTOR_SCRATCH','MERGE_SCRATCH','GDAL_DATA']:
                if name in child_env:child_env[name]=forward_path(child_env[name])
            if 'PATH' in child_env:child_env['PATH']=os.pathsep.join(forward_path(p) for p in child_env['PATH'].split(os.pathsep))
            child_env['GDAL_DRIVER_PATH']=(ROOT/'runtime/gdal/Library/lib/gdalplugins').as_posix()
            child_env['PROJ_DATA']=(ROOT/'runtime/gdal/Library/share/proj').as_posix()
            child_env.pop('PROJ_LIB',None)
            kw['env']=child_env
            if kw.get('shell') and isinstance(args,str):
                args=[str(BASH),'--noprofile','--norc','-c',shell_paths(args)]
                kw['shell']=False;kw.pop('executable',None)
            super().__init__(args,*pos,**kw)
    subprocess.Popen=PortablePopen
    _glob=glob.glob
    def portable_glob(*a,**kw):return [forward_path(p) for p in _glob(*a,**kw)]
    glob.glob=portable_glob
    _mkdtemp=tempfile.mkdtemp
    def portable_mkdtemp(*a,**kw):return forward_path(_mkdtemp(*a,**kw))
    tempfile.mkdtemp=portable_mkdtemp
    _mkstemp=tempfile.mkstemp
    def portable_mkstemp(*a,**kw):
        fd,path=_mkstemp(*a,**kw);return fd,forward_path(path)
    tempfile.mkstemp=portable_mkstemp
    archive=Path(os.environ.get('SEASCAPE_ARCHIVE_ROOT',ROOT.parent/'seascape-data')).resolve()
    def archived(path):
        try:return Path(path).resolve().is_relative_to(archive)
        except (TypeError,ValueError,OSError):return False
    _link=os.link
    def portable_link(src,dst,*a,**kw):
        # Archive files are always copied when a writable staged raster is
        # required. Never create an alias that could mutate original samples.
        if archived(src):return shutil.copy2(src,dst)
        try:return _link(src,dst,*a,**kw)
        except OSError:return shutil.copy2(src,dst)
    os.link=portable_link
    _remove=os.remove;_unlink=os.unlink;_replace=os.replace;_rename=os.rename
    def guarded_remove(path,*a,**kw):
        if archived(path):raise PermissionError('Portable build cannot remove an archived original: '+str(path))
        return _remove(path,*a,**kw)
    def guarded_unlink(path,*a,**kw):
        if archived(path):raise PermissionError('Portable build cannot unlink an archived original: '+str(path))
        return _unlink(path,*a,**kw)
    def guarded_replace(src,dst,*a,**kw):
        if archived(src) or archived(dst):raise PermissionError('Portable build cannot replace an archived original')
        return _replace(src,dst,*a,**kw)
    def guarded_rename(src,dst,*a,**kw):
        if archived(src) or archived(dst):raise PermissionError('Portable build cannot rename an archived original')
        return _rename(src,dst,*a,**kw)
    os.remove=guarded_remove;os.unlink=guarded_unlink;os.replace=guarded_replace;os.rename=guarded_rename
    if os.environ.get('SEASCAPE_ALLOW_NETWORK')!='1':
        import socket
        _connect=socket.socket.connect;_connect_ex=socket.socket.connect_ex
        def offline_connect(sock,address):
            if isinstance(address,tuple) and address[0] not in ('127.0.0.1','::1','localhost'):
                raise PermissionError('Offline build attempted a network connection: '+str(address))
            return _connect(sock,address)
        def offline_connect_ex(sock,address):
            if isinstance(address,tuple) and address[0] not in ('127.0.0.1','::1','localhost'):
                raise PermissionError('Offline build attempted a network connection: '+str(address))
            return _connect_ex(sock,address)
        socket.socket.connect=offline_connect;socket.socket.connect_ex=offline_connect_ex

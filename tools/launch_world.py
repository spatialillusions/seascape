"""Logged bootstrap, preflight and verified native controller startup."""
from pathlib import Path
import argparse,datetime,faulthandler,json,logging,os,platform,subprocess,sys,time,traceback,uuid
from atomic_files import atomic_json
ROOT=Path(__file__).resolve().parent.parent

def atomic(path,value):
    return atomic_json(path,value,best_effort=Path(path).name=='status.json')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--work',type=Path,default=ROOT/'work');p.add_argument('--cores',type=int,default=24)
    p.add_argument('--memory-gb',type=int,default=112);p.add_argument('--foreground',action='store_true')
    p.add_argument('--parallel-shards',type=int,choices=range(129),default=8)
    p.add_argument('--diagnose-only',action='store_true');a=p.parse_args()
    work=a.work.resolve();logs=work/'logs';logs.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',
                        handlers=[logging.FileHandler(logs/'launcher.log',encoding='utf-8'),logging.StreamHandler(sys.stdout)],force=True)
    crash=(logs/'launcher-native-crash.log').open('a',encoding='utf-8');faulthandler.enable(file=crash,all_threads=True)
    log=logging.getLogger('startup');phase='bootstrap'
    def status(name,**kw):
        atomic(work/'status.json',dict(phase=name,launcher_pid=os.getpid(),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**kw))
    def checked_exit(process,label):
        code=process.poll()
        if code is not None and code!=0:raise RuntimeError(f'{label} exited {code} (0x{code & 0xffffffff:08X}); see {logs}')
        return code
    try:
        log.info('BOOTSTRAP root=%s work=%s executable=%s cwd=%s',ROOT,work,sys.executable,Path.cwd())
        log.info('Python=%s Windows=%s architecture=%s',sys.version,platform.platform(),platform.machine())
        from portable_env import environment
        env=environment(work)
        for name in ['SEASCAPE_ROOT','SEASCAPE_ARCHIVE_ROOT','SOURCES_DIR','PATH','GDAL_DATA','PROJ_NETWORK','TEMP']:
            log.info('ENV %s=%s',name,env.get(name))
        atomic(logs/'resolved-paths.json',dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),root=str(ROOT),work=str(work),python=sys.executable,cwd=str(Path.cwd()),
               raw_archive=env['SEASCAPE_ARCHIVE_ROOT'],python_search_path=sys.path,environment={k:env[k] for k in ['PATH','GDAL_DATA','TEMP','SOURCES_DIR','SEASCAPE_ARCHIVE_ROOT']}))
        import psutil
        pidfile=work/'controller-pid.json'
        if pidfile.exists():
            previous=json.loads(pidfile.read_text())
            try:
                owner=psutil.Process(previous['pid']);cmd=' '.join(owner.cmdline())
                if 'world_build.py' in cmd:
                    raise RuntimeError(f'A build controller is already running (PID {owner.pid}). Use Status.ps1 or Stop.ps1.')
            except psutil.NoSuchProcess:log.info('Discarding stale controller PID %s',previous['pid'])
            except psutil.AccessDenied:raise RuntimeError('Cannot inspect previous controller PID; check Task Manager before starting another build')
        phase='preflight';status(phase)
        command=[str(ROOT/'runtime/python/python.exe'),'-X','faulthandler','-u',str(ROOT/'tools/offline_preflight.py'),'--work',str(work),'--full']
        log.info('PREFLIGHT command=%s log=%s',command,logs/'preflight.log')
        with (logs/'preflight.log').open('a',encoding='utf-8') as output:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
            last=0
            while process.poll() is None:
                if time.monotonic()-last>=10:log.info('Preflight running PID=%s',process.pid);last=time.monotonic();status(phase,child_pid=process.pid)
                time.sleep(.5)
            checked_exit(process,'Preflight')
        report=json.loads((work/'preflight.json').read_text())
        if report.get('status')!='passed':raise RuntimeError('Preflight failed; see preflight.json and logs/preflight.log')
        log.info('PREFLIGHT PASSED raw_assets=%s free_GiB=%s',report.get('raw_assets'),report.get('free_disk_gb'))
        if a.diagnose_only:status('diagnostics_passed');log.info('Diagnostics complete; no build started');return 0
        stop=work/'STOP'
        if stop.exists():stop.unlink()
        phase='controller_starting';status(phase)
        token=uuid.uuid4().hex;env['SEASCAPE_LAUNCH_TOKEN']=token
        command=[str(ROOT/'runtime/python/python.exe'),'-X','faulthandler','-u',str(ROOT/'tools/world_build.py'),
                 '--work',str(work),'--cores',str(a.cores),'--memory-gb',str(a.memory_gb),'--parallel-shards',str(a.parallel_shards)]
        log.info('CONTROLLER command=%s log=%s',command,logs/'controller.log')
        with (logs/'controller.log').open('a',encoding='utf-8') as output:
            flags=0 if a.foreground else subprocess.CREATE_NO_WINDOW
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=flags)
        atomic(pidfile,dict(pid=process.pid,command=command,create_time=psutil.Process(process.pid).create_time()))
        deadline=time.monotonic()+120;last=0
        while True:
            code=checked_exit(process,'Controller')
            if code==0:
                current=json.loads((work/'status.json').read_text())
                if current.get('phase')!='complete':raise RuntimeError('Controller exited before startup/completion confirmation')
                log.info('Controller completed successfully');return 0
            ready=work/'controller-startup.json'
            if ready.exists():
                confirmation=json.loads(ready.read_text())
                if confirmation.get('launch_token')==token and confirmation.get('pid')==process.pid:break
            if time.monotonic()>deadline:
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                raise RuntimeError('Controller did not confirm startup within 120 seconds; owned process stopped')
            if time.monotonic()-last>=10:log.info('Waiting for controller confirmation PID=%s',process.pid);last=time.monotonic()
            time.sleep(.5)
        time.sleep(2);checked_exit(process,'Controller')
        phase='controller'
        log.info('CONTROLLER CONFIRMED pid=%s token=%s',process.pid,token)
        print(f'Build controller confirmed. PID {process.pid}. Progress: {work / "status.json"}. Logs: {logs}',flush=True)
        if a.foreground:
            log.info('Foreground mode: waiting for controller; output is saved in logs/controller.log')
            code=process.wait();checked_exit(process,'Controller');return code
        return 0
    except BaseException as error:
        log.exception('STARTUP FAILED during %s',phase)
        atomic(logs/'startup-error.json',dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),phase=phase,error=str(error),traceback=traceback.format_exc(),root=str(ROOT),work=str(work)))
        if 'already running' not in str(error):status('stopped' if (work/'STOP').exists() else 'needs_attention',error=str(error),failed_phase=phase)
        return 1
    finally:
        faulthandler.disable();crash.close()

if __name__=='__main__':raise SystemExit(main())

"""Second pass with engine_v5: one repository at a time on the fast disk. python pipeline5.py <project> <repos|sealed|extra> <workers> [all] [names...]
Smallest repositories first. Waits while the laptop runs on a low battery."""
import pickle,subprocess,sys,time,json,os,shutil,threading,ctypes;from pathlib import Path;from concurrent.futures import ThreadPoolExecutor
R=Path('D:/ConflictRadar-v5');FAST=Path('D:/ConflictRadar-v5/fast/repos');P,F,n=sys.argv[1:4];ALL=['all'] if 'all' in sys.argv[4:] else [];DIRECT='direct' in sys.argv[4:];FINAL='final' in sys.argv[4:] or DIRECT;ONLY=[a for a in sys.argv[4:] if '/' in a];SRC='sealed' if F=='sealed' else 'repos'
J=json.load(open(P+'/evaluation/protocol_v5.json'))['repositories'];role='sealed_test_v5' if F=='sealed' else 'development';N=[r['repository'] for r in J if r['role']==role and (not ONLY or r['repository'] in ONLY)];old={r['repository'] for r in J if r['origin']=='v4'};lock=threading.Lock();OUT=os.environ.get('CR_OUT',('g5_' if FINAL else 'f5_')+F)
class Power(ctypes.Structure):_fields_=[('ac',ctypes.c_ubyte),('flag',ctypes.c_ubyte),('percent',ctypes.c_ubyte),('saver',ctypes.c_ubyte),('left',ctypes.c_ulong),('full',ctypes.c_ulong)]
def low():s=Power();ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s));return s.ac==0 and s.percent<35
def size(k):p=R/SRC/(k+'.git')/'objects'/'pack';return sum(f.stat().st_size for f in p.iterdir())/2**20
def go(name):
    k=name.replace('/','__');lk=FAST/(k+'.lock');stages=[('index.py',[name],'index')]
    if name not in old or F!='repos':stages.append(('mine.py',[P,F,{'repos':'400','sealed':'600','extra':os.environ.get('CR_CAP','100')}[F],name],'mined_'+F))
    stages.append(('features5.py',[P,F,name,*ALL],OUT))
    if FINAL:
        if DIRECT:stages=stages[:-1]+[('features5b.py',[P,F,name],OUT)]      # no first pass: everything computed by the final engine
        elif not (R/('f5_'+F)/(k+'.pkl')).exists():return
        else:stages=[('features5b.py',[P,F,name],OUT)]
    if (R/OUT/(k+'.pkl')).exists():return
    while low():time.sleep(30)
    while True:
        try:lk.mkdir();break
        except FileExistsError:time.sleep(5)
    t=time.time();d=FAST/(k+'.git');src=R/SRC/(k+'.git');mb=size(k);fast=shutil.disk_usage('C:/').free/2**20-mb>10000;msg=[]
    try:
        if fast:subprocess.run(['robocopy',str(src),str(d),'/E','/NFL','/NDL','/NJH','/NJS','/NP'],stdout=subprocess.DEVNULL)
        env=dict(os.environ,CR_REPOS=str(FAST if fast else R/SRC),OMP_NUM_THREADS='1',**({'CR_FR':'.5'} if F=='extra' else {}))
        for s,a,o in stages:
            if (R/o/(k+'.pkl')).exists():continue
            u=time.time();p=subprocess.run([sys.executable,str(R/'lab'/s),*a],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env);ok=(R/o/(k+'.pkl')).exists();text=p.stdout.decode('utf-8','replace').strip();msg.append(f'{o} {time.time()-u:.0f}s'+(' ['+text.splitlines()[-1][len(name)+1:]+']' if ok and s.startswith('features5') and text else '' if ok else ' FAILED '+text[-400:]))
            if not ok:break
        if DIRECT and (R/OUT/(k+'.pkl')).exists() and not (R/('f5_'+F)/(k+'.pkl')).exists():(R/('f5_'+F)/(k+'.pkl')).write_bytes(pickle.dumps([]))   # tells the first pass to skip it
    finally:
        if fast:subprocess.run(['cmd','/c','rmdir','/s','/q',str(d).replace('/','\\')])
        lk.rmdir()
    with lock:print(time.strftime('%H:%M:%S'),name,f'{mb:.0f}MB',f'{time.time()-t:.0f}s |',', '.join(msg),flush=True)
FAST.mkdir(parents=True,exist_ok=True)
with ThreadPoolExecutor(int(n)) as ex:list(ex.map(go,sorted(N,key=lambda r:size(r.replace('/','__')),reverse=(DIRECT and F=='repos') or 'big' in sys.argv)))
print('PIPELINE5 DONE',flush=True)

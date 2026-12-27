"""First and second question on very large repositories, exactly as the backend asks (60 second limit there)."""
import sys,json,subprocess,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
out=Path('D:/ConflictRadar-v5/out/live_big');out.mkdir(exist_ok=True)
g=lambda r,*a:subprocess.run(['git','-C',str(r),*a],capture_output=True,text=True,encoding='utf-8',errors='replace').stdout
def ask(n):
    r=Path('D:/ConflictRadar-v5/repos')/(n.replace('/','__')+'.git');L=[];t0=time.time()
    for l in g(r,'log','--merges','-400','--format=%H %P %ct','--branches').splitlines():
        q=l.split()
        if len(q)!=4:continue
        a,b,ct=q[1],q[2],int(q[3]);c=g(r,'rev-list','--left-right','--count',f'{a}...{b}').split()
        if len(c)==2 and min(map(int,c))>=2:break
    else:return n+' no pair'
    f=out/(r.stem+'.req.json');f.write_text(json.dumps(dict(repository_path=str(r),branch_a=a,branch_b=b,observed_at=ct-1)))
    for k in(1,2,3):
        t=time.time();o=out/(r.stem+'.json');p=subprocess.run([sys.executable,'D:/ConflictRadar-v5/dist/predict.py','--model','D:/ConflictRadar-v5/dist/candidate.joblib','--request',str(f),'--output',str(o)],capture_output=True,text=True);s=time.time()-t
        if p.returncode:L.append(f'  ask{k} FAILED {s:.0f}s {p.stderr[-250:]}');continue
        d=json.loads(o.read_text());m=d.get('repository_memory') or {};L.append(f"  ask{k} {s:.1f}s v{d['model_version']} {d.get('context_status')} {d.get('context_problem','')} seconds {d.get('seconds')} mem used {m.get('merges_used')} waiting {m.get('merges_waiting')}")
    return n+'\n'+'\n'.join(L)
with ThreadPoolExecutor(2) as E:
    for L in E.map(ask,sys.argv[1:]):print(L,flush=True)

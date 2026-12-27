"""Compact history index of one repository: every commit reachable from branches, tags and pull-request heads."""
import sys,subprocess,pickle,time,os,collections
from pathlib import Path
import numpy as np
from concurrent.futures import ThreadPoolExecutor
ROOT=Path('D:/ConflictRadar-v5')
SEL=['--branches','--tags','--glob=refs/pull/*/head']
ENV={**{k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_CONFIG_')},'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,'GIT_ATTR_NOSYSTEM':'1'}
def git(d,args,data=None):
    p=subprocess.run(['git','-C',str(d),*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=ENV)
    if p.returncode:raise RuntimeError(p.stderr.decode('utf-8','replace')[:300])
    return p.stdout
def build(d,threads=4):
    raw=git(d,['log','-z','--topo-order',*SEL,'--format=%H%x02%P%x02%ct%x02%at%x02%ae%x02%s']).decode('utf-8','replace')
    sha=[];par=[];ct=[];at=[];em=[];su=[]
    for l in raw.split('\0'):  # NUL cannot occur in a commit message
        if not l:continue
        h,p,c,a,e,s=l.split('\x02',5);sha.append(h);par.append(p.split());ct.append(int(c));at.append(int(a));em.append(e.strip().lower());su.append(s[:160])
    ix={h:i for i,h in enumerate(sha)};P=[[ix[q] for q in p if q in ix] for p in par];n=len(sha)
    main=np.zeros(n,bool);main[[ix[h] for h in git(d,['rev-list','--branches','--tags']).decode().split()]]=True
    pr={}
    for l in git(d,['for-each-ref','--format=%(objectname) %(refname)','refs/pull/']).decode().splitlines():
        h,r=l.split()
        if r.endswith('/head') and h in ix:pr[ix[h]]=int(r.split('/')[2])
    todo=[sha[i] for i in range(n) if len(P[i])<2];k=max(1,len(todo)//(threads*4)+1);parts=[todo[i:i+k] for i in range(0,len(todo),k)]
    paths={};names=[];F=[None]*n
    def run(part):return git(d,['log','--no-walk=unsorted','--stdin','--no-renames','--numstat','-z','--format=%x01%x02%H%x02'],('\n'.join(part)+'\n').encode())
    with ThreadPoolExecutor(threads) as ex:
        for raw in ex.map(run,parts):
            for b in raw.split(b'\x01\x02')[1:]:
                h,rest=b.split(b'\x02',1);f=[];lines=0
                for it in rest.split(b'\0'):
                    q=it.lstrip(b'\n').split(b'\t',2)
                    if len(q)!=3:continue
                    p=q[2]
                    if p not in paths:paths[p]=len(names);names.append(p)
                    f.append(paths[p]);lines+=(0 if q[0]==b'-' else int(q[0]))+(0 if q[1]==b'-' else int(q[1]))
                F[ix[h.decode()]]=(np.array(f,np.int32),lines)
    E={};eid=np.array([E.setdefault(e,len(E)) for e in em],np.int32)
    return dict(sha=sha,ix=ix,parents=P,ct=np.array(ct,np.int64),at=np.array(at,np.int64),author=eid,emails=list(E),subject=su,main=main,pr=pr,files=F,paths=[p.decode('utf-8','surrogateescape') for p in names])
if __name__=='__main__':
    for n in sys.argv[1:]:
        k=n.replace('/','__');o=ROOT/'index'/(k+'.pkl');o.parent.mkdir(exist_ok=True)
        if o.exists():continue
        t=time.time();I=build(Path(os.environ.get('CR_REPOS',ROOT/'repos'))/(k+'.git'));pickle.dump(I,open(o,'wb'),5);print(n,'commits',len(I['sha']),'only in PRs',int((~I['main']).sum()),'files',len(I['paths']),f"{o.stat().st_size>>20}MB",f'{time.time()-t:.0f}s',flush=True)

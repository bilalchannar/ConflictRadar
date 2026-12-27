"""v5 candidates on the final table. Scored rows: 50% snapshots of merges in branches. v4 uses its own recipe and its own training rows (25/50/75%)."""
import os;os.environ.setdefault('OMP_NUM_THREADS','1')
import sys,time,warnings,collections;sys.path.insert(0,'D:/ConflictRadar-v5/lab');warnings.filterwarnings('ignore')
from table6 import *
import lab5
from lab5 import H,metrics,boot,HEAD,AP,AUC,bf1,trees,v4_model,own_errors,lo,sg,f_lr,folds
OPEN=lambda c:c.startswith(('fly_','trial_','wip_')) or 'fork' in c
def rowweights(D,tr,frac,pull):
    """Large owners count less per row; training-only rows get a total weight relative to the scored kind."""
    main=tr&(D['fr']==.5)&(D['src']<2);n=collections.Counter(D['g'][main]);w=np.array([max(1,n[g])**-.5 for g in D['g']]);w[(D['fr']!=.5)&(D['src']<2)]*=frac
    x=tr&(D['src']==2)
    if x.any():w[x]*=pull
    return w[tr]/w[tr].mean()
class Lab6(lab5.Lab5):
    def __init__(s,P,name,seeds=(1,2),jobs=4):
        s.P,s.D,s.name,s.seeds,s.jobs=P,load(name),name,seeds,jobs;D=s.D;s.dir=R+f'out/oof_{name}/';os.makedirs(s.dir,exist_ok=True);s.h=(D['fr']==.5)&(D['src']<2);s.fold={}
        for k in seeds:f=np.full(len(D['y']),-1);i=np.flatnonzero(s.h);q=folds(D['y'][i],D['g'][i],D['fr'][i],k);w=dict(zip(D['g'][i],q));s.fold[k]=np.array([w.get(g,-1) for g in D['g']])
        s.S={};s.A=np.c_[D['X'],D['Z']];s.cols=D['names']+D['znames'];print(name,'owners',len(set(D['g'][s.h])),'pairs',s.h.sum(),'conflicts',D['y'][s.h].sum(),'| clean today',(s.h&D['clean']).sum(),'conflict later',D['y'][s.h&D['clean']].sum());print(' '*50,HEAD,flush=True)
    def folds_run(s,job):
        O=Parallel(s.jobs)(delayed(job)(sd,k) for sd in s.seeds for k in range(5));P={sd:np.full(len(s.D['y']),np.nan) for sd in s.seeds}
        for sd,te,p in O:P[sd][te]=p
        return P
    def v4(s):
        D=s.D
        def job(sd,k):f=s.fold[sd];tr=(f!=k)&(D['src']<2);te=s.h&(f==k);return sd,te,v4_model(D['X'][tr],D['y'][tr],lab5.weights(D['g'][tr],D['fr'][tr]),sd)(D['X'][te])
        s.S['v4']=s.cached('v4',lambda:s.folds_run(job));return s.S['v4']
    def fit(s,n,cols=None,frac=0.,pull=0.,mk=trees,blind=False,drop=0.,**k):
        """frac: weight of 25/75% rows; pull: weight of merges inside pull requests; drop: share of training rows whose open-work signals are hidden; blind: hide them in the scored rows (an ordinary clone)."""
        D=s.D;j=[i for i,c in enumerate(s.cols) if cols is None or i<130 or cols(c)];X=s.A[:,j];o=[i for i,q in enumerate(j) if OPEN(s.cols[q])]
        use=((D['fr']==.5)|(frac>0))&((D['src']<2)|((pull>0)&(D['fr']==.5)))
        def job(sd,f):
            tr=use&(s.fold[sd]!=f)&(s.fold[sd]>=0);te=s.h&(s.fold[sd]==f);A=X[tr];w=rowweights(D,tr,frac,pull);y=D['y'][tr]
            if drop:r=np.random.default_rng(sd).random(len(A))<drop;A=A.copy();A[np.ix_(r,o)]=np.nan
            m=mk(A,y,w,sd,**k);B=X[te].copy();a=m(B);B[:,o]=np.nan;return sd,te,a,m(B)
        def go():
            O=Parallel(s.jobs)(delayed(job)(sd,k) for sd in s.seeds for k in range(5));P=[{sd:np.full(len(D['y']),np.nan) for sd in s.seeds} for _ in range(2)]
            for sd,te,a,b in O:P[0][sd][te]=a;P[1][sd][te]=b
            return P
        P=s.cached(n,go);s.S[n]=P[0];s.S[n+' [ordinary clone]']=P[1];return P
    def show(s,n,P=None,ref=None,B=300):
        P=P or s.S[n];D,h=s.D,s.h;m=np.mean([metrics(D['y'][h],p[h],D['clean'][h]) for p in P.values()],0);print(n.ljust(50),'%.4f %.4f %.4f |        %.4f %.4f %.4f'%tuple(m),end='');s.S[n]=P
        if ref:t=lambda Q:np.mean([Q[k][h] for k in Q],0);r=boot(D['y'][h],t(s.S[ref]),t(P),D['g'][h],D['clean'][h],B);print('  vs %s: all %+.3f..%+.3f clean %+.3f..%+.3f'%(ref,r[0,0],r[2,0],r[0,1],r[2,1]),end='')
        print(flush=True);return P
    def own(s,P):
        D={k:s.D[k][s.h] for k in('r','fr','t','done','y')};o={}
        for q,p in P.items():v=p.copy();v[s.h]=own_errors(D,p[s.h]);o[q]=v
        return o

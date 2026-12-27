"""v5 designs in owner-held-out cross-validation on one frozen table. Fits are cached by name; v4 is always refitted with its own published recipe on the same folds."""
import os;os.environ.setdefault('OMP_NUM_THREADS','1')
import sys,time,warnings;sys.path.insert(0,'D:/ConflictRadar-v5/lab');warnings.filterwarnings('ignore')
from table5 import *
from cv import H,hgb,weights,folds,metrics,boot,HEAD,AP,AUC,bf1
from exp import f_lr
lo=lambda p:np.log(np.clip(p,1e-4,1-1e-4)/(1-np.clip(p,1e-4,1-1e-4)));sg=lambda x:1/(1+np.exp(-x))
def trees(X,y,w,s,n=1,**k):
    m=[H(**{**dict(max_iter=250,learning_rate=.05,max_leaf_nodes=12,min_samples_leaf=60,l2_regularization=10,max_features=.15,early_stopping=False,random_state=s*10+j),**k}).fit(X,y,sample_weight=w) for j in range(n)];return lambda Z:np.mean([q.predict_proba(Z)[:,1] for q in m],0)
def v4_model(X,y,w,s):
    from sklearn.pipeline import make_pipeline;from sklearn.preprocessing import QuantileTransformer;from sklearn.linear_model import LogisticRegression
    t=[H(max_iter=400,learning_rate=.03,max_leaf_nodes=12,min_samples_leaf=60,l2_regularization=10,max_features=.15,early_stopping=False,random_state=j).fit(X,y,sample_weight=w) for j in range(4)];l=make_pipeline(QuantileTransformer(n_quantiles=200,output_distribution='normal',random_state=0),LogisticRegression(C=.02,max_iter=500)).fit(X,y,logisticregression__sample_weight=w)
    return lambda Z:.7*np.mean([q.predict_proba(Z)[:,1] for q in t],0)+.3*l.predict_proba(Z)[:,1]
GROUPS={'a':lambda F:(F[:,0]>0)&(F[:,1]==0),'b':lambda F:(F[:,1]>0)&(F[:,0]==0),'ab':lambda F:(F[:,0]>0)&(F[:,1]>0)}
class Lab5:
    def __init__(s,P,name,seeds=(1,2),jobs=4):
        s.P,s.D,s.name,s.seeds,s.jobs=P,load(name),name,seeds,jobs;D=s.D;s.dir=R+f'out/oof_{name}/';os.makedirs(s.dir,exist_ok=True);s.h=D['fr']==.5;s.fold={k:folds(D['y'],D['g'],D['fr'],k) for k in seeds};s.of={k:dict(zip(D['g'],s.fold[k])) for k in seeds};s.S={}
        s.A=np.c_[D['X'],D['Z']];s.cols=D['names']+D['znames'];print(name,'owners',len(set(D['g'])),'pairs',s.h.sum(),'conflicts',D['y'][s.h].sum(),'| clean today',(s.h&D['clean']).sum(),'conflict later',D['y'][s.h&D['clean']].sum());print(' '*46,HEAD,flush=True)
    def cached(s,n,f):
        p=s.dir+n.replace(' ','_').replace('/','-')+'.pkl'
        if os.path.exists(p):return pickle.load(open(p,'rb'))
        v=f();pickle.dump(v,open(p,'wb'));return v
    def folds_run(s,job):
        O=Parallel(s.jobs)(delayed(job)(sd,k) for sd in s.seeds for k in range(5));P={sd:np.full(len(s.D['y']),np.nan) for sd in s.seeds}
        for sd,te,p in O:P[sd][te]=p
        return P
    def v4(s):
        """v4 recipe with all of its own snapshots (25, 50 and 75%), scored on the rows of this table."""
        def go():
            T=dict(np.load(s.P+'/data/v4_development.npz'));N=s.D['names'];have=set(s.D['r'][s.D['src']==0]);m=np.isin(T['repository'],list(have));X=[T['X'][m]];y=[T['y'][m]];f=[T['snapshot_fraction'][m]];g=[np.array([r.split('/')[0].lower() for r in T['repository'][m]])]
            for r in sorted(set(s.D['r'][s.D['src']==1])):
                M=pickle.load(open(R+'mined_repos/'+r.replace('/','__')+'.pkl','rb'));X.append(np.array([[{**q['base'],**q['rich']}[n] for n in N] for q in M],float));y.append([q['y'] for q in M]);f.append([q['fr'] for q in M]);g.append([r.split('/')[0].lower()]*len(M))
            X,y,f,g=np.concatenate(X),np.concatenate(y).astype(int),np.concatenate(f),np.concatenate(g).astype('U60');D=s.D
            def job(sd,k):q=np.array([s.of[sd].get(x,0) for x in g]);tr=q!=k;te=s.fold[sd]==k;return sd,te,v4_model(X[tr],y[tr],weights(g[tr],f[tr]),sd)(D['X'][te])
            return s.folds_run(job)
        s.S['v4']=s.cached('v4',go);return s.S['v4']
    def pair(s,n,X=None,mk=trees,extra=None,**k):
        """extra: {(seed, held-out fold): columns} for inputs that must themselves be made without the held-out owners."""
        X=s.A if X is None else X;D=s.D
        def job(sd,f):Z=X if extra is None else np.c_[X,extra[sd,f]];tr=s.fold[sd]!=f;te=~tr;return sd,te,mk(Z[tr],D['y'][tr],weights(D['g'][tr],D['fr'][tr]),sd,**k)(Z[te])
        s.S[n]=s.cached(n,lambda:s.folds_run(job));return s.S[n]
    def show(s,n,P=None,ref=None,B=400):
        P=P or s.S[n];D,h=s.D,s.h;m=np.mean([metrics(D['y'][h],p[h],D['clean'][h]) for p in P.values()],0);print(n.ljust(46),'%.4f %.4f %.4f |        %.4f %.4f %.4f'%tuple(m),end='');s.S[n]=P
        if ref:t=lambda Q:np.mean([Q[k][h] for k in Q],0);r=boot(D['y'][h],t(s.S[ref]),t(P),D['g'][h],D['clean'][h],B);print('  vs %s: all %+.3f..%+.3f clean %+.3f..%+.3f'%(ref,r[0,0],r[2,0],r[0,1],r[2,1]),end='')
        print(flush=True);return P
    def mix(s,*a):return {k:sg(sum(w*lo(s.S[n][k]) for w,n in a)) for k in s.seeds}
    def own(s,P,**k):return {q:own_errors(s.D,p,**k) for q,p in P.items()}
    def raw_groups(s):
        """Sums and maxima of plain file signals for files changed by A only, B only and both."""
        D=s.D;C=json.loads(json.dumps('t90 expected hot hotdir trial_a trial_b habit_a habit_b fly14 partner_a partner_b commits_a commits_b'.split()));import engine_v5;K=engine_v5.Question.FILE_COLUMNS;n=len(D['y']);o=[];names=[]
        for g,f in GROUPS.items():
            m=f(D['F'])
            for c in C:v=np.nan_to_num(D['F'][:,K.index(c)])*m;x=np.zeros(n);y=np.zeros(n);np.add.at(x,D['fi'],v);np.maximum.at(y,D['fi'],v);o+=[x,y];names+=[f'{g}_{c}_sum',f'{g}_{c}_max']
        return np.stack(o,1),names
def own_errors(D,p,lam=5.,last=50,tau=2.,clip=2.5):
    """Shift each score by this repository's earlier errors: only merges finished before the prediction, the newest `last` of them, similar scores first."""
    q=p.copy()
    for r in np.unique(D['r']):
        i=np.flatnonzero((D['r']==r)&(D['fr']==.5));i=i[np.argsort(D['done'][i],kind='stable')];a=np.clip(p[i],1e-4,1-1e-4);l=lo(a);y=D['y'][i];n=np.searchsorted(D['done'][i],D['t'][i],side='right')
        for k in range(len(i)):
            j=slice(max(0,n[k]-last),n[k])
            if n[k]:w=np.exp(-np.abs(l[j]-l[k])/tau) if tau else np.ones(n[k]-j.start);x=(w*(y[j]-a[j])).sum()/((w*a[j]*(1-a[j])).sum()+lam);q[i[k]]=sg(l[k]+np.clip(x,-clip,clip))
    return q

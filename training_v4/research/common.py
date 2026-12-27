import json,glob,numpy as np,collections
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import average_precision_score as AP, roc_auc_score as AUC, precision_recall_curve, brier_score_loss
P=json.load(open('protocol_v4.json'));ROLE={r['repository']:r['role'] for r in P['repositories']}
def load(roles):
    out=[]
    for f in sorted(glob.glob('mined/*.jsonl')):
        n=None
        for l in open(f):
            r=json.loads(l)
            if ROLE[r['repository']] not in roles:break
            out.append(r)
    return out
BASE=json.load(open('handoff/model/schema.json'))['feature_names']
class D:pass
def data(rows):
    d=D();d.rows=rows;R=list(rows[0]['rich']);d.names=BASE+R
    d.X=np.array([[r['features'][n] for n in BASE]+[r['rich'][n] for n in R] for r in rows],float)
    d.y=np.array([r['label'] for r in rows]);d.g=np.array([r['family'] for r in rows]);d.fr=np.array([r['snapshot_fraction'] for r in rows])
    d.c=np.array([r['case_id'] for r in rows]);d.clean=d.X[:,BASE.index('snapshot_conflict')]==0
    return d
def bestf1(y,s,b=1):
    p,r,t=precision_recall_curve(y,s);f=(1+b*b)*p[:-1]*r[:-1]/np.maximum(1e-12,b*b*p[:-1]+r[:-1]);i=np.argmax(f);return f[i],t[i]
def folds(d,seed,k=5):
    # split families once on the 50% rows, then every fraction of a family follows it
    m=d.fr==.5;idx=np.flatnonzero(m);F=np.full(len(d.y),-1);fam={}
    for i,(a,b) in enumerate(StratifiedGroupKFold(k,shuffle=True,random_state=seed).split(idx,d.y[idx],d.g[idx])):
        for q in set(d.g[idx[b]]):fam[q]=i
    return np.array([fam.get(q,0) for q in d.g])
def weights(d,mask,alpha=.5,side=.5):
    n=collections.Counter(d.g[mask]);w=np.array([n[q]**-alpha for q in d.g[mask]])*np.where(d.fr[mask]==.5,1,side);return w/w.mean()
def score(d,p,e):
    y=d.y[e];p=p[e];c=d.clean[e];return dict(AP=AP(y,p),AUC=AUC(y,p),F1=bestf1(y,p)[0],cAP=AP(y[c],p[c]),cAUC=AUC(y[c],p[c]),cF1=bestf1(y[c],p[c])[0])
def cv(d,fit,cols=None,frs=(.5,),seeds=(1,2),alpha=.5,side=.5):
    X=d.X if cols is None else d.X[:,cols];out=[];preds=[]
    for s in seeds:
        F=folds(d,s);p=np.full(len(d.y),np.nan)
        for i in range(5):
            tr=(F!=i)&np.isin(d.fr,frs);te=(F==i)
            p[te]=fit(X[tr],d.y[tr],weights(d,tr,alpha,side))(X[te])
        preds.append(p);out.append(score(d,p,d.fr==.5))
    return {k:round(float(np.mean([o[k] for o in out])),4) for k in out[0]},preds

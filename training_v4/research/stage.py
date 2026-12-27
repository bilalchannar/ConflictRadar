"""Two-stage model: file risk -> merge risk. Everything grouped by repository family."""
import sys;sys.path.insert(0,'pipeline')
from common import *
import lightgbm as lgb
from engine_v4 import FILE_FEATURES
AGG=['fr_max','fr_second','fr_third','fr_any','fr_sum','fr_mean','fr_shared_max','fr_new_max','fr_count10','fr_count30']
def file_arrays(rows):
    Z=[];y=[];o=[]
    for i,r in enumerate(rows):
        for p,l,v in r['files']:Z.append(v);y.append(l);o.append(i)
    return np.array(Z,np.float32),np.array(y,np.int8),np.array(o)
def aggregate(p,Z,o,n):
    out=np.zeros((n,len(AGG)));s=np.flatnonzero(np.r_[True,o[1:]!=o[:-1]]);e=np.r_[s[1:],len(o)]
    for a,b in zip(s,e):
        q=p[a:b];z=np.sort(q)[::-1];sh=Z[a:b,0]>0
        out[o[a]]=[z[0],z[1] if len(z)>1 else 0,z[2] if len(z)>2 else 0,1-np.exp(np.log1p(-np.clip(q,0,.999)).sum()),q.sum(),q.mean(),
            q[sh].max() if sh.any() else 0,q[~sh].max() if (~sh).any() else 0,(q>.1).sum(),(q>.3).sum()]
    return out
FP=dict(n_estimators=200,learning_rate=.06,num_leaves=24,min_child_samples=60,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=10,verbose=-1,n_jobs=2)
def fit_file(Z,y,fam,seed=0):
    # keep every conflicting file and one in five clean ones, reweighted so probabilities stay on the true scale
    k=(y==1)|(np.random.default_rng(seed).random(len(y))<.2);n=collections.Counter(fam);w=np.array([n[f]**-.5 for f in fam])*np.where(y==1,1,5)
    Z,y,w=Z[k],y[k],w[k];return lgb.LGBMClassifier(random_state=seed,**FP).fit(Z,y,sample_weight=w/w.mean())
def file_features(d,files,tr,seed):
    """OOF aggregates for training rows, full-fit aggregates for the rest."""
    Z,y,o=files;ft=tr[o];fam=d.g[o];p=np.zeros(len(y));G=np.array(sorted(set(d.g[tr])));np.random.default_rng(seed).shuffle(G)
    k={q:i%4 for i,q in enumerate(sorted(G,key=lambda q:-(d.g[tr]==q).sum()))}
    h=np.array([k.get(q,-1) for q in fam])
    for i in range(4):
        a=ft&(h!=i);b=ft&(h==i)
        if b.any():p[b]=fit_file(Z[a],y[a],fam[a]).predict_proba(Z[b])[:,1]
    if (~ft).any():p[~ft]=fit_file(Z[ft],y[ft],fam[ft]).predict_proba(Z[~ft])[:,1]
    return aggregate(p,Z,o,len(d.y)),p

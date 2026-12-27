"""Rebuild the v4 model from data/v4_development.npz and score it on both held-out sets.

    python training_v4/train_v4.py            (about 10 minutes on a laptop CPU)

Writes to training_v4/output/ and never touches the served model in model/.
Held-out tables are opened only after the model has been fitted.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
import collections,json,sys
from pathlib import Path
import joblib,numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,precision_recall_curve,precision_recall_fscore_support,roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer
ROOT=Path(__file__).resolve().parents[1];OUT=Path(__file__).parent/'output'
TREE_WEIGHT=.7

def trees(X,y,w):
    """Four boosted-tree models that differ only by random seed; averaging them reduces noise."""
    return [HistGradientBoostingClassifier(max_iter=400,learning_rate=.03,max_leaf_nodes=12,min_samples_leaf=60,l2_regularization=10,
        max_features=.15,early_stopping=False,random_state=s).fit(X,y,sample_weight=w) for s in range(4)]
def linear(X,y,w):
    m=make_pipeline(QuantileTransformer(n_quantiles=200,output_distribution='normal',random_state=0),LogisticRegression(C=.02,max_iter=500))
    return m.fit(X,y,logisticregression__sample_weight=w)
def blend(T,L,X):return TREE_WEIGHT*np.mean([m.predict_proba(X)[:,1] for m in T],0)+(1-TREE_WEIGHT)*L.predict_proba(X)[:,1]
def weights(family,fraction):
    """Large repositories count less per row; 25% and 75% snapshots count half of the 50% ones."""
    n=collections.Counter(family);w=np.array([n[f]**-.5 for f in family])*np.where(fraction==.5,1,.5);return w/w.mean()
def folds(y,family,fraction,seed):
    """Whole repository families are held out together, so no repository is ever scored by a model that saw it."""
    i=np.flatnonzero(fraction==.5);where={}
    for k,(_,b) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=seed).split(i,y[i],family[i])):
        for f in set(family[i[b]]):where[f]=k
    return np.array([where.get(f,0) for f in family])
def best_threshold(y,s,beta):
    p,r,t=precision_recall_curve(y,s);f=(1+beta**2)*p[:-1]*r[:-1]/np.maximum(1e-12,beta**2*p[:-1]+r[:-1]);return float(t[np.argmax(f)])

def main():
    d=np.load(ROOT/'data/v4_development.npz');X,y,fr,g=d['X'],d['y'].astype(int),d['snapshot_fraction'],d['family'];half=fr==.5;oof=[]
    for seed in (1,2):
        F=folds(y,g,fr,seed);p=np.zeros(len(y))
        for k in range(5):
            tr=F!=k;w=weights(g[tr],fr[tr]);p[~tr]=blend(trees(X[tr],y[tr],w),linear(X[tr],y[tr],w),X[~tr]);print('seed',seed,'fold',k+1,'of 5',flush=True)
        oof.append(p);print('cross-validated average precision',round(average_precision_score(y[half],p[half]),4),flush=True)
    s=np.mean(oof,0);thresholds={'balanced':best_threshold(y[half],s[half],1),'precision':best_threshold(y[half],s[half],.5)}
    w=weights(g,fr);T,L=trees(X,y,w),linear(X,y,w);OUT.mkdir(exist_ok=True)
    joblib.dump(dict(trees=T,linear=L,tree_weight=TREE_WEIGHT,thresholds=thresholds),OUT/'model.joblib',compress=3);print('thresholds',thresholds)
    served=joblib.load(ROOT/'model/conflictradar.joblib')
    for name in ('v4_benchmark_original','v4_benchmark_sealed'):
        t=np.load(ROOT/f'data/{name}.npz');m=t['snapshot_fraction']==.5;q=blend(T,L,t['X'][m]);v=t['y'][m].astype(int)
        P,R,F1,_=precision_recall_fscore_support(v,q>=thresholds['balanced'],average='binary')
        print(f'{name}: n={len(v)} precision={P:.4f} recall={R:.4f} F1={F1:.4f} AUC={roc_auc_score(v,q):.4f} AP={average_precision_score(v,q):.4f}',
            '| max difference from served model',float(np.abs(q-blend(served['trees'],served['linear'],t['X'][m])).max()))
if __name__=='__main__':main()

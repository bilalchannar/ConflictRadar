"""After the sealed test, for the report only: where the gain is, how much luck 22 owners carry, and v3 on the same pairs. Nothing is chosen from this."""
import os;os.environ.setdefault('OMP_NUM_THREADS','4')
import sys,json,pickle,numpy as np,joblib;sys.path.insert(0,'lab');sys.path.insert(0,'dist/training_v5')
from evaluate_v5 import *
P=sys.argv[1];ap=lambda y,s:AP(y,s) if 0<y.sum()<len(y) else float('nan')
t=dict(np.load('dist/data/v5_sealed.npz'));m=t['snapshot_fraction']==.5;y=t['y'][m].astype(int);X=t['X'][m];r=t['repository'][m];g=t['owner'][m];N=list(t['feature_names']);clean=X[:,N.index('snapshot_conflict')]==0
v3=joblib.load(P+'/model/v3/conflictradar.joblib');v4=joblib.load(P+'/model/conflictradar.joblib');v5=joblib.load('dist/training_v5/output/conflictradar.joblib');print('v3',v3['version'],v3['feature_names']==N[:25],v3.get('thresholds',v3['threshold']))
s3=v3['model'].predict_proba(X[:,:25])[:,1];s4=v4_score(v4,X);raw=trees(v5['trees'],np.c_[X,t['Z'][m]]);s5=with_memory(r,t['asked_at'][m],t['finished_at'][m],y,raw)
T3=v3.get('thresholds',{'balanced':v3['threshold']});out={}
for n,q in(('all',np.ones(len(y),bool)),('clean_today',clean)):
    d=describe(y[q],s3[q],T3);out[n]=dict(v3=d,v4_minus_v3=difference(y[q],s3[q],s4[q],g[q]),v5_minus_v3=difference(y[q],s3[q],s5[q],g[q]));print(n,'v3 AP %.4f AUC %.4f'%(d['average_precision'],d['roc_auc']),{k:(round(d[k]['precision'],3),round(d[k]['recall'],3),round(d[k]['f1'],4)) for k in T3},'v4-v3',out[n]['v4_minus_v3'],'v5-v3',out[n]['v5_minus_v3'])
if True:
    b={}
    same=np.asarray(X[:,N.index('shared_files')]>0).astype(int);line=np.asarray(X[:,N.index('line_overlap_files')]>0).astype(int);now=X[:,N.index('snapshot_conflict')].astype(int)
    for n,v in(('same files',same),('same lines',line),('trial merge',now)):z=at_threshold(y,v,.5);b[n]=z;print('rule',n,round(z['precision'],3),round(z['recall'],3),round(z['f1'],3))
    out['rules']=b
print('\nrepository                      pairs confl clean later |  AP v4   v5   | clean AP v4   v5');R={}
for k in sorted(set(r),key=lambda k:-(r==k).sum()):
    q=r==k;c=q&clean;R[k]=dict(pairs=int(q.sum()),conflicts=int(y[q].sum()),clean=int(c.sum()),later=int(y[c].sum()),v4=ap(y[q],s4[q]),v5=ap(y[q],s5[q]),v4_clean=ap(y[c],s4[c]),v5_clean=ap(y[c],s5[c]));print(k.ljust(32),*('%4d'%R[k][z] for z in('pairs','conflicts','clean','later')),'| %.3f %.3f | %.3f %.3f'%tuple(R[k][z] for z in('v4','v5','v4_clean','v5_clean')))
out['per_repository']=R
D=dict(np.load('out/fin99.npz',allow_pickle=True));h=(D['fr']==.5)&(D['src']<2);Y=D['y'][h];C=D['clean'][h];G=D['g'][h];S=D['src'][h];f=[x for x in os.listdir('out/oof_fin99') if x!='v4.pkl'];print(f)
a=pickle.load(open('out/oof_fin99/v4.pkl','rb'));b=pickle.load(open('out/oof_fin99/'+f[0],'rb'));b=b[0] if isinstance(b,list) else b;av=lambda Q:np.mean([Q[k][h] for k in Q],0);A=av(a);B=with_memory(D['r'][h],D['t'][h],D['done'][h],Y,av(b))
for n,q in(('v4-era development repositories',S==0),('new development repositories',S==1)):
    print('CV',n,'all v4 %.4f v5 %.4f'%(ap(Y[q],A[q]),ap(Y[q],B[q])),'| clean v4 %.4f v5 %.4f'%(ap(Y[q&C],A[q&C]),ap(Y[q&C],B[q&C])),difference(Y[q&C],A[q&C],B[q&C],G[q&C],500))
W={o:np.flatnonzero((G==o)&C) for o in set(G)};O=sorted(W);e=np.random.default_rng(0);d=[]
for _ in range(2000):
    i=np.concatenate([W[O[j]] for j in e.choice(len(O),22,replace=False)])
    if Y[i].sum():d.append(ap(Y[i],B[i])-ap(Y[i],A[i]))
print('gain on clean pairs for 22 random development owners: quantiles',np.quantile(d,[.025,.1,.25,.5,.75,.9,.975]).round(4),'share at or below the sealed gain +0.0117: %.3f'%np.mean(np.array(d)<=.0117));out['development_draws_of_22_owners']=dict(quantiles=np.quantile(d,[.025,.5,.975]).tolist(),share_at_or_below_sealed_gain=float(np.mean(np.array(d)<=.0117)))
json.dump(out,open('out/after_test.json','w'),indent=1)

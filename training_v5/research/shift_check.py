"""Is the sealed table built like the development table? Looks at signals, not at new scores."""
import os;os.environ.setdefault('OMP_NUM_THREADS','4')
import sys,pickle,numpy as np;sys.path.insert(0,'lab');sys.path.insert(0,'dist/training_v5')
from evaluate_v5 import *
D=dict(np.load('out/fin99.npz',allow_pickle=True));S=dict(np.load('out/sealed.npz',allow_pickle=True));zn=[str(x) for x in D['znames']];xn=[str(x) for x in D['names']]
h=(D['fr']==.5)&(D['src']<2);n=h&(D['src']==1);s=S['fr']==.5
def table(k,names):
    A,B,C=D[k][h],D[k][n],S[k][s];o=[]
    wd=np.array([1/np.sqrt((D['r'][h]==r).sum()) for r in D['r'][h]]);
    # compare repository medians, so that one big repository cannot decide
    med=lambda M,r:np.array([np.nanmean(M[r==q],0) for q in sorted(set(r))])
    import warnings;warnings.filterwarnings('ignore');a=med(A,D['r'][h]);c=med(C,S['r'][s]);
    from scipy.stats import mannwhitneyu
    for i,q in enumerate(names):
        u,v=a[:,i],c[:,i];u,v=u[np.isfinite(u)],v[np.isfinite(v)]
        if len(v)<5:o.append((0,q,np.nan,np.nan,len(v)));continue
        try:p=mannwhitneyu(u,v).pvalue
        except ValueError:p=1
        o.append((p,q,np.median(u),np.median(v),len(v)))
    o.sort();print(k,'signals with p<.01:',sum(x[0]<.01 for x in o),'of',len(o),'(expected by chance %.1f)'%(len(o)*.01));[print('   %-32s p %.4f dev %.4g sealed %.4g repos %d'%(q,p,u,v,m)) for p,q,u,v,m in o[:14]]
table('X',xn);table('Z',zn)
for nme,M,m in(('development old',D,h&(D['src']==0)),('development new',D,n),('sealed',S,s)):
    c=M['clean'][m];print(nme.ljust(16),'pairs',m.sum(),'conflict %.3f'%M['y'][m].mean(),'clean later %.3f'%M['y'][m][c].mean(),'missing %.3f'%np.isnan(M['Z'][m]).mean(),'days asked->finished median %.1f'%(np.median(M['done'][m]-M['t'][m])/86400),'hours open %.0f'%np.median(M['X'][m][:,xn.index('divergence_hours')]),'year',np.median(M['t'][m]/31557600+1970).round(1))
a=pickle.load(open('out/oof_fin99/v4.pkl','rb'));b=pickle.load(open('out/oof_fin99/both_.5_.5.pkl','rb'));b=b[0] if isinstance(b,list) else b;av=lambda Q:np.mean([Q[k][h] for k in Q],0);A,B=av(a),av(b);Y=D['y'][h];C=D['clean'][h];R=D['r'][h];src=D['src'][h]
print('\nCV per new development repository: clean AP v4 -> v5')
w=[]
for r in sorted(set(R[src==1]),key=lambda r:-(R==r).sum()):
    q=(R==r)&C
    if 0<Y[q].sum()<q.sum():x,z=AP(Y[q],A[q]),AP(Y[q],B[q]);w.append((q.sum(),z-x));print('   %-28s pairs %4d later %3d  %.3f -> %.3f'%(r,q.sum(),Y[q].sum(),x,z))
w=np.array(w);print('better in',(w[:,1]>0).sum(),'of',len(w),'| small (<150 clean pairs)',(w[w[:,0]<150,1]>0).sum(),'of',(w[:,0]<150).sum())

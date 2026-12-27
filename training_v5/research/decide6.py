"""Calibration, thresholds and risk levels from out-of-fold scores (after the repository correction). Development data only.
Every number is also checked with the settings chosen on other owners, so nothing is judged on the owners it was tuned on."""
from lab6 import *
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
LOW,HIGH=.05,.75
def threshold(y,s,beta):
    from sklearn.metrics import precision_recall_curve
    p,r,t=precision_recall_curve(y,s);f=(1+beta**2)*p[:-1]*r[:-1]/np.maximum(1e-12,beta**2*p[:-1]+r[:-1]);return float(t[np.argmax(f)])
def calibration(y,s,w=None):m=LogisticRegression(C=1e6).fit(lo(s)[:,None],y,sample_weight=w);return float(m.coef_[0,0]),float(m.intercept_[0])
def limits(y,p):
    """low: the largest limit below which at most 5% conflict; high: the smallest limit above which at least 75% conflict."""
    o=np.argsort(p);q=p[o];v=y[o].astype(float);n=np.arange(1,len(v)+1);under=np.cumsum(v)/n;over=np.cumsum(v[::-1])[::-1]/n[::-1];a=np.flatnonzero((under<=LOW)&(n>=100));b=np.flatnonzero((over>=HIGH)&(n[::-1]>=50))
    return (float(q[a[-1]]) if len(a) else 0.),(float(q[b[0]]) if len(b) else 1.)
def settings(y,s):c=calibration(y,s);p=sg(c[0]*lo(s)+c[1]);return dict(calibration=c,risk_limits=limits(y,p),thresholds={'balanced':threshold(y,s,1),'precision':threshold(y,s,.5)})
def ece(y,p,k=10):q=np.quantile(p,np.linspace(0,1,k+1));i=np.clip(np.searchsorted(q,p,side='right')-1,0,k-1);return sum(abs(y[i==j].mean()-p[i==j].mean())*(i==j).mean() for j in range(k) if (i==j).any())
def crosscheck(D,h,s):
    """Settings from four fifths of the owners, applied to the rest."""
    y,g,c=D['y'][h],D['g'][h],D['clean'][h];x=s[h];p=np.zeros(len(y));z=np.zeros(len(y),int);d={k:np.zeros(len(y),bool) for k in('balanced','precision')}
    for a,b in GroupKFold(5).split(x,y,g):
        q=settings(y[a],x[a]);p[b]=sg(q['calibration'][0]*lo(x[b])+q['calibration'][1]);z[b]=np.where(p[b]<q['risk_limits'][0],0,np.where(p[b]>=q['risk_limits'][1],2,1))
        for k in d:d[k][b]=x[b]>=q['thresholds'][k]
    print('calibration error %.3f, Brier %.4f'%(ece(y,p),((p-y)**2).mean()))
    for n,m in(('all',np.ones(len(y),bool)),('clean today',c)):
        for k in d:v=d[k]&m;tp=(v&(y==1)).sum();print('  %-12s %-9s precision %.3f recall %.3f F1 %.3f'%(n,k,tp/max(1,v.sum()),tp/y[m].sum(),2*tp/max(1,v.sum()+y[m].sum())))
        print('  %-12s'%n,' | '.join('%s: %.0f%% of pairs, %.1f%% conflict'%(q,100*(z[m]==i).mean(),100*y[m&(z==i)].mean() if (m&(z==i)).any() else 0) for i,q in enumerate(('low','uncertain','high'))))
    return p,z

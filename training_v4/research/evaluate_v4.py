"""One-time held-out evaluation. Refuses to run twice or on an unfrozen model."""
import os;os.environ['OMP_NUM_THREADS']='2'
import sys,hashlib,joblib,warnings;warnings.filterwarnings('ignore')
sys.path.insert(0,'pipeline')
from cache import *
from predict import blend,calibrate
from sklearn.metrics import confusion_matrix,precision_recall_fscore_support as PRF
assert not os.path.exists('v4/fresh_evaluation.json'),'already evaluated'
sha=lambda p:hashlib.sha256(open(p,'rb').read()).hexdigest()
lock=json.load(open('v4/frozen_model.json'));assert lock['model_sha256']==sha('v4/conflictradar.joblib')
B=joblib.load('v4/conflictradar.joblib');O=joblib.load('handoff/model/conflictradar.joblib')
def metrics(y,s,t):
    if not len(y):return dict(n=0)
    p=(s>=t).astype(int);P,R,F,S=PRF(y,p,labels=[0,1],zero_division=0);both=len(set(y))==2
    c=lambda i,a:dict(precision=float(P[i]),recall=float(R[i]),f1=float(F[i]),support=int(S[i]),roc_auc=a)
    a=float(AUC(y,s)) if both else None
    return dict(n=len(y),conflicts=int(y.sum()),threshold=float(t),clean=c(0,a),conflict=c(1,a),average_precision=float(AP(y,s)) if y.sum() else None,brier=float(brier_score_loss(y,np.clip(s,0,1))),confusion_matrix=confusion_matrix(y,p,labels=[0,1]).tolist())
out={}
for role in('benchmark_fresh_v3','sealed_test_v4'):
    d,_=get({role},role);del _;assert not set(d.g)&set(B['trained_families'])
    s4=blend(B,d.X);s3=O['model'].predict_proba(d.X[:,:25])[:,1];y=d.y;sc=d.X[:,BASE.index('snapshot_conflict')];cal=calibrate(B,s4)
    S={'v4_balanced':(s4,B['thresholds']['balanced']),'v4_precision':(s4,B['thresholds']['precision']),'v3_balanced':(s3,O['thresholds']['balanced']),'v3_precision':(s3,O['thresholds']['precision']),
       'file_overlap':(d.base_file.astype(float),.5),'file_line_overlap':(d.base_line.astype(float),.5),'snapshot_trial_merge':(sc,.5)}
    R={}
    for fr in(.5,.25,.75):
        m=d.fr==fr;R[str(fr)]=dict(overall={k:metrics(y[m],s[m],t) for k,(s,t) in S.items()},currently_clean={k:metrics(y[m&d.clean],s[m&d.clean],t) for k,(s,t) in S.items()})
    m=d.fr==.5;R['per_repository']={r:{k:metrics(y[m&(d.repo==r)],S[k][0][m&(d.repo==r)],S[k][1]) for k in S} for r in sorted(set(d.repo[m]))}
    # paired bootstrap over repository families: v4 minus v3
    fam=sorted(set(d.g[m]));ix={f:np.flatnonzero(m&(d.g==f)) for f in fam};rng=np.random.default_rng(7);D=[]
    for _ in range(2000):
        i=np.concatenate([ix[f] for f in rng.choice(fam,len(fam))])
        if 0<y[i].sum()<len(i):
            f=lambda s,t:metrics(y[i],s[i],t)['conflict']['f1'];D.append((f(*S['v4_balanced'])-f(*S['v3_balanced']),AUC(y[i],s4[i])-AUC(y[i],s3[i]),AP(y[i],s4[i])-AP(y[i],s3[i])))
    q=np.quantile(D,[.025,.975],0);R['paired_bootstrap_v4_minus_v3']={n:dict(low=float(q[0,j]),high=float(q[1,j]),share_positive=float((np.array(D)[:,j]>0).mean())) for j,n in enumerate(['conflict_f1','roc_auc','average_precision'])}
    bins=[];
    for a in np.arange(0,1,.1):
        k=m&(cal>=a)&(cal<a+.1)
        if k.any():bins.append(dict(low=round(float(a),1),n=int(k.sum()),predicted=round(float(cal[k].mean()),3),observed=round(float(y[k].mean()),3)))
    R['calibration']=dict(bins=bins,brier_calibrated=float(brier_score_loss(y[m],cal[m])))
    R['files_already_edited_share_of_future_conflicts']=float(d.covered[m&(y==1)&d.clean].mean())
    out[role]=R
json.dump(dict(model_sha256=lock['model_sha256'],sets=out),open('v4/fresh_evaluation.json','w'),indent=1)
for role,R in out.items():
    print('\n##',role)
    for part in('overall','currently_clean'):
        for k,v in R['0.5'][part].items():
            c=v['conflict'];print(f"{part:16s}{k:22s} n={v['n']} conf={v['conflicts']} P={c['precision']:.3f} R={c['recall']:.3f} F1={c['f1']:.3f} AUC={c['roc_auc']:.3f} AP={v['average_precision']:.3f} FP={v['confusion_matrix'][0][1]} FN={v['confusion_matrix'][1][0]}")
    print(R['paired_bootstrap_v4_minus_v3']);print(R['calibration'])
    for r,v in R['per_repository'].items():print(f"  {r:26s} n={v['v4_balanced']['n']:4d} conf={v['v4_balanced']['conflicts']:3d} F1 v3 {v['v3_balanced']['conflict']['f1']:.3f} v4 {v['v4_balanced']['conflict']['f1']:.3f}  AUC v3 {v['v3_balanced']['conflict']['roc_auc'] or 0:.3f} v4 {v['v4_balanced']['conflict']['roc_auc'] or 0:.3f}")

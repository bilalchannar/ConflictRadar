"""Final frozen development table (engine_v5b). Rows at 25%/75% and merges made inside pull requests are marked: they may be learned from but are never scored.
   python table6.py <project> <name>"""
import sys,os,glob,pickle,json,hashlib;sys.path.insert(0,'D:/ConflictRadar-v5/lab')
import numpy as np
from joblib import Parallel,delayed
R='D:/ConflictRadar-v5/'
def one(f,N,rows,mined):
    O=pickle.load(open(f,'rb'))
    if not O:return None
    if mined:M=pickle.load(open(mined,'rb'));get=lambda i:([{**M[i]['base'],**M[i]['rich']}[n] for n in N],M[i]['y'],M[i]['fr'],M[i]['case'])
    else:get=rows.__getitem__
    zn=list(O[0]['x']);A=dict(X=[],Z=[],y=[],fr=[],c=[],t=[],done=[],known=[])
    for o in O:
        x,y,fr,c=get(o['i']);assert (int(y),float(fr),c)==(o['y'],o['fr'],o['case']),'row mismatch'
        for k,v in zip(A,(x,[o['x'][k] for k in zn],o['y'],fr,c,o['t'],o['done'],o['open_known'])):A[k].append(v)
    return dict(zn=zn,**{k:np.array(v) for k,v in A.items()})
def build(P,extra=True,jobs=4,sealed=False):
    T=dict(np.load(P+'/data/v4_development.npz'));N=[str(x) for x in T['feature_names']];J=[]
    for F,s in ((('sealed',3),) if sealed else (('repos',0),('extra',2)) if extra else (('repos',0),)):
        for f in sorted(glob.glob(R+f'g5_{F}/*.pkl')):
            k=os.path.basename(f)[:-4];r=k.replace('__','/',1);m=R+f'mined_{F}/{k}.pkl'
            if os.path.exists(m):J.append((r,s or 1,(f,N,None,m)))
            else:J.append((r,0,(f,N,{int(i):(T['X'][i].tolist(),int(T['y'][i]),float(T['snapshot_fraction'][i]),str(T['case_id'][i])) for i in np.flatnonzero(T['repository']==r)},None)))
    O=[(r,s,o) for (r,s,_),o in zip(J,Parallel(jobs)(delayed(one)(*a) for _,_,a in J)) if o is not None];zn=O[0][2]['zn'];assert all(o['zn']==zn for _,_,o in O)
    D={k:np.concatenate([o[k] for _,_,o in O]) for k in('X','Z','y','fr','c','t','done','known')};D['r']=np.concatenate([np.full(len(o['y']),r,dtype='U60') for r,_,o in O]);D['src']=np.concatenate([np.full(len(o['y']),s) for _,s,o in O]);D['g']=np.array([r.split('/')[0].lower() for r in D['r']]);D['X']=D['X'].astype(float);D['Z']=D['Z'].astype(float)
    D['key']=np.array([f'{r}|{c}|{f}' for r,c,f in zip(D['r'],D['c'],D['fr'])]);first=np.zeros(len(D['key']),bool);first[np.unique(D['key'],return_index=True)[1]]=True;D={k:v[first] for k,v in D.items()}   # a pair of commits met twice counts once
    o=np.argsort(D['key'],kind='stable');D={k:v[o] for k,v in D.items()};D['clean']=D['X'][:,N.index('snapshot_conflict')]==0;D['names']=np.array(N);D['znames']=np.array(zn);return D
def load(name):
    D=dict(np.load(R+f'out/{name}.npz',allow_pickle=False));D['names']=D['names'].tolist();D['znames']=D['znames'].tolist();return D
if __name__=='__main__':
    P,name=sys.argv[1:3];D=build(P);S=json.load(open(P+'/evaluation/protocol_v5.json'))['repositories'];bad={r['repository'].split('/')[0].lower() for r in S if r['role']!='development'}&set(D['g']);assert not bad,('sealed or already seen owner',bad);np.savez(R+f'out/{name}.npz',**D);h=D['fr']==.5
    for s,n in((0,'v4 repositories'),(1,'new repositories'),(2,'inside pull requests')):m=(D['src']==s)&h;print(n.ljust(22),'repos',len(set(D['r'][m])),'owners',len(set(D['g'][m])),'pairs',m.sum(),'conflicts',D['y'][m].sum(),'clean today',(m&D['clean']).sum(),'of them conflict later',D['y'][m&D['clean']].sum())
    print('features',D['X'].shape[1],'+',D['Z'].shape[1],'rows',len(D['y']),'open work known',D['known'][h&(D['src']<2)].mean().round(3),'sha',hashlib.sha256(D['key'].tobytes()+np.nan_to_num(D['Z'],nan=-9e9).tobytes()+D['X'].tobytes()).hexdigest()[:16])

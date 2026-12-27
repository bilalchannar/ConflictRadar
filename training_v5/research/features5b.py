"""Final feature pass. Trial merges against open branches are copied from the first pass where the code gives the same answer; everything else is computed again.
python features5b.py <project> <repos|extra|sealed> owner/name.  Rows at 25% and 75% (training only) are computed as an ordinary clone would see them."""
import sys,os,pickle,hashlib,time;sys.path.insert(0,'D:/ConflictRadar-v5/lab');P,F,name=sys.argv[1:4];sys.path.insert(0,P+'/pipeline')
import numpy as np;from pathlib import Path
from engine_v5b import *
R=Path('D:/ConflictRadar-v5');key=name.replace('/','__');OUT=R/os.environ.get('CR_OUT','g5_'+F);OLD=R/('f5_'+F)/(key+'.pkl')
def main():
    o=OUT/(key+'.pkl');o.parent.mkdir(exist_ok=True)
    if o.exists():return
    t0=time.time();I=pickle.load(open(R/'index'/(key+'.pkl'),'rb'));h=History(Path(os.environ.get('CR_REPOS',R/('sealed' if F=='sealed' else 'repos')))/(key+'.git'),I);f=R/'outcomes'/(key+'.pkl')
    if f.exists():h.outcomes.update({m:v for m,v in pickle.load(open(f,'rb')).items() if v[2] or not v[0]})
    case={}
    for i in h.merges:
        k=hashlib.sha256(' '.join(sorted(h.sha[p] for p in h.parents[i])).encode()).hexdigest();v=(not I['main'][i],h.ct[i],h.sha[i]);w=case.get(k)
        if w is None or v<w[0]:case[k]=(v,i)
    old={r['i']:r for r in pickle.load(open(OLD,'rb'))} if OLD.exists() else {};m=R/('mined_'+F)/(key+'.pkl');Q=[]
    if m.exists():Q=[(i,r['case'],r['fr'],int(r['y']),h.ix[r['a']],h.ix[r['b']],r['t']) for i,r in enumerate(pickle.load(open(m,'rb')))]
    else:
        assert F=='repos';T=dict(np.load(P+'/data/v4_development.npz'))
        for i in np.flatnonzero(T['repository']==name).tolist():
            c,fr=str(T['case_id'][i]),float(T['snapshot_fraction'][i]);a,b=h.parents[case[c][1]];z=h.base(a,b);t=int(h.ct[z]+fr*(h.ct[b]-h.ct[z]))
            def at(x):
                while h.newest[x]>t:x=h.parents[x][0]
                return x
            try:Q.append((i,c,fr,int(T['y'][i]),at(a),at(b),t))
            except IndexError:continue
    out=[];bad={};copied=again=0
    for i,c,fr,y,a,b,t in sorted(Q,key=lambda q:(q[6],q[0])):
        try:
            q=Question(h,a,b,t,trials=False);w=old.get(i) if fr==.5 else None;ok=w is not None and max(len(q.A),len(q.B))<=200
            if fr==.5 and not ok:q=Question(h,a,b,t);again+=1
            x=q.features()
            if ok:
                assert (w['case'],w['t'],w['a'],w['b'])==(c,t,h.sha[a],h.sha[b]);copied+=1
                for k in x:
                    if k.startswith(('fly_','trial_','wip_')) or 'fork' in k:x[k]=w['x'][k]
                q.open_known=w['open_known']
        except Exception as e:bad[repr(e)[:80]]=bad.get(repr(e)[:80],0)+1;continue
        e=case[c][1];out.append(dict(i=i,case=c,fr=fr,y=y,t=t,done=h.ct[e],a=h.sha[a],b=h.sha[b],open_known=q.open_known,x=x))
    pickle.dump(out,open(str(o)+'.tmp','wb'),5);os.replace(str(o)+'.tmp',o);print(name,'rows',len(out),'copied',copied,'tried again',again,'errors',bad,f'{(time.time()-t0)/max(1,len(out))*1000:.0f} ms/row, total {time.time()-t0:.0f}s',flush=True)
main()

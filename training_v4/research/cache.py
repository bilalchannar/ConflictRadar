import sys,pickle
from stage import *
def get(roles,tag,skip=()):
    rows=[]
    for f in sorted(glob.glob('mined/*.jsonl')):
        for l in open(f):
            r=json.loads(l)
            if ROLE[r['repository']] not in roles:break
            rows.append(r)
    d=data(rows);Z,y,o=file_arrays(rows)
    d.repo=np.array([r['repository'] for r in rows]);d.base_file=np.array([r['file_overlap_baseline'] for r in rows]);d.base_line=np.array([r['line_overlap_baseline'] for r in rows])
    d.covered=np.array([any(q[1] for q in r['files']) for r in rows]);d.paths=None;del d.rows
    pickle.dump((d,(Z,y,o)),open(f'out/{tag}.pkl','wb'),protocol=5);return d,(Z,y,o)
if __name__=='__main__':
    d,(Z,y,o)=get({'development'},'dev');m=d.fr==.5
    print('rows',len(d.y),'at50',m.sum(),'conf',d.y[m].sum(),'repos',len(set(d.repo)),'files',len(y),'file conflicts',y.sum())
    c=m&(d.y==1);print('conflicting merges where a conflicting file was already edited by B: all %.3f, currently clean %.3f'%(d.covered[c].mean(),d.covered[c&d.clean].mean()))

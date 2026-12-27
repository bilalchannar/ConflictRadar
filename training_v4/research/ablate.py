import os;os.environ['OMP_NUM_THREADS']='1'
import pickle,json;from stage import *
d,_=pickle.load(open('out/dev_final.pkl','rb'));del _
R=d.names[25:]
G={'Merge history of this repo':[n for n in R if n.startswith('prior_') or 'conflict_file' in n or 'conflict_dir' in n or n in('age_vs_median',)],
'File activity on the target branch':[n for n in R if '_touch' in n or n.startswith('repo_') or 'collision' in n or n.startswith('b_authors') or n in('b_file_authors_max','b_mean_file_lines','b_existing_files_share','hot_hunks','hot_files_near')],
'Edit proximity and file kinds':[n for n in R if 'gap' in n or 'kind' in n or 'hunks_' in n or '_has_' in n or 'dir' in n and 'conflict' not in n or 'conflicted_now' in n or n.startswith('shared_share') or n=='shared_not_conflicted']}
G['Branch behaviour']=[n for n in R if not any(n in v for v in G.values())]
print({k:len(v) for k,v in G.items()},len(R),sum(map(len,G.values())))
f=lambda X,y,w:(lambda M:lambda Z:M.predict_proba(Z)[:,1])(lgb.LGBMClassifier(n_estimators=400,learning_rate=.03,num_leaves=12,min_child_samples=60,subsample=.8,subsample_freq=1,colsample_bytree=.3,reg_lambda=10,verbose=-1,n_jobs=1,random_state=0).fit(X,y,sample_weight=w))
o={}
def run(n,c):
    o[n]=cv(d,f,c,(.25,.5,.75),seeds=(1,2))[0];print(f'{n:52s}',o[n],flush=True)
b=list(range(25));I=lambda v:[d.names.index(n) for n in v]
run('25 original features only',b);run('all features',None)
for k,v in G.items():run('original + '+k,b+I(v))
for k,v in G.items():run('all minus '+k,[i for i in range(len(d.names)) if d.names[i] not in v])
json.dump(dict(groups=G,results=o),open('v4/ablation.json','w'),indent=1)

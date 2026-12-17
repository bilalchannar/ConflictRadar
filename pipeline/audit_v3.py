"""Independent audit of the expanded corpus, frozen holdout and v3 inference."""
import json,hashlib,random,shutil
from pathlib import Path
import numpy as np
from sklearn.metrics import confusion_matrix
from engine import ROOT,FEATURES,Extractor,run_git,dump
from predict import predict
from train_v2 import folds

RUN=ROOT/'training/run-v3';EXP=ROOT/'expansion-v3'
def read(p):return [json.loads(s) for s in Path(p).read_text().splitlines()]
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    report=json.loads((RUN/'fresh_evaluation.json').read_text());lock=json.loads((RUN/'frozen_model.json').read_text())
    assert lock['model_sha256']==digest(RUN/'model/conflictradar.joblib')==report['model_sha256']
    assert lock['trainer_sha256']==digest(ROOT/'pipeline/train_v3.py')
    for name,value in report['fresh_features_sha256'].items():assert digest(EXP/name/'features.jsonl')==value
    assert json.loads((EXP/'ancestry_audit.json').read_text())['passed']
    outcomes=[];rows=[]
    assert json.loads((EXP/'supplement/ancestry_audit.json').read_text())['passed']
    for stage in ['dev','fresh','supplement/fresh']:
        assert not json.loads((EXP/stage/'worker_errors.json').read_text())
        oo=read(EXP/stage/'outcomes.jsonl');rr=read(EXP/stage/'features.jsonl')
        assert len(oo)==json.loads((EXP/stage/'selection_audit.json').read_text())['selected_cases']
        outcomes.extend(oo);rows.extend(rr)
    lookup={r['case_id']:r for r in outcomes};assert len(lookup)==len(outcomes)
    oldids={r['case_id'] for r in read(ROOT/'training/run-v1/outcomes.jsonl')};assert not oldids&set(lookup)
    seen=set()
    for r in rows:
        o=lookup[r['case_id']];key=(r['case_id'],r['snapshot_fraction'])
        assert key not in seen;seen.add(key)
        assert r['label']==o['label'] and r['split']==o['split']
        assert o['parents']==[r['target_final'],r['source_final']]
        assert r['snapshot_at']<r['merge_at'] and r['snapshot_b']!=r['source_final']
        assert set(r['features'])==set(FEATURES) and all(np.isfinite(v) for v in r['features'].values())
    rng=random.Random(20261103);replays=0
    for split in ['development','fresh_test']:
        for label in [0,1]:
            eligible=[r for r in outcomes if r['split']==split and r['label']==label]
            for r in rng.sample(eligible,min(15,len(eligible))):
                repo=ROOT/'repositories'/(r['repository'].replace('/','__')+'.git')
                p=run_git(repo,['merge-tree','--write-tree','--no-messages',*r['parents']],scratch=ROOT/'work/v3-audit-objects')
                assert p.returncode==r['label'] and p.stdout.splitlines()[0].decode()==r['tree']
                replays+=1
    vectors=0
    for r in rng.sample(rows,min(16,len(rows))):
        repo=ROOT/'repositories'/(r['repository'].replace('/','__')+'.git');e=Extractor(repo)
        f,m=e.extract(r['snapshot_a'],r['snapshot_b'],r['snapshot_at'])
        assert all(np.isclose(v,r['features'][k]) for k,v in f.items())
        for side in ['a','b']:
            p=run_git(repo,['rev-list','--count',r['snapshot_base']+'..'+r['snapshot_'+side]])
            assert p.returncode==0 and int(p.stdout)==f['commits_'+side]
        vectors+=1
    dev=read(RUN/'development_features.jsonl');nested=read(RUN/'nested_predictions.jsonl')
    fresh=[r for r in rows if r['split']=='fresh_test' and r['snapshot_fraction']==.5]
    assert not {r['family'] for r in dev}&{r['family'] for r in fresh}
    assert len(nested)==len(dev)==len({r['case_id'] for r in dev})
    y=np.array([r['label'] for r in dev]);g=np.array([r['family'] for r in dev])
    for i,(a,b) in enumerate(folds(y,g,5,20261103)):
        saved=json.loads((RUN/'folds'/f'{i}.json').read_text())
        assert saved['validation_cases']==[dev[j]['case_id'] for j in b]
        assert set(saved['training_families'])==set(g[a]) and set(saved['validation_families'])==set(g[b])
        folds(y[a],g[a],3,20261103+i)
        for k,j in enumerate(b):
            assert nested[j]['case_id']==dev[j]['case_id'] and nested[j]['score']==saved['scores'][k]
            for name,t in saved['thresholds'].items():assert nested[j]['decisions'][name]==int(nested[j]['score']>=t)
    nested_report=json.loads((RUN/'development_evaluation.json').read_text())
    for name in ['balanced','precision']:
        assert confusion_matrix(y,[r['decisions'][name] for r in nested],labels=[0,1]).tolist()==nested_report['nested'][name]['confusion_matrix']
    request=json.loads((RUN/'model/example_request.json').read_text());expected=json.loads((RUN/'model/expected_example.json').read_text());responses={}
    for point in [None,'balanced','precision']:
        r=predict(RUN/'model/conflictradar.joblib',request,point)
        assert r['features']==expected['features'] and np.isclose(r['risk_score'],expected['score'])
        assert r['threshold']==lock['thresholds'][point or 'balanced']
        assert r['above_threshold']==(r['risk_score']>=r['threshold'])
        responses[point or 'default']=r
    assert responses['default']==responses['balanced']
    dump(RUN/'model/example_responses.json',responses)
    audit=dict(passed=True,expanded_outcomes=len(outcomes),linked_expanded_snapshots=len(rows),independent_replays=replays,
        recomputed_vectors=vectors,nested_predictions_checked=len(nested),fresh_primary_cases=len(fresh),
        family_disjoint=True,model_freeze_hash_verified=True,default_balanced_verified=True,
        model_sha256=lock['model_sha256'],note='Modern Git replay and software checks, not independently documented historical developer outcomes.')
    dump(RUN/'data_validation.json',audit)
    source=RUN/'source';source.mkdir(exist_ok=True);hashes={}
    for name in ['engine.py','mine.py','train.py','train_v2.py','train_v3.py','expand_v3.py','supplement_v3.py','predict.py','audit_v3.py','test_selection.py','test_pipeline.py','requirements.txt']:
        p=ROOT/'pipeline'/name;shutil.copy2(p,source/name);hashes[name]=digest(p)
    shutil.copy2(ROOT/'collect.py',source/'collect.py');hashes['collect.py']=digest(ROOT/'collect.py')
    dump(source/'sha256.json',hashes)
    print(json.dumps(audit,indent=2),flush=True)

if __name__=='__main__':main()

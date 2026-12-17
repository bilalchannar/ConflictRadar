"""Independent data and artifact audit against native Git and the shared extractor."""
import argparse,collections,hashlib,json,random,subprocess
from pathlib import Path
import numpy as np
from engine import ROOT,FEATURES,Extractor,run_git,dump
from predict import predict

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',default='run-v1');a=p.parse_args();run=ROOT/'training'/a.run
    outcomes=[json.loads(x) for x in (run/'outcomes.jsonl').read_text().splitlines()]
    features=[json.loads(x) for x in (run/'features.jsonl').read_text().splitlines()]
    lookup={r['case_id']:r for r in outcomes};errors=[];checks=collections.Counter();rng=random.Random(20261031)
    assert len(lookup)==len(outcomes)
    for row in features:
        original=lookup[row['case_id']]
        assert row['label']==original['label']
        assert original['parents']==[row['target_final'],row['source_final']]
        assert row['split']==original['split'] and row['snapshot_at']<row['merge_at']
        assert set(row['features'])==set(FEATURES)
        checks['linked_snapshots']+=1
    sample=[]
    for label in [0,1]:
        eligible=[r for r in outcomes if r['label']==label]
        sample.extend(rng.sample(eligible,min(15,len(eligible))))
    for row in sample:
        repo=ROOT/'repositories'/(row['repository'].replace('/','__')+'.git')
        p=run_git(repo,['merge-tree','--write-tree','--no-messages',*row['parents']],scratch=ROOT/'work'/'audit-objects')
        assert p.returncode==row['label'],(row['case_id'],p.returncode,row['label'])
        checks['independent_single_replays']+=1
    for row in rng.sample(features,min(12,len(features))):
        repo=ROOT/'repositories'/(row['repository'].replace('/','__')+'.git');e=Extractor(repo)
        f,m=e.extract(row['snapshot_a'],row['snapshot_b'],row['snapshot_at'])
        for name,value in f.items():assert np.isclose(value,row['features'][name]),name
        for side in ['a','b']:
            count=run_git(repo,['rev-list','--count',row['snapshot_base']+'..'+row['snapshot_'+side]])
            assert count.returncode==0 and int(count.stdout)==f['commits_'+side]
            authors=run_git(repo,['log','--format=%ae',row['snapshot_base']+'..'+row['snapshot_'+side]])
            assert authors.returncode==0
            # Empty author-email fallback is deliberately excluded from this independent email-only check.
            emails=authors.stdout.decode('utf-8','replace').splitlines()
            if all(emails):assert len({s.strip().lower() for s in emails})==f['authors_'+side]
        checks['recomputed_feature_vectors']+=1
    model=run/'model'/'conflictradar.joblib';req=json.loads((run/'model'/'example_request.json').read_text())
    actual=predict(model,req);expected=json.loads((run/'model'/'expected_example.json').read_text())
    assert actual['features']==expected['features']
    assert np.isclose(actual['risk_score'],expected['score'])
    dump(run/'model'/'example_response.json',actual)
    checks['shared_extractor_inference_parity']=1
    report=dict(passed=True,checks=dict(checks),outcomes=len(outcomes),feature_rows=len(features),
        model_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
        note='Synthetic correctness and modern Git replay agreement verified; external historical developer outcomes are not verified.')
    dump(run/'data_validation.json',report);print(json.dumps(report,indent=2))
if __name__=='__main__':main()

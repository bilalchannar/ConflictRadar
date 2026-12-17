"""V3 development-only model freeze, followed by one fresh-family evaluation."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2');os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import argparse,json,hashlib,shutil
from pathlib import Path
import numpy as np
import joblib
from sklearn.metrics import average_precision_score
from engine import ROOT,FEATURES,VERSION,dump
from train import arrays,make_model,metrics,group_ci
from train_v2 import CANDIDATES,folds,threshold_for_beta,decisions_metrics
OUT=ROOT/'training/run-v3';EXP=ROOT/'expansion-v3'

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return [json.loads(s) for s in Path(p).read_text().splitlines()]

def select(x,y,g,n,seed,label):
    parts=folds(y,g,n,seed);results=[];all_scores=[]
    clean=x[:,FEATURES.index('snapshot_conflict')]==0
    assert len(set(y[clean]))==2
    for params in CANDIDATES:
        score=np.empty(len(y))
        for a,b in parts:score[b]=make_model(params).fit(x[a],y[a]).predict_proba(x[b])[:,1]
        ap=float(average_precision_score(y,score));early=float(average_precision_score(y[clean],score[clean]))
        results.append(dict(parameters=params,overall_ap=ap,currently_clean_ap=early,selection_score=(ap+early)/2));all_scores.append(score)
        print(label,params,'mean AP',round((ap+early)/2,4),flush=True)
    index=int(np.argmax([r['selection_score'] for r in results]));score=all_scores[index]
    return CANDIDATES[index],{'balanced':threshold_for_beta(y,score,1),'precision':threshold_for_beta(y,score,.5)},results

def train():
    OUT.mkdir(exist_ok=True)
    if (OUT/'frozen_model.json').exists():
        frozen=json.loads((OUT/'frozen_model.json').read_text());assert frozen['model_sha256']==digest(OUT/'model/conflictradar.joblib');print('Model already frozen; preserved.');return
    assert json.loads((EXP/'supplement/ancestry_audit.json').read_text())['passed']
    assert not json.loads((EXP/'dev/worker_errors.json').read_text())
    old=[r for r in read(ROOT/'training/run-v1/features.jsonl') if r['split'] in ('train','validation') and r['snapshot_fraction']==.5]
    new=[r for r in read(EXP/'dev/features.jsonl') if r['snapshot_fraction']==.5]
    rows=old+new;assert new and len({r['case_id'] for r in rows})==len(rows)
    entries=json.loads((EXP/'protocol.json').read_text())['repositories']+json.loads((EXP/'supplement/protocol.json').read_text())['repositories'];fresh={e['repository'] for e in entries if e['provisional_split']=='fresh_test'}
    assert not {r['repository'] for r in rows}&fresh
    x,y=arrays(rows);g=np.array([r['family'] for r in rows]);assert np.isfinite(x).all()
    plan=dict(original_development_cases=len(old),added_development_cases=len(new),development_families=len(set(g)),
        selection='Equal-weight mean of overall and currently-clean group-OOF average precision; no fresh-test labels.',
        outer_folds=5,inner_folds=3,final_folds=5,candidates=CANDIDATES,primary_operating_point='balanced',
        original_test_excluded=True,fresh_repositories=sorted(fresh),supplement_protocol_sha256=digest(EXP/'supplement/protocol.json'),new_data_sha256=digest(EXP/'dev/features.jsonl'),
        old_data_sha256=digest(ROOT/'training/run-v1/features.jsonl'),trainer_sha256=digest(__file__),
        validation_helper_sha256=digest(Path(__file__).with_name('train_v2.py')),extractor_sha256=digest(Path(__file__).with_name('engine.py')),
        threshold_rule='F1 for balanced default; F0.5 for optional precision mode, selected solely from development OOF predictions.')
    if (OUT/'protocol.json').exists():assert json.loads((OUT/'protocol.json').read_text())==plan
    dump(OUT/'protocol.json',plan)
    score=np.empty(len(y));decisions={k:np.empty(len(y),dtype=int) for k in ('balanced','precision')}
    reports=[]
    for i,(a,b) in enumerate(folds(y,g,5,20261103)):
        p=OUT/'folds'/f'{i}.json'
        if p.exists():
            row=json.loads(p.read_text());assert row['trainer_sha256']==plan['trainer_sha256'] and row['validation_cases']==[rows[j]['case_id'] for j in b]
        else:
            params,thresholds,selection=select(x[a],y[a],g[a],3,20261103+i,f'outer {i+1}')
            s=make_model(params).fit(x[a],y[a]).predict_proba(x[b])[:,1]
            row=dict(trainer_sha256=plan['trainer_sha256'],training_families=sorted(set(g[a])),validation_families=sorted(set(g[b])),
                validation_cases=[rows[j]['case_id'] for j in b],scores=s.tolist(),parameters=params,thresholds=thresholds,selection=selection)
            dump(p,row)
        score[b]=row['scores']
        for name in decisions:decisions[name][b]=(score[b]>=row['thresholds'][name]).astype(int)
        reports.append({k:v for k,v in row.items() if k not in ('scores','validation_cases')})
        print('Completed outer fold',i+1,flush=True)
    clean=x[:,FEATURES.index('snapshot_conflict')]==0
    nested={k:decisions_metrics(y,score,d) for k,d in decisions.items()}
    nested_clean={k:decisions_metrics(y[clean],score[clean],d[clean]) for k,d in decisions.items()}
    params,thresholds,selection=select(x,y,g,5,20261113,'final development')
    model=make_model(params).fit(x,y);folder=OUT/'model';folder.mkdir(exist_ok=True)
    bundle=dict(model=model,feature_names=FEATURES,threshold=thresholds['balanced'],thresholds=thresholds,default_operating_point='balanced',
        version=VERSION,parameters=params,extractor_sha256=plan['extractor_sha256'])
    joblib.dump(bundle,folder/'conflictradar.joblib');loaded=joblib.load(folder/'conflictradar.joblib')
    assert np.array_equal(model.predict_proba(x[:20]),loaded['model'].predict_proba(x[:20]))
    dump(folder/'schema.json',dict(feature_names=FEATURES,thresholds=thresholds,default_operating_point='balanced',extractor_sha256=plan['extractor_sha256']))
    with (OUT/'development_features.jsonl').open('w') as f:
        for r in rows:f.write(json.dumps(r)+'\n')
    with (OUT/'nested_predictions.jsonl').open('w') as f:
        for i,r in enumerate(rows):f.write(json.dumps(dict(case_id=r['case_id'],family=r['family'],label=int(y[i]),score=float(score[i]),decisions={k:int(v[i]) for k,v in decisions.items()}))+'\n')
    dump(OUT/'development_evaluation.json',dict(protocol=plan,selected_parameters=params,thresholds=thresholds,final_selection=selection,
        nested=nested,nested_currently_clean=nested_clean,outer_folds=reports))
    example=rows[0]
    dump(folder/'example_request.json',dict(repository_path=str(ROOT/'repositories'/(example['repository'].replace('/','__')+'.git')),
        branch_a=example['snapshot_a'],branch_b=example['snapshot_b'],observed_at=example['snapshot_at']))
    dump(folder/'expected_example.json',dict(features=example['features'],score=float(model.predict_proba(x[:1])[0,1])))
    # This lock is required before the separate fresh-label mining stage can run.
    dump(OUT/'frozen_model.json',dict(model_sha256=digest(folder/'conflictradar.joblib'),schema_sha256=digest(folder/'schema.json'),
        protocol_sha256=digest(OUT/'protocol.json'),trainer_sha256=plan['trainer_sha256'],thresholds=thresholds,
        note='Frozen before generation or examination of fresh-test conflict labels.'))
    print('V3 model and thresholds frozen before fresh labels.',flush=True)

def evaluate():
    if (OUT/'fresh_evaluation.json').exists():raise RuntimeError('Fresh set already evaluated; do not repeat adaptive evaluation.')
    lock=json.loads((OUT/'frozen_model.json').read_text());assert lock['model_sha256']==digest(OUT/'model/conflictradar.joblib')
    assert lock['schema_sha256']==digest(OUT/'model/schema.json') and lock['protocol_sha256']==digest(OUT/'protocol.json')
    assert lock['trainer_sha256']==digest(__file__)
    assert not json.loads((EXP/'fresh/worker_errors.json').read_text())
    assert not json.loads((EXP/'supplement/fresh/worker_errors.json').read_text())
    all_fresh=read(EXP/'fresh/features.jsonl')+read(EXP/'supplement/fresh/features.jsonl')
    rows=[r for r in all_fresh if r['snapshot_fraction']==.5]
    dev=read(OUT/'development_features.jsonl');assert not {r['family'] for r in dev}&{r['family'] for r in rows}
    assert not {r['case_id'] for r in dev}&{r['case_id'] for r in rows}
    assert rows,'No eligible fresh snapshots; cannot claim validation'
    x,y=arrays(rows);clean=x[:,FEATURES.index('snapshot_conflict')]==0
    scores={};thresholds={};bundles={}
    for version in ('v1','v2','v3'):
        b=joblib.load(ROOT/f'training/run-{version}/model/conflictradar.joblib');bundles[version]=b;s=b['model'].predict_proba(x)[:,1]
        scores[version+'_balanced']=s;thresholds[version+'_balanced']=b.get('thresholds',{}).get('balanced',b['threshold'])
        if version=='v3':scores['v3_precision']=s;thresholds['v3_precision']=b['thresholds']['precision']
    for name,key in [('file_overlap','file_overlap_baseline'),('file_line_overlap','line_overlap_baseline')]:scores[name]=np.array([r[key] for r in rows]);thresholds[name]=.5
    scores['snapshot_trial_merge']=x[:,FEATURES.index('snapshot_conflict')];thresholds['snapshot_trial_merge']=.5
    overall={k:metrics(y,s,thresholds[k]) for k,s in scores.items()};early={k:metrics(y[clean],s[clean],thresholds[k]) for k,s in scores.items()}
    per_repo={repo:{k:metrics(y[mask],s[mask],thresholds[k]) for k,s in scores.items()} for repo in sorted({r['repository'] for r in rows})
        for mask in [np.array([r['repository']==repo for r in rows])]}
    ci={k:group_ci(rows,s,thresholds[k]) for k,s in scores.items() if k in ('v1_balanced','v2_balanced','v3_balanced')}
    secondary={}
    for fraction in (.25,.75):
        rr=[r for r in all_fresh if r['snapshot_fraction']==fraction]
        if not rr:continue
        xx,yy=arrays(rr);cc=xx[:,FEATURES.index('snapshot_conflict')]==0;ss={}
        for version,b in bundles.items():ss[version+'_balanced']=b['model'].predict_proba(xx)[:,1]
        ss['v3_precision']=ss['v3_balanced']
        ss['file_overlap']=np.array([r['file_overlap_baseline'] for r in rr])
        ss['file_line_overlap']=np.array([r['line_overlap_baseline'] for r in rr])
        ss['snapshot_trial_merge']=xx[:,FEATURES.index('snapshot_conflict')]
        secondary[str(fraction)]={'overall':{k:metrics(yy,v,thresholds[k]) for k,v in ss.items()},
            'currently_clean':{k:metrics(yy[cc],v[cc],thresholds[k]) for k,v in ss.items()}}
    report=dict(status='research_candidate_not_promoted',cases=len(rows),conflicts=int(y.sum()),repositories=len({r['repository'] for r in rows}),
        fresh_protocol='Eight preassigned repository families, never used for model or threshold selection; native replay labels generated after model freeze.',
        overall=overall,currently_clean=early,secondary_snapshots=secondary,per_repository=per_repo,bootstrap=ci,
        model_sha256=lock['model_sha256'],fresh_features_sha256={name:digest(EXP/name/'features.jsonl') for name in ['fresh','supplement/fresh']},
        limitations=['Small number of fresh repository families; convenience sample, not representative of GitHub.',
            'Historical native Git replays, not independently verified historical developer outcomes.',
            'No automatic deployment. Model scores remain uncalibrated. Snapshot and branch-size eligibility rules remain unchanged.'])
    dump(OUT/'fresh_evaluation.json',report)
    with (OUT/'fresh_predictions.jsonl').open('w') as f:
        for i,r in enumerate(rows):f.write(json.dumps(dict(case_id=r['case_id'],repository=r['repository'],label=int(y[i]),scores={k:float(s[i]) for k,s in scores.items()}))+'\n')
    d=json.loads((OUT/'development_evaluation.json').read_text());lines=['# ConflictRadar v3: expanded development and fresh evaluation','',
        f"Development: {len(dev):,} distinct 50% snapshot cases across {len({r['family'] for r in dev})} repository families. Added {d['protocol']['added_development_cases']:,} development cases.",'',
        report['fresh_protocol'],'',f"Fresh primary evaluation: {len(rows):,} cases, {int(y.sum()):,} conflicts, {report['repositories']} repositories with eligible data.",'',
        '## Fresh primary comparison','', '| Model or baseline | Precision | Recall | F1 | ROC-AUC | False positives | False negatives |','|---|---:|---:|---:|---:|---:|---:|']
    def fmt(v):return 'undefined' if v is None else f'{v:.4f}'
    for name,m in overall.items():
        c=m['conflict'];cm=m['confusion_matrix'];lines.append(f"| {name} | {fmt(c['precision'])} | {fmt(c['recall'])} | {fmt(c['f1'])} | {fmt(c['roc_auc'])} | {cm[0][1]} | {cm[1][0]} |")
    lines+=['','## Future conflicts among currently clean pairs','', '| Model or baseline | Cases | Conflicts | Precision | Recall | F1 |','|---|---:|---:|---:|---:|---:|']
    for name,m in early.items():
        if not m['n']:continue
        c=m['conflict'];lines.append(f"| {name} | {m['n']} | {m['conflicts']} | {fmt(c['precision'])} | {fmt(c['recall'])} | {fmt(c['f1'])} |")
    lines+=['','## Scope and reproducibility','',*['- '+s for s in report['limitations']],'',
        'The balanced F1 threshold is the v3 default; strict precision mode is optional. The selection objective equally weights overall and currently-clean average precision. Nested development folds and frozen thresholds are in development_evaluation.json. Per-repository metrics, fixed-model 25%/75% snapshot checks and exploratory family-bootstrap intervals are in fresh_evaluation.json.','',
        'All files live on D:. Existing v1/v2 artifacts and the original 42-repository manifest remain preserved. Expansion selection, provenance, ancestry audits and mining exclusions are in expansion-v3/, including its pre-training supplement/. Data-volume targets are not automatically satisfied by adding repositories.','']
    (OUT/'BENCHMARK.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps(dict(cases=len(rows),fresh=overall,currently_clean=early),indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['train','evaluate']);a=p.parse_args()
    train() if a.stage=='train' else evaluate()

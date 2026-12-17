"""Nested repository-family validation and explicit alert operating points.
Original test repositories never participate in fitting or threshold selection.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import json,hashlib,shutil,platform
from pathlib import Path
import numpy as np
import joblib,sklearn
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import average_precision_score,precision_recall_curve
from engine import ROOT,FEATURES,VERSION,dump
from train import arrays,make_model,metrics

OUT=ROOT/'training/run-v2'
CANDIDATES=[dict(max_leaf_nodes=l,class_weight=w) for l in (7,31) for w in (None,'balanced')]

def threshold_for_beta(y,s,beta):
    p,r,t=precision_recall_curve(y,s)
    f=(1+beta*beta)*p[:-1]*r[:-1]/np.maximum(1e-15,beta*beta*p[:-1]+r[:-1])
    return float(t[np.flatnonzero(np.isclose(f,f.max(),rtol=0,atol=1e-12))[-1]])

def folds(y,g,n,seed):
    parts=list(StratifiedGroupKFold(n_splits=n,shuffle=True,random_state=seed).split(np.zeros(len(y)),y,g))
    seen=np.zeros(len(y),dtype=int)
    for a,b in parts:
        assert not (set(g[a]) & set(g[b]))
        assert len(set(y[a]))==2 and len(set(y[b]))==2
        seen[b]+=1
    assert np.all(seen==1)
    return parts

def select(x,y,g,n,seed,label):
    parts=folds(y,g,n,seed);scores=[];predictions=[]
    for params in CANDIDATES:
        pred=np.empty(len(y))
        for a,b in parts:
            m=make_model(params).fit(x[a],y[a]);pred[b]=m.predict_proba(x[b])[:,1]
        ap=float(average_precision_score(y,pred));scores.append(dict(parameters=params,group_oof_average_precision=ap));predictions.append(pred)
        print(label,params,'OOF AP',round(ap,4),flush=True)
    selected=int(np.argmax([r['group_oof_average_precision'] for r in scores]))
    score=predictions[selected]
    thresholds={'balanced':threshold_for_beta(y,score,1),'precision':threshold_for_beta(y,score,.5)}
    return CANDIDATES[selected],thresholds,scores

def decisions_metrics(y,score,decisions):
    m=metrics(y,score,.5)
    discrete=metrics(y,np.asarray(decisions,dtype=float),.5)
    for name in ['clean','conflict']:
        auc=m[name]['roc_auc'];m[name]=discrete[name];m[name]['roc_auc']=auc
    m['confusion_matrix']=discrete['confusion_matrix'];m['threshold']=None
    m['note']='Predictions use independently selected thresholds for each outer fold.'
    return m

def main():
    OUT.mkdir(exist_ok=True)
    if (OUT/'evaluation.json').exists():raise RuntimeError('Completed run-v2 already exists; do not overwrite evaluated runs.')
    original=ROOT/'training/run-v1'
    audit=json.loads((original/'data_validation.json').read_text());assert audit['passed']
    rows=[json.loads(s) for s in (original/'features.jsonl').read_text().splitlines()]
    dev=[r for r in rows if r['split'] in ('train','validation') and r['snapshot_fraction']==.5]
    test=[r for r in rows if r['split']=='test' and r['snapshot_fraction']==.5]
    assert not(set(r['family'] for r in dev)&set(r['family'] for r in test))
    assert len({r['case_id'] for r in dev})==len(dev)
    x,y=arrays(dev);g=np.array([r['family'] for r in dev]);tx,ty=arrays(test)
    data_hash=hashlib.sha256((original/'features.jsonl').read_bytes()).hexdigest()
    source_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    plan=dict(development_cases=len(dev),development_conflicts=int(y.sum()),development_families=len(set(g)),
        outer_folds=5,inner_folds=3,final_selection_folds=5,candidates=CANDIDATES,
        selection='Pooled group-out-of-fold average precision; first candidate wins exact ties.',
        default_operating_point='precision',threshold_objectives={'balanced':'F1','precision':'F0.5'},
        test_policy='Original test results have already been viewed. Reuse is diagnostic only; never used for fitting, model selection or threshold selection.',
        feature_data_sha256=data_hash,trainer_sha256=source_hash,seed=20261102)
    if (OUT/'protocol.json').exists():assert json.loads((OUT/'protocol.json').read_text())==plan
    dump(OUT/'protocol.json',plan)
    outer=folds(y,g,5,20261102);pred=np.empty(len(y));decisions={name:np.empty(len(y),dtype=int) for name in ['balanced','precision']};fold_report=[]
    for i,(a,b) in enumerate(outer):
        checkpoint=OUT/'folds'/f'{i}.json'
        if checkpoint.exists():
            saved=json.loads(checkpoint.read_text());assert saved['trainer_sha256']==source_hash and saved['validation_cases']==[dev[j]['case_id'] for j in b]
        else:
            params,thresholds,selection=select(x[a],y[a],g[a],3,20261102+i,f'outer {i+1}/5')
            model=make_model(params).fit(x[a],y[a]);s=model.predict_proba(x[b])[:,1]
            saved=dict(fold=i,trainer_sha256=source_hash,parameters=params,thresholds=thresholds,selection=selection,
                training_families=sorted(set(g[a])),validation_families=sorted(set(g[b])),
                validation_cases=[dev[j]['case_id'] for j in b],scores=s.tolist(),
                metrics={name:metrics(y[b],s,t) for name,t in thresholds.items()})
            dump(checkpoint,saved)
        pred[b]=saved['scores']
        for name in decisions:decisions[name][b]=(pred[b]>=saved['thresholds'][name]).astype(int)
        fold_report.append({k:v for k,v in saved.items() if k not in ['scores','validation_cases']})
        print('Completed outer fold',i+1,flush=True)
    nested={name:decisions_metrics(y,pred,d) for name,d in decisions.items()}
    clean=np.array([r['features']['snapshot_conflict']==0 for r in dev])
    nested_clean={name:decisions_metrics(y[clean],pred[clean],d[clean]) for name,d in decisions.items()}
    params,thresholds,selection=select(x,y,g,5,20261112,'final development')
    model=make_model(params).fit(x,y)
    output=OUT/'model';output.mkdir(exist_ok=True)
    bundle=dict(model=model,feature_names=FEATURES,threshold=thresholds['precision'],thresholds=thresholds,
        default_operating_point='precision',version=VERSION,parameters=params,
        extractor_sha256=hashlib.sha256(Path(__file__).with_name('engine.py').read_bytes()).hexdigest())
    joblib.dump(bundle,output/'conflictradar.joblib')
    loaded=joblib.load(output/'conflictradar.joblib');assert np.array_equal(model.predict_proba(x[:25]),loaded['model'].predict_proba(x[:25]))
    dump(output/'schema.json',dict(features=FEATURES,version=VERSION,thresholds=thresholds,default_operating_point='precision',
        extractor_sha256=bundle['extractor_sha256'],trainer_sha256=source_hash,feature_data_sha256=data_hash,
        runtime=dict(python=platform.python_version(),sklearn=sklearn.__version__,numpy=np.__version__)))
    # Model and thresholds are frozen and exported before examining diagnostic test results.
    score=model.predict_proba(tx)[:,1];old=joblib.load(original/'model/conflictradar.joblib');oldscore=old['model'].predict_proba(tx)[:,1]
    diagnostic={'v1':metrics(ty,oldscore,old['threshold']),**{'v2_'+name:metrics(ty,score,t) for name,t in thresholds.items()},
        'file_line_overlap':metrics(ty,np.array([r['line_overlap_baseline'] for r in test])),
        'snapshot_trial_merge':metrics(ty,np.array([r['features']['snapshot_conflict'] for r in test]))}
    clean_test=np.array([r['features']['snapshot_conflict']==0 for r in test])
    diagnostic_clean={'v1':metrics(ty[clean_test],oldscore[clean_test],old['threshold']),
        **{'v2_'+name:metrics(ty[clean_test],score[clean_test],t) for name,t in thresholds.items()}}
    per_repo={repo:{'v1':metrics(ty[mask],oldscore[mask],old['threshold']),
        **{'v2_'+name:metrics(ty[mask],score[mask],t) for name,t in thresholds.items()}}
        for repo in sorted({r['repository'] for r in test})
        for mask in [np.array([r['repository']==repo for r in test])]}
    report=dict(status='research_candidate_not_promoted',protocol=plan,nested_development=nested,
        nested_currently_clean=nested_clean,outer_folds=fold_report,final_selection=selection,
        selected_parameters=params,thresholds=thresholds,reused_test_diagnostic=diagnostic,
        reused_test_currently_clean=diagnostic_clean,per_repository=per_repo,
        limitations=['No new repositories or labels were added; v1 data-volume shortfalls remain.',
            'Original test set has been viewed; diagnostic comparison is not fresh external validation.',
            'Risk scores remain uncalibrated.', 'Precision-focused threshold trades recall for fewer alerts.',
            '105 snapshot attempts in the original dataset were excluded due to Windows path-length errors; excluded examples were not silently treated as clean.'])
    dump(OUT/'evaluation.json',report)
    with (OUT/'nested_predictions.jsonl').open('w') as f:
        for i,r in enumerate(dev):f.write(json.dumps(dict(case_id=r['case_id'],family=r['family'],label=int(y[i]),score=float(pred[i]),decisions={k:int(v[i]) for k,v in decisions.items()}))+'\n')
    with (OUT/'test_predictions.jsonl').open('w') as f:
        for i,r in enumerate(test):f.write(json.dumps(dict(case_id=r['case_id'],repository=r['repository'],label=int(ty[i]),v1_score=float(oldscore[i]),v2_score=float(score[i])))+'\n')
    shutil.copy2(original/'model/example_request.json',output/'example_request.json')
    example=json.loads((original/'model/expected_example.json').read_text());vector=np.array([[example['features'][n] for n in FEATURES]])
    dump(output/'expected_example.json',dict(features=example['features'],score=float(model.predict_proba(vector)[0,1])))
    lines=['# ConflictRadar v2: stronger validation and configurable alert thresholds','',
        f"Development data: {len(dev):,} distinct 50% snapshots from {len(set(g))} repository families, including {int(y.sum()):,} conflicts. No original test case participates in development.",'',
        'Five outer folds evaluate the entire selection procedure. Each outer training set uses three inner folds to select model settings and thresholds. Final settings use five development folds. Whole repository families stay together at every level.','',
        '## Nested development evaluation','', '| Operating point | Precision | Recall | F1 | False positives | False negatives |','|---|---:|---:|---:|---:|---:|']
    for name,m in nested.items():
        c=m['conflict'];cm=m['confusion_matrix'];lines.append(f"| {name} | {c['precision']:.4f} | {c['recall']:.4f} | {c['f1']:.4f} | {cm[0][1]} | {cm[1][0]} |")
    lines+=['','## Reused test comparison (diagnostic only)','',plan['test_policy'],'',
        '| Approach | Precision | Recall | F1 | ROC-AUC | False positives | False negatives |','|---|---:|---:|---:|---:|---:|---:|']
    for name,m in diagnostic.items():
        c=m['conflict'];cm=m['confusion_matrix'];lines.append(f"| {name} | {c['precision']:.4f} | {c['recall']:.4f} | {c['f1']:.4f} | {c['roc_auc']:.4f} | {cm[0][1]} | {cm[1][0]} |")
    lines+=['','## Currently clean pairs (same reused test set)','',
        '| Approach | Precision | Recall | F1 |','|---|---:|---:|---:|']
    for name,m in diagnostic_clean.items():
        c=m['conflict'];lines.append(f"| {name} | {c['precision']:.4f} | {c['recall']:.4f} | {c['f1']:.4f} |")
    lines+=['','## Limits and usage','',*['- '+s for s in report['limitations']],'',
        'The default is the precision operating point; balanced remains available. The original v1 model and benchmark are preserved. No live alerts or promotion are enabled. See model/schema.json for thresholds, evaluation.json for fold and repository results, and data_validation.json for artifact checks.','',
        'Run: `python D:\\ConflictRadar-Corpus\\pipeline\\predict.py --model D:\\ConflictRadar-Corpus\\training\\run-v2\\model\\conflictradar.joblib --request D:\\ConflictRadar-Corpus\\training\\run-v2\\model\\example_request.json --operating-point precision`','',
        'References: [grouped folds](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html), [nested validation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html).','']
    (OUT/'BENCHMARK.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps(dict(nested=nested,diagnostic=diagnostic,thresholds=thresholds),indent=2),flush=True)

if __name__=='__main__':main()

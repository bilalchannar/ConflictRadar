"""Train on early snapshots; tune on validation repositories; evaluate test once."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import argparse,collections,hashlib,json,platform,sys,time
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR', str(Path(__file__).resolve().parents[1] / 'work' / 'matplotlib'))
import numpy as np
import sklearn,joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_fscore_support,roc_auc_score,average_precision_score,brier_score_loss,precision_recall_curve,confusion_matrix
from engine import ROOT,FEATURES,VERSION,dump

def metrics(y,score,threshold=.5):
    y=np.asarray(y,dtype=int);score=np.asarray(score,dtype=float);pred=(score>=threshold).astype(int)
    if len(y)==0:return dict(n=0)
    p,r,f,s=precision_recall_fscore_support(y,pred,labels=[0,1],zero_division=0)
    both=len(set(y))==2
    return dict(n=len(y),conflicts=int(sum(y)),threshold=float(threshold),
        clean=dict(precision=float(p[0]),recall=float(r[0]),f1=float(f[0]),support=int(s[0]),roc_auc=float(roc_auc_score(1-y,1-score)) if both else None),
        conflict=dict(precision=float(p[1]),recall=float(r[1]),f1=float(f[1]),support=int(s[1]),roc_auc=float(roc_auc_score(y,score)) if both else None),
        average_precision=float(average_precision_score(y,score)) if sum(y) else None,
        brier=float(brier_score_loss(y,score)),confusion_matrix=confusion_matrix(y,pred,labels=[0,1]).tolist())

def threshold_for(y,score):
    p,r,t=precision_recall_curve(y,score)
    f=2*p[:-1]*r[:-1]/np.maximum(1e-12,p[:-1]+r[:-1])
    idx=np.flatnonzero(np.isclose(f,f.max()))[-1]
    return float(t[idx])

def arrays(rows,names=FEATURES):
    return np.asarray([[r['features'][n] for n in names] for r in rows],dtype=float),np.asarray([r['label'] for r in rows],dtype=int)

def make_model(params):
    return HistGradientBoostingClassifier(max_iter=150,learning_rate=.06,early_stopping=False,
        min_samples_leaf=20,l2_regularization=1,random_state=20261031,**params)

def group_ci(rows,score,threshold):
    groups=np.array([r['family'] for r in rows]);unique=sorted(set(groups));y=np.array([r['label'] for r in rows]);rng=np.random.default_rng(20261031)
    values=[]
    for _ in range(200):
        idx=np.concatenate([np.where(groups==g)[0] for g in rng.choice(unique,len(unique),replace=True)])
        if len(set(y[idx]))<2:continue
        m=metrics(y[idx],score[idx],threshold)
        values.append([m['conflict']['f1'],m['conflict']['roc_auc'],m['average_precision']])
    if not values:return {}
    values=np.asarray(values)
    return dict(method='200 repository-family bootstrap resamples; exploratory with few families',valid_resamples=len(values),
        **{name:list(map(float,np.quantile(values[:,i],[.025,.975]))) for i,name in enumerate(['conflict_f1','roc_auc','average_precision'])})

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',default='run-v1');args=p.parse_args();run=ROOT/'training'/args.run
    if json.loads((run/'worker_errors.json').read_text()):raise RuntimeError('Mining has failed workers')
    mining=json.loads((run/'mining_summary.json').read_text());audit=json.loads((run/'split_audit.json').read_text())
    if mining['counts']['cases']!=audit['selected_cases']:raise RuntimeError('Incomplete mining')
    rows=[json.loads(s) for s in (run/'features.jsonl').read_text().splitlines()]
    seen=set();families=collections.defaultdict(set);case_splits=collections.defaultdict(set)
    for row in rows:
        key=(row['case_id'],row['snapshot_fraction'])
        if key in seen:raise RuntimeError('Duplicate snapshot')
        seen.add(key);families[row['family']].add(row['split']);case_splits[row['case_id']].add(row['split'])
        if row['snapshot_at']>=row['merge_at'] or row['snapshot_b']==row['source_final']:raise RuntimeError('Non-early observation')
        if not all(np.isfinite(row['features'][n]) for n in FEATURES):raise RuntimeError('Nonfinite/missing feature')
        if row['features']['snapshot_conflict']!=row['snapshot_replay']['label']:raise RuntimeError('Baseline mismatch')
    if any(len(v)>1 for v in list(families.values())+list(case_splits.values())):raise RuntimeError('Split leakage')
    main_rows={s:[r for r in rows if r['split']==s and r['snapshot_fraction']==.5] for s in ['train','validation','test']}
    for s,rr in main_rows.items():
        if len(set(r['label'] for r in rr))!=2:raise RuntimeError(s+' lacks both classes')
    train,val,test=[main_rows[s] for s in ['train','validation','test']]
    x,y=arrays(train);vx,vy=arrays(val)
    candidates=[];best=None
    for leaves in [7,15,31]:
        for weight in [None,'balanced']:
            params=dict(max_leaf_nodes=leaves,class_weight=weight);model=make_model(params);model.fit(x,y)
            pred=model.predict_proba(vx)[:,1];ap=float(average_precision_score(vy,pred))
            candidates.append(dict(parameters=params,validation_average_precision=ap))
            print('Candidate',params,'validation AP',round(ap,4),flush=True)
            if best is None or ap>best[0]:best=(ap,model,params,pred)
    _,model,params,vpred=best;threshold=threshold_for(vy,vpred)
    without=[n for n in FEATURES if n!='snapshot_conflict'];ax,ay=arrays(train,without);avx,_=arrays(val,without)
    ablation=make_model(params);ablation.fit(ax,ay);athreshold=threshold_for(vy,ablation.predict_proba(avx)[:,1])
    evaluation={};predictions=[]
    for fraction in [.25,.5,.75]:
        rr=[r for r in rows if r['split']=='test' and r['snapshot_fraction']==fraction]
        if not rr:continue
        tx,ty=arrays(rr);abx,_=arrays(rr,without)
        scores={'gradient_boosted':model.predict_proba(tx)[:,1],
            'without_trial_feature':ablation.predict_proba(abx)[:,1],
            'file_overlap':np.array([r['file_overlap_baseline'] for r in rr]),
            'file_line_overlap':np.array([r['line_overlap_baseline'] for r in rr]),
            'snapshot_trial_merge':np.array([r['features']['snapshot_conflict'] for r in rr])}
        thresholds={n:threshold if n=='gradient_boosted' else athreshold if n=='without_trial_feature' else .5 for n in scores}
        evaluation[str(fraction)]={n:metrics(ty,s,thresholds[n]) for n,s in scores.items()}
        clean_now=np.array([r['features']['snapshot_conflict']==0 for r in rr])
        evaluation[str(fraction)]['currently_clean_subset']={n:metrics(ty[clean_now],s[clean_now],thresholds[n]) for n,s in scores.items()}
        if fraction==.5:
            evaluation[str(fraction)]['bootstrap']={n:group_ci(rr,s,thresholds[n]) for n,s in scores.items() if n in ['gradient_boosted','file_line_overlap','snapshot_trial_merge']}
            evaluation[str(fraction)]['per_repository']={repo:{n:metrics(ty[[r['repository']==repo for r in rr]],s[[r['repository']==repo for r in rr]],thresholds[n]) for n,s in scores.items()}
                for repo in sorted(set(r['repository'] for r in rr))}
            calibration=[]
            ps=scores['gradient_boosted']
            for lo in np.linspace(0,.9,10):
                mask=(ps>=lo)&(ps<(lo+.1) if lo<.9 else ps<=1)
                if mask.any():calibration.append(dict(lower=float(lo),n=int(mask.sum()),mean_score=float(ps[mask].mean()),observed_conflict_rate=float(ty[mask].mean())))
            evaluation[str(fraction)]['calibration_bins']=calibration
        for i,r in enumerate(rr):predictions.append(dict(case_id=r['case_id'],repository=r['repository'],snapshot_fraction=fraction,label=r['label'],
            scores={n:float(s[i]) for n,s in scores.items()}))
    curves=[]
    ordered=sorted(train,key=lambda r:r['case_id'])
    for fraction in [.25,.5,1.0]:
        part=ordered[:max(20,int(len(ordered)*fraction))];cx,cy=arrays(part)
        if len(set(cy))<2:continue
        cm=model if fraction==1 else make_model(params).fit(cx,cy)
        cp=cm.predict_proba(vx)[:,1]
        curves.append(dict(training_cases=len(part),validation_average_precision=float(average_precision_score(vy,cp))))
    # Separate fixed-configuration temporal sanity check; never selects the final model.
    chronological=sorted(train,key=lambda r:r['merge_at'])
    boundary=chronological[int(.8*len(chronological))]['merge_at']
    past=[r for r in train if r['merge_at']<boundary]
    future=[r for r in train if r['snapshot_at']>=boundary]
    temporal={}
    if past and future and len(set(r['label'] for r in past))==2:
        assert max(r['merge_at'] for r in past)<min(r['snapshot_at'] for r in future)
        fixed_params=dict(max_leaf_nodes=7,class_weight=None)
        px,py=arrays(past);fx,fy=arrays(future);tm=make_model(fixed_params).fit(px,py)
        temporal=metrics(fy,tm.predict_proba(fx)[:,1],.5)
        temporal.update(training_cases=len(past),cutoff_epoch=boundary,parameters=fixed_params,
            note='Separate fixed-configuration temporal diagnostic within training repositories. All training merge outcomes precede every evaluation snapshot. Uses threshold 0.5 and no validation-selected settings; not used to select the final model.')
    output=run/'model';output.mkdir(exist_ok=True)
    bundle=dict(model=model,feature_names=FEATURES,threshold=threshold,version=VERSION,parameters=params,
        extractor_sha256=hashlib.sha256(Path(__file__).with_name('engine.py').read_bytes()).hexdigest())
    joblib.dump(bundle,output/'conflictradar.joblib')
    loaded=joblib.load(output/'conflictradar.joblib')
    if not np.allclose(loaded['model'].predict_proba(vx[:10]),model.predict_proba(vx[:10])):raise RuntimeError('Reload mismatch')
    report=dict(status='research_candidate_not_promoted',primary_snapshot_fraction=.5,
        dataset_counts={s:dict(cases=len(rr),conflicts=sum(r['label'] for r in rr),repositories=len(set(r['repository'] for r in rr))) for s,rr in main_rows.items()},
        model_selection=candidates,selected_parameters=params,selected_threshold=threshold,
        validation_metrics=metrics(vy,vpred,threshold),test_evaluation=evaluation,learning_curve=curves,
        temporal_development_check=temporal,feature_names=FEATURES,
        runtime=dict(python=platform.python_version(),sklearn=sklearn.__version__,numpy=np.__version__),
        checks=dict(family_disjoint=True,case_disjoint=True,no_future_features=True,model_reload_passed=True),
        adequacy=dict(usable_distinct_cases=len({r['case_id'] for r in rows}),
            usable_conflict_cases=len({r['case_id'] for r in rows if r['label']==1}),
            planning_target_usable_cases=50000,planning_target_conflict_cases=3000,
            note='Planning thresholds are not guarantees; primary evaluation uses one 50% snapshot per case.'))
    dump(run/'evaluation.json',report);dump(output/'schema.json',dict(features=FEATURES,threshold=threshold,version=VERSION,
        excludes=['repository identifiers','merge-time features','remaining lifetime','future conflict frequency'],
        runtime=report['runtime'],extractor_sha256=bundle['extractor_sha256'],
        trainer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),training_data_sha256=hashlib.sha256((run/'features.jsonl').read_bytes()).hexdigest()))
    with (run/'test_predictions.jsonl').open('w') as f:
        for row in predictions:f.write(json.dumps(row)+'\n')
    example=test[0]
    dump(output/'example_request.json',dict(repository_path=str(ROOT/'repositories'/(example['repository'].replace('/','__')+'.git')),
        branch_a=example['snapshot_a'],branch_b=example['snapshot_b'],observed_at=example['snapshot_at']))
    dump(output/'expected_example.json',dict(features=example['features'],score=float(model.predict_proba(arrays([example])[0])[0,1])))
    render_report(run,report,mining,audit)
    print(json.dumps(dict(model=str(output/'conflictradar.joblib'),counts=report['dataset_counts'],
        primary_test=evaluation['0.5']['gradient_boosted']),indent=2),flush=True)

def render_report(run,r,mining,audit):
    lines=['# ConflictRadar early-warning benchmark','',
        'Status: research candidate. This run does not deploy alerts, modify source branches, or establish production readiness.','',
        '## Data and protocol','',
        f"Replayed {mining['counts']['cases']:,} distinct parent pairs across 42 repositories. "
        f"Recorded {mining['counts'].get('conflicts',0):,} conflicts, {mining['counts'].get('clean',0):,} clean outcomes and {mining['counts'].get('unknown',0):,} unknown outcomes.",'',
        f"Eligible early snapshots cover {r['adequacy']['usable_distinct_cases']:,} distinct cases, including {r['adequacy']['usable_conflict_cases']:,} conflicting cases. Multiple snapshots are not counted as independent merges.",'',
        'Primary model training and model selection use 50% snapshots only. The frozen model is additionally evaluated at 25% and 75%. Different fractions have different eligible subsets. Lifecycle fractions determine retrospective observation times and are not predictor inputs.','',
        'Repositories and owner families are disjoint between training, validation and test. Shared commit ancestry was checked before freezing splits. Hyperparameters maximize validation average precision; the decision threshold maximizes validation conflict F1. Test results do not select models or thresholds.','',
        '| Partition | Cases at 50% | Conflicts | Repositories with eligible data |','|---|---:|---:|---:|']
    for s,c in r['dataset_counts'].items():lines.append(f"| {s} | {c['cases']:,} | {c['conflicts']:,} | {c['repositories']} |")
    lines += ['', '## Held-out results', '', '| Snapshot | Approach | Conflict precision | Recall | F1 | ROC-AUC | Average precision |','|---|---|---:|---:|---:|---:|---:|']
    def fmt(x):return 'undefined' if x is None else f'{x:.4f}'
    for fraction in ['0.25','0.5','0.75']:
        for name in ['gradient_boosted','without_trial_feature','file_overlap','file_line_overlap','snapshot_trial_merge']:
            m=r['test_evaluation'].get(fraction,{}).get(name)
            if not m or not m['n']:continue
            c=m['conflict'];lines.append(f"| {fraction} | {name} | {fmt(c['precision'])} | {fmt(c['recall'])} | {fmt(c['f1'])} | {fmt(c['roc_auc'])} | {fmt(m['average_precision'])} |")
    primary=r['test_evaluation']['0.5'];main=primary['gradient_boosted']
    lines+=['','## Primary snapshot metrics for both classes','',
        '| Approach | Class | Precision | Recall | F1 | ROC-AUC |','|---|---|---:|---:|---:|---:|']
    for name in ['gradient_boosted','file_overlap','file_line_overlap','snapshot_trial_merge']:
        for cls in ['clean','conflict']:
            c=primary[name][cls]
            lines.append(f"| {name} | {cls} | {fmt(c['precision'])} | {fmt(c['recall'])} | {fmt(c['f1'])} | {fmt(c['roc_auc'])} |")
    lines+=['','## Future conflicts among currently clean branch pairs','',
        'This subset contains only pairs that Git could merge cleanly at the observation cutoff. The label still describes the eventual parent-pair replay.','',
        '| Approach | Cases | Eventual conflicts | Conflict precision | Recall | F1 | ROC-AUC | Average precision |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name in ['gradient_boosted','without_trial_feature','file_overlap','file_line_overlap','snapshot_trial_merge']:
        m=primary['currently_clean_subset'][name]
        if not m['n']:continue
        c=m['conflict']
        lines.append(f"| {name} | {m['n']:,} | {m['conflicts']:,} | {fmt(c['precision'])} | {fmt(c['recall'])} | {fmt(c['f1'])} | {fmt(c['roc_auc'])} | {fmt(m['average_precision'])} |")
    lines+=['','The snapshot trial baseline predicts no conflicts in this subset by definition. A useful early-warning model must find future conflicts while controlling false alarms; the full confusion matrices are in evaluation.json.','']
    lines+=['','## Interpretation','',
        f"The initial planning checks are {r['adequacy']['usable_distinct_cases']:,} usable cases versus 50,000, and {r['adequacy']['usable_conflict_cases']:,} usable conflicting cases versus 3,000. These counts alone cannot establish training adequacy; inspect the currently-clean subset, validation learning curve and repository-level uncertainty.",'']
    for baseline in ['file_line_overlap','snapshot_trial_merge']:
        delta=main['conflict']['f1']-primary[baseline]['conflict']['f1']
        lines.append(f"At the primary snapshot, the model's conflict F1 is {abs(delta):.4f} {'higher' if delta>0 else 'lower' if delta<0 else 'equal'} than {baseline}. This comparison does not establish superiority on every metric or repository.")
    lines += ['', 'The currently-clean subset isolates genuinely future conflicts. It is essential to the early-warning objective because already-conflicting pairs can be detected exactly. Its results, both-class metrics, confusion matrices, per-repository results, Brier scores, calibration bins and clustered bootstrap intervals are in evaluation.json.','',
        '## Constraints and limitations','',
        '- Labels are modern Git replays of recorded parents, not independently verified historical developer outcomes. Unrelated histories and replay errors stay unknown. The SRS requirement for documented historical-outcome agreement still needs external evidence.',
        '- Only histories reachable from captured refs are observable. Squash/rebase workflows, pre-merge resolution and abandoned branches are underrepresented. Results do not establish performance on all live branch pairs.',
        '- Snapshots follow first-parent ancestry at a shared cutoff, based on the source-parent lifetime since a best common ancestor. The source must be earlier than its final tip, and both sides must still be divergent. Timestamp/ancestry anomalies and branches exceeding 2,000 unique commits are excluded and counted.',
        '- Feature diffs use pinned libgit2 with zero context and represent renames as delete/add. A best common ancestor is selected by libgit2 for features; native Git handles its full merge-base logic for labels. This is an explicit feature definition, not an exact reproduction of every published research feature.',
        '- The required five feature families are implemented. Prior-conflict frequency and merge-order proximity are omitted in v1 to avoid unsupported historical availability assumptions. Net diff churn and cumulative first-parent commit churn are separately named.',
        '- A single feature module serves mining and inference. No source project code, builds or hooks are executed. Training is CPU-only and local on D:. No cloud services or dedicated hardware were purchased.',
        '- Bulk Git history was acquired directly over HTTPS. GitHub REST provenance checks independently matched one pinned historical merge per repository across all 42 repositories; see api_provenance_summary.json and api_provenance/. This is API sampling and provenance enrichment, not complete API enumeration of every historical commit.',
        '- Scores are not separately probability-calibrated; inspect calibration results before treating them as reliable probabilities. The artifact remains a candidate and does not drive live alerts.',
        '- Small numbers of held-out repository families limit confidence intervals. A learning curve on validation data is a diagnostic, not proof that more data cannot help.','',
        '## Reproduce and use','',
        'Run pipeline/mine.py --output run-v1 --workers 3 to resume identical mining, then pipeline/train.py --run run-v1. Run pipeline/test_pipeline.py for synthetic correctness tests. Run pipeline/predict.py with --model and --request pointing at the model artifact and example_request.json.','',
        'Technical references: [Git merge-tree](https://git-scm.com/docs/git-merge-tree), [pygit2 diff](https://www.pygit2.org/diff.html), [scikit-learn gradient boosting](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html).','']
    (run/'BENCHMARK.md').write_text('\n'.join(lines),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(12,4),constrained_layout=True)
    names=['gradient_boosted','file_line_overlap','snapshot_trial_merge']
    axes[0].bar(['Model','File/line overlap','Snapshot trial'],[primary[n]['conflict']['f1'] for n in names],color=['#167d9a','#7f8c8d','#a4b0be'])
    axes[0].set(ylim=(0,1),ylabel='Conflict F1',title='Held-out repositories at the 50% snapshot')
    curve=r['learning_curve'];axes[1].plot([x['training_cases'] for x in curve],[x['validation_average_precision'] for x in curve],marker='o',color='#167d9a')
    axes[1].set(ylim=(0,1),xlabel='Training cases',ylabel='Validation average precision',title='Development learning curve')
    fig.savefig(run/'benchmark.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()






"""Resume-safe corpus mining: all candidate labels and 25/50/75% snapshots."""
import argparse,collections,concurrent.futures,hashlib,json,os,shutil,time,sys
from pathlib import Path
from engine import ROOT,VERSION,FEATURES,Extractor,replay,dump,pygit2

def readlines(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        for line in f:
            if line.strip():yield json.loads(line)

def prepare(out,limit):
    selection=json.loads((ROOT/'selection.json').read_text());names=sorted(x['repository'] for x in selection)
    parent={n:n for n in names}
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    owners={};commits={};shared=collections.Counter();cases=[]
    for entry in selection:
        name=entry['repository'];owner=name.split('/')[0]
        if owner in owners:union(name,owners[owner])
        owners[owner]=name
        index=ROOT/'indexes'/name.replace('/','__')
        for row in readlines(index/'commits.jsonl'):
            sha=row['commit']
            if sha in commits:
                union(name,commits[sha]);shared['|'.join(sorted([name,commits[sha]]))]+=1
            else:commits[sha]=name
        cases.extend(readlines(index/'merge_candidates.jsonl'))
    groups=collections.defaultdict(list)
    for n in names:groups[find(n)].append(n)
    proposed={r['repository']:r['provisional_split'] for r in selection};splits={}
    for family,members in groups.items():
        options={proposed[n] for n in members}
        split='test' if 'test' in options else 'validation' if 'validation' in options else 'train'
        for n in members:splits[n]=dict(split=split,family=family)
    seen=set();unique=collections.defaultdict(list);duplicates=0
    for c in sorted(cases,key=lambda c:(c['committed_at_epoch'],c['commit'],c['repository'])):
        key=hashlib.sha256(' '.join(sorted(c['parents'])).encode()).hexdigest()
        if key in seen:duplicates+=1;continue
        seen.add(key);c['case_id']=key;c.update(splits[c['repository']]);unique[c['repository']].append(c)
    tasks=[]
    for name in names:
        rows=unique[name]
        if limit:rows=sorted(rows,key=lambda x:x['case_id'])[:limit]
        rows=sorted(rows,key=lambda x:(x['committed_at_epoch'],x['commit']))
        tasks.append(dict(repository=name,cases=rows,out=str(out)))
    audit=dict(version=VERSION,repository_splits=splits,families=dict(groups),shared_commits=dict(shared),
        input_candidates=len(cases),deduplicated_candidates=sum(map(len,unique.values())),duplicates_removed=duplicates,
        selected_cases=sum(len(t['cases']) for t in tasks),limit_per_repository=limit,split_counts=dict(collections.Counter(x['split'] for x in splits.values())))
    dump(out/'split_audit.json',audit)
    return tasks

def worker(task):
    name=task['repository'];key=name.replace('/','__');out=Path(task['out']);folder=out/'chunks'/key
    folder.mkdir(parents=True,exist_ok=True)
    repo=ROOT/'repositories'/(key+'.git');scratch=ROOT/'work'/'replay-objects'/key
    graph={r['commit']:r for r in readlines(ROOT/'indexes'/key/'commits.jsonl')}
    extractor=Extractor(repo,graph)
    total=len(task['cases']);done=0;counter=collections.Counter();started=time.time()
    for offset in range(0,total,32):
        path=folder/f'{offset:07d}.json'
        batch=task['cases'][offset:offset+32]
        if path.exists():
            old=json.loads(path.read_text())
            if old['case_ids']!=[c['case_id'] for c in batch]:raise RuntimeError('checkpoint case mismatch')
            for r in old['outcomes']:counter['conflicts' if r['label']==1 else 'clean' if r['label']==0 else 'unknown']+=1
            counter['snapshots']+=len(old['snapshots']);done+=len(batch);continue
        if shutil.disk_usage(ROOT).free<5*1024**3:raise RuntimeError('Stopped with less than 5 GiB free on corpus drive')
        snapshots=[];excluded=[]
        for case in batch:
            for fraction in (.25,.5,.75):
                try:
                    features,meta=extractor.snapshot(case,fraction)
                    snapshots.append(dict(case_id=case['case_id'],repository=name,split=case['split'],family=case['family'],
                        merge_commit=case['commit'],features=features,**meta))
                except (ValueError,KeyError,pygit2.GitError) as e:
                    excluded.append(dict(case_id=case['case_id'],snapshot_fraction=fraction,reason=str(e)[:300]))
        pairs=[tuple(c['parents']) for c in batch]+[(s['snapshot_a'],s['snapshot_b']) for s in snapshots]
        labels=replay(repo,pairs,scratch)
        outcomes=[];lookup={}
        for c,result in zip(batch,labels[:len(batch)]):
            row=dict(case_id=c['case_id'],repository=name,split=c['split'],family=c['family'],
                merge_commit=c['commit'],parents=c['parents'],merge_at=c['committed_at_epoch'],
                label_source='git_merge_tree_parent_replay',**result)
            outcomes.append(row);lookup[c['case_id']]=row
            counter['conflicts' if row['label']==1 else 'clean' if row['label']==0 else 'unknown']+=1
        valid=[]
        for s,result in zip(snapshots,labels[len(batch):]):
            final=lookup[s['case_id']]
            if result['label'] is None or final['label'] is None:
                excluded.append(dict(case_id=s['case_id'],snapshot_fraction=s['snapshot_fraction'],reason='unknown_replay'));continue
            s['label']=final['label'];s['features']['snapshot_conflict']=result['label'];s['snapshot_replay']=result
            if set(s['features'])!=set(FEATURES):raise RuntimeError('feature schema mismatch')
            valid.append(s)
        counter['snapshots']+=len(valid)
        dump(path,dict(case_ids=[c['case_id'] for c in batch],outcomes=outcomes,snapshots=valid,excluded=excluded))
        done+=len(batch)
        dump(out/'progress'/f'{key}.json',dict(repository=name,completed=done,total=total,seconds=round(time.time()-started),**counter))
    summary=dict(repository=name,completed=done,total=total,seconds=round(time.time()-started),status='complete',**counter)
    dump(out/'progress'/f'{key}.json',summary)
    return summary

def assemble(out):
    counts=collections.Counter();reasons=collections.Counter();splits=collections.defaultdict(collections.Counter)
    with (out/'outcomes.jsonl').open('w',encoding='utf-8') as outcomes,(out/'features.jsonl').open('w',encoding='utf-8') as features:
        for path in sorted((out/'chunks').glob('*/*.json')):
            chunk=json.loads(path.read_text())
            for row in chunk['outcomes']:
                outcomes.write(json.dumps(row)+'\n');counts['cases']+=1
                counts['conflicts' if row['label']==1 else 'clean' if row['label']==0 else 'unknown']+=1
            for row in chunk['snapshots']:
                features.write(json.dumps(row)+'\n');counts['snapshots']+=1
                splits[row['split']][str(row['snapshot_fraction'])+'_rows']+=1
                splits[row['split']][str(row['snapshot_fraction'])+'_conflicts']+=row['label']
            reasons.update(r['reason'] for r in chunk['excluded'])
    report=dict(counts=counts,by_split=dict(splits),excluded_snapshot_reasons=reasons)
    dump(out/'mining_summary.json',report);print(json.dumps(report,indent=2),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='run-v1');p.add_argument('--limit',type=int,default=0);p.add_argument('--workers',type=int,default=3)
    args=p.parse_args();out=ROOT/'training'/args.output;out.mkdir(parents=True,exist_ok=True)
    source_hash=hashlib.sha256((Path(__file__).read_bytes()+Path(__file__).with_name('engine.py').read_bytes())).hexdigest()
    config=dict(version=VERSION,source_hash=source_hash,limit=args.limit,fractions=[.25,.5,.75],
        git_version=__import__('subprocess').check_output(['git','--version'],text=True).strip(),
        pygit2_version=pygit2.__version__,libgit2_version=pygit2.LIBGIT2_VERSION,features=FEATURES,
        strategy='Git ort, rename detection on, rename limit 1000; feature diffs represent renames as delete/add',
        label_meaning='Reconstructed Git conflict under recorded settings, not verified historical developer experience')
    if (out/'config.json').exists() and json.loads((out/'config.json').read_text())!=config:raise RuntimeError('Configuration changed: choose a new output run name')
    dump(out/'config.json',config)
    tasks=prepare(out,args.limit)
    print('Prepared',sum(len(t['cases']) for t in tasks),'deduplicated cases across',len(tasks),'repositories',flush=True)
    errors=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(worker,t):t['repository'] for t in tasks}
        for future in concurrent.futures.as_completed(futures):
            try:print(json.dumps(future.result()),flush=True)
            except Exception as e:errors.append(dict(repository=futures[future],error=repr(e)));print('FAILED',errors[-1],flush=True)
    dump(out/'worker_errors.json',errors)
    assemble(out)
    if errors:raise SystemExit(1)
if __name__=='__main__':main()

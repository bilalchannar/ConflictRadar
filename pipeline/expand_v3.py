"""Append-only v3 corpus expansion. Separate development and sealed fresh-evaluation stages."""
import argparse,concurrent.futures,hashlib,json,sys,urllib.request
from pathlib import Path
from engine import ROOT,dump
sys.path.insert(0,str(ROOT))
import collect
from mine import worker,assemble,readlines
BASE=ROOT/'expansion-v3'
GROUPS={
 'Python':['scikit-learn/scikit-learn','matplotlib/matplotlib','scipy/scipy'],
 'JavaScript-TypeScript':['nodejs/node','vitejs/vite','sveltejs/svelte'],
 'Go':['etcd-io/etcd','hashicorp/consul','gohugoio/hugo'],
 'Rust':['nushell/nushell','sharkdp/fd','uutils/coreutils'],
 'Java-JVM':['apache/commons-lang','netty/netty','checkstyle/checkstyle'],
 'Ruby':['discourse/discourse','sidekiq/sidekiq','fluent/fluentd']}

def plan():
    BASE.mkdir(exist_ok=True)
    entries=[dict(repository=n,language_group=lang,url='https://github.com/'+n+'.git',
        provisional_split='fresh_test' if i==2 else 'development') for lang,names in GROUPS.items() for i,n in enumerate(names)]
    specification=dict(repositories=entries,max_cases_per_repository=3000,sampling='Smallest SHA256 of unordered parent pair, independent of labels; chronological processing after sampling.',
        fresh_test_rule='Third listed repository per ecosystem; frozen before acquisition or labels. Never used in development.',
        primary_snapshot_fraction=.5,primary_operating_point='balanced',
        feature_contract='Unchanged engine.py; original v1/v2 artifacts remain usable.',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        engine_sha256=hashlib.sha256(Path(__file__).with_name('engine.py').read_bytes()).hexdigest(),
        miner_sha256=hashlib.sha256(Path(__file__).with_name('mine.py').read_bytes()).hexdigest())
    p=BASE/'protocol.json'
    if p.exists():assert json.loads(p.read_text())==specification,'Expansion protocol changed'
    else:dump(p,specification)
    old=json.loads((ROOT/'selection.json').read_text());oldowners={x['repository'].split('/')[0].lower() for x in old}
    assert all(e['repository'].split('/')[0].lower() not in oldowners for e in entries)
    assert len({e['repository'].split('/')[0].lower() for e in entries})==len(entries)
    return entries

def acquire(entries):
    results=[]
    for entry in entries:
        name=entry['repository'];p=BASE/'metadata'/(name.replace('/','__')+'.json')
        if p.exists():meta=json.loads(p.read_text())
        else:
            req=urllib.request.Request('https://api.github.com/repos/'+name,headers={'User-Agent':'ConflictRadar-Research-Corpus','Accept':'application/vnd.github+json'})
            with urllib.request.urlopen(req,timeout=60) as response:meta=json.load(response)
            dump(p,meta)
        assert not meta['private'] and not meta['fork'] and not meta.get('disabled',False),name
        assert meta['full_name'].lower()==name.lower(),name
        # GitHub license detection can be null; collector preserves available license texts.
    def one(e):
        status=ROOT/'indexes'/e['repository'].replace('/','__')/'status.json'
        if status.exists():
            saved=json.loads(status.read_text())
            if saved.get('status')=='ready':return saved
        return collect.collect(e)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        fs={pool.submit(one,e):e for e in entries}
        for f in concurrent.futures.as_completed(fs):
            r=f.result();results.append(r);dump(BASE/'manifest.json',dict(repositories=results))
            print(r['repository'],r['status'],r.get('two_parent_merge_candidates',r.get('error')),flush=True)
    assert all(r['status']=='ready' for r in results),'Acquisition failure; inspect manifest and resume'
    # Compare all captured ancestry, including every original repository.
    seen={};cross=[];old=json.loads((ROOT/'selection.json').read_text())
    for entry in old+entries:
        name=entry['repository'];new=entry in entries
        for row in readlines(ROOT/'indexes'/name.replace('/','__')/'commits.jsonl'):
            sha=row['commit']
            if sha in seen and new and seen[sha]!=name:cross.append(dict(repository=name,other=seen[sha],commit=sha))
            else:seen[sha]=name
    dump(BASE/'ancestry_audit.json',dict(passed=not cross,shared_examples=cross[:100],shared_count=len(cross),repositories_checked=len(old)+len(entries)))
    assert not cross,'New repository shares ancestry; stop before assigning data'

def mine_stage(entries,stage):
    assert json.loads((BASE/'ancestry_audit.json').read_text())['passed']
    if stage=='fresh':
        frozen=ROOT/'training/run-v3/frozen_model.json'
        assert frozen.exists(),'Fresh labels stay sealed until the model and thresholds are frozen'
        lock=json.loads(frozen.read_text());artifact=ROOT/'training/run-v3/model/conflictradar.joblib'
        assert hashlib.sha256(artifact.read_bytes()).hexdigest()==lock['model_sha256']
    split='development' if stage=='dev' else 'fresh_test';out=BASE/stage;out.mkdir(exist_ok=True)
    oldpairs={r['case_id'] for r in readlines(ROOT/'training/run-v1/outcomes.jsonl')};seen=set(oldpairs);tasks=[];counts={}
    for e in entries:
        if e['provisional_split']!=split:continue
        name=e['repository'];cases=[]
        for c in readlines(ROOT/'indexes'/name.replace('/','__')/'merge_candidates.jsonl'):
            key=hashlib.sha256(' '.join(sorted(c['parents'])).encode()).hexdigest()
            if key in seen:continue
            seen.add(key);c.update(case_id=key,split=split,family=name);cases.append(c)
        available=len(cases);cases=sorted(cases,key=lambda c:c['case_id'])[:3000]
        cases.sort(key=lambda c:(c['committed_at_epoch'],c['commit']))
        counts[name]=dict(available_distinct_cases=available,selected_cases=len(cases))
        tasks.append(dict(repository=name,cases=cases,out=str(out)))
    dump(out/'selection_audit.json',dict(repositories=counts,selected_cases=sum(len(t['cases']) for t in tasks),old_cases_excluded=True))
    errors=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        fs={pool.submit(worker,t):t['repository'] for t in tasks}
        for f in concurrent.futures.as_completed(fs):
            try:print(json.dumps(f.result()),flush=True)
            except Exception as exc:errors.append(dict(repository=fs[f],error=repr(exc)))
    dump(out/'worker_errors.json',errors);assemble(out)
    assert not errors,errors
    assert json.loads((out/'mining_summary.json').read_text())['counts']['cases']==sum(len(t['cases']) for t in tasks)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['collect','dev','fresh']);a=p.parse_args();entries=plan()
    if a.stage=='collect':acquire(entries)
    else:mine_stage(entries,a.stage)

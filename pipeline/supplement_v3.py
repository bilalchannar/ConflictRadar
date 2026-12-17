"""Two supplemental fresh families, registered from unlabeled acquisition yields."""
import argparse,hashlib,json,sys,urllib.request
from pathlib import Path
from engine import ROOT,dump
sys.path.insert(0,str(ROOT))
import collect
from mine import worker,assemble,readlines
EXP=ROOT/'expansion-v3';BASE=EXP/'supplement'
ENTRIES=[dict(repository='containerd/containerd',language_group='Go',url='https://github.com/containerd/containerd.git',provisional_split='fresh_test'),
    dict(repository='jenkinsci/jenkins',language_group='Java-JVM',url='https://github.com/jenkinsci/jenkins.git',provisional_split='fresh_test')]

def plan():
    BASE.mkdir(exist_ok=True)
    specification=dict(repositories=ENTRIES,max_cases_per_repository=3000,
        reason='Added before any v3 training or fresh labels because Hugo and Checkstyle acquisition yielded only 237 and 19 raw merge candidates. Original six fresh repositories remain included.',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    p=BASE/'protocol.json'
    if p.exists():assert json.loads(p.read_text())==specification
    else:
        assert not (ROOT/'training/run-v3/frozen_model.json').exists()
        assert not (EXP/'fresh/mining_summary.json').exists()
        dump(p,specification)

def acquire():
    results=[]
    for entry in ENTRIES:
        name=entry['repository'];key=name.replace('/','__');meta_path=BASE/'metadata'/(key+'.json')
        if meta_path.exists():meta=json.loads(meta_path.read_text())
        else:
            request=urllib.request.Request('https://api.github.com/repos/'+name,headers={'User-Agent':'ConflictRadar-Research-Corpus','Accept':'application/vnd.github+json'})
            with urllib.request.urlopen(request,timeout=60) as response:meta=json.load(response)
            dump(meta_path,meta)
        assert not meta['private'] and not meta['fork'] and meta['full_name'].lower()==name.lower()
        status=ROOT/'indexes'/key/'status.json';record=json.loads(status.read_text()) if status.exists() else {}
        if record.get('status')!='ready':record=collect.collect(entry)
        results.append(record);dump(BASE/'manifest.json',dict(repositories=results))
        print(name,record['status'],record.get('two_parent_merge_candidates',record.get('error')),flush=True)
    assert all(r['status']=='ready' for r in results)
    entries=json.loads((ROOT/'selection.json').read_text())+json.loads((EXP/'protocol.json').read_text())['repositories']+ENTRIES
    assert len({e['repository'].split('/')[0].lower() for e in ENTRIES})==len(ENTRIES)
    existing_owners={e['repository'].split('/')[0].lower() for e in entries[:-2]}
    assert not existing_owners&{e['repository'].split('/')[0].lower() for e in ENTRIES}
    seen={};cross=[]
    for e in entries:
        name=e['repository'];new=e in ENTRIES
        for r in readlines(ROOT/'indexes'/name.replace('/','__')/'commits.jsonl'):
            sha=r['commit']
            if new and sha in seen and seen[sha]!=name:cross.append(dict(repository=name,other=seen[sha],commit=sha))
            else:seen[sha]=name
    assert json.loads((EXP/'ancestry_audit.json').read_text())['passed']
    dump(BASE/'ancestry_audit.json',dict(passed=not cross,shared_count=len(cross),examples=cross[:100],repositories_checked=len(entries)))
    assert not cross

def mine():
    assert json.loads((BASE/'ancestry_audit.json').read_text())['passed']
    lock=json.loads((ROOT/'training/run-v3/frozen_model.json').read_text())
    assert hashlib.sha256((ROOT/'training/run-v3/model/conflictradar.joblib').read_bytes()).hexdigest()==lock['model_sha256']
    out=BASE/'fresh';out.mkdir(exist_ok=True);tasks=[];counts={}
    oldids={r['case_id'] for r in readlines(ROOT/'training/run-v1/outcomes.jsonl')};seen=set(oldids)
    for e in ENTRIES:
        name=e['repository'];cases=[]
        for r in readlines(ROOT/'indexes'/name.replace('/','__')/'merge_candidates.jsonl'):
            key=hashlib.sha256(' '.join(sorted(r['parents'])).encode()).hexdigest()
            if key in seen:continue
            seen.add(key);r.update(case_id=key,split='fresh_test',family=name);cases.append(r)
        available=len(cases);cases=sorted(cases,key=lambda r:r['case_id'])[:3000];cases.sort(key=lambda r:(r['committed_at_epoch'],r['commit']))
        counts[name]=dict(available_distinct_cases=available,selected_cases=len(cases))
        tasks.append(dict(repository=name,cases=cases,out=str(out)))
    dump(out/'selection_audit.json',dict(repositories=counts,selected_cases=sum(len(t['cases']) for t in tasks)))
    errors=[]
    for task in tasks:
        try:print(json.dumps(worker(task)),flush=True)
        except Exception as exc:errors.append(dict(repository=task['repository'],error=repr(exc)))
    dump(out/'worker_errors.json',errors);assemble(out);assert not errors

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['collect','fresh']);a=p.parse_args();plan()
    acquire() if a.stage=='collect' else mine()

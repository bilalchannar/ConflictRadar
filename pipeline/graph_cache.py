"""Build verified auxiliary commit-graph caches in replay scratch directories."""
import json,time
from engine import ROOT,run_git,dump
names=['rails/rails','spring-projects/spring-boot','sympy/sympy','tj/commander.js','tokio-rs/axum','tokio-rs/tokio','webpack/webpack']
results=[]
for name in names:
    key=name.replace('/','__');repo=ROOT/'repositories'/(key+'.git');scratch=ROOT/'work'/'replay-objects'/key
    before=run_git(repo,['show-ref']).stdout
    start=time.time()
    p=run_git(repo,['commit-graph','write','--reachable','--no-progress'],scratch=scratch)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace'))
    v=run_git(repo,['commit-graph','verify','--no-progress'],scratch=scratch)
    if v.returncode:raise RuntimeError(v.stderr.decode(errors='replace'))
    assert before==run_git(repo,['show-ref']).stdout
    row=dict(repository=name,seconds=round(time.time()-start,2),verified=True,refs_unchanged=True,
        path=str(scratch/'info'/'commit-graph'),exists=(scratch/'info'/'commit-graph').exists())
    results.append(row);print(json.dumps(row),flush=True)
dump(ROOT/'training'/'run-v1'/'commit_graph_cache.json',results)

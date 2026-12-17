import json
from engine import ROOT,run_git,dump
results=[]
for key in ['rails__rails','spring-projects__spring-boot','sympy__sympy']:
    chunks=sorted((ROOT/'training/run-v1/chunks'/key).glob('*.json'))
    rows=json.loads(chunks[-1].read_text())['outcomes']
    chosen=[]
    for label in (0,1):
        chosen.extend([r for r in rows if r['label']==label][:2])
    for r in chosen:
        args=['merge-tree','--write-tree','--no-messages',*r['parents']]
        repo=ROOT/'repositories'/(key+'.git');scratch=ROOT/'work/replay-objects'/key
        cached=run_git(repo,['-c','core.commitGraph=true',*args],scratch=scratch)
        uncached=run_git(repo,['-c','core.commitGraph=false',*args],scratch=scratch)
        assert cached.returncode==uncached.returncode==r['label']
        assert cached.stdout==uncached.stdout
        results.append(dict(case_id=r['case_id'],repository=r['repository'],label=r['label'],identical=True))
        print(r['repository'],r['label'],'identical',flush=True)
dump(ROOT/'training/run-v1/commit_graph_parity.json',results)

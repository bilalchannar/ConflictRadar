import json
from engine import ROOT
base=ROOT/'expansion-v3'
protocol=json.loads((base/'protocol.json').read_text());entries=protocol['repositories']+(json.loads((base/'supplement/protocol.json').read_text())['repositories'] if (base/'supplement/protocol.json').exists() else [])
ready=[];pending=[];failed=[]
for e in entries:
    p=ROOT/'indexes'/e['repository'].replace('/','__')/'status.json'
    s=json.loads(p.read_text()) if p.exists() else {}
    item=dict(repository=e['repository'],split=e['provisional_split'],status=s.get('status','queued'))
    if s.get('status')=='ready':ready.append(item)
    elif s.get('status')=='failed':failed.append(dict(**item,error=s.get('error')))
    else:pending.append(item)
summary=dict(acquired=len(ready),planned=len(entries),pending=pending,failed=failed,
    model_frozen=(ROOT/'training/run-v3/frozen_model.json').exists(),fresh_evaluated=(ROOT/'training/run-v3/fresh_evaluation.json').exists())
for stage in ['dev','fresh','supplement/fresh']:
    records=[json.loads(p.read_text()) for p in (base/stage/'progress').glob('*.json')]
    a=base/stage/'selection_audit.json';selection=json.loads(a.read_text()) if a.exists() else {}
    summary[stage]=dict(processed=sum(r['completed'] for r in records),total=selection.get('selected_cases'),
        repositories_complete=sum(r.get('status')=='complete' for r in records),mining_complete=(base/stage/'mining_summary.json').exists())
print(json.dumps(summary,indent=2))

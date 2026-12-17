"""Publish the v3 inventory and completion status after the independent audit."""
import json,hashlib
from datetime import datetime,timezone
from engine import ROOT,dump
run=ROOT/'training/run-v3';exp=ROOT/'expansion-v3'
audit=json.loads((run/'data_validation.json').read_text());assert audit['passed']
report=json.loads((run/'fresh_evaluation.json').read_text())
assert hashlib.sha256((run/'model/conflictradar.joblib').read_bytes()).hexdigest()==audit['model_sha256']
manifest=json.loads((exp/'manifest.json').read_text())['repositories']+json.loads((exp/'supplement/manifest.json').read_text())['repositories'];assert len(manifest)==20 and all(r['status']=='ready' for r in manifest)
original=json.loads((ROOT/'selection.json').read_text());protocol=json.loads((exp/'protocol.json').read_text())
dump(exp/'combined_selection.json',original+protocol['repositories']+json.loads((exp/'supplement/protocol.json').read_text())['repositories'])
old_manifest=json.loads((ROOT/'manifest.json').read_text())['repositories']
counts={}
for stage in ['dev','fresh','supplement/fresh']:
    counts[stage]=json.loads((exp/stage/'mining_summary.json').read_text())['counts']
old_summary=json.loads((ROOT/'training/run-v1/mining_summary.json').read_text())['counts']
case_ids=set();positive_ids=set()
for path in [ROOT/'training/run-v1/features.jsonl',exp/'dev/features.jsonl',exp/'fresh/features.jsonl',exp/'supplement/fresh/features.jsonl']:
    with path.open() as f:
        for line in f:
            r=json.loads(line);case_ids.add(r['case_id'])
            if r['label']==1:positive_ids.add(r['case_id'])
expanded=dict(repositories=62,new_repositories=20,commits=sum(r['commits'] for r in old_manifest+manifest),
    captured_merge_candidates=sum(r['two_parent_merge_candidates'] for r in old_manifest+manifest),
    replayed_distinct_parent_pairs=old_summary['cases']+sum(r['cases'] for r in counts.values()),
    usable_distinct_cases=len(case_ids),usable_conflict_cases=len(positive_ids),
    planning_target_cases=50000,planning_target_conflicts=3000,planning_case_target_met=len(case_ids)>=50000,
    planning_conflict_target_met=len(positive_ids)>=3000,
    note='Counts describe the observed corpus; planning targets are not model-quality guarantees.')
dump(exp/'summary.json',expanded)
summary=json.loads((ROOT/'summary.json').read_text());summary['updated_at']=datetime.now(timezone.utc).isoformat()
summary['expanded_corpus']=expanded
summary['latest_research_candidate']=dict(run='training/run-v3',status=report['status'],fresh_test_cases=report['cases'],
    fresh_test_repositories=report['repositories'],audit_passed=True,default_operating_point='balanced',promoted=False)
dump(ROOT/'summary.json',summary)
lines=['# V3 expansion inventory','', 'The original 42-repository manifest is preserved; these 20 entries extend it to 62 repositories.','',
    '| Repository | Ecosystem | Fixed role | Commits | Merge candidates |','|---|---|---|---:|---:|']
for r in sorted(manifest,key=lambda r:r['repository']):lines.append(f"| {r['repository']} | {r['language_group']} | {r['provisional_split']} | {r['commits']:,} | {r['two_parent_merge_candidates']:,} |")
lines+=['',f"Combined mined corpus: {len(case_ids):,} distinct usable early-snapshot cases, including {len(positive_ids):,} conflicting cases. Multiple snapshots are not counted as independent cases.",'',
    'The fresh evaluation is in ../training/run-v3/BENCHMARK.md. Sampling, exclusions and dataset adequacy limits remain explicit in protocol.json and summary.json.','']
(exp/'INVENTORY.md').write_text('\n'.join(lines),encoding='utf-8')
note='\n## V3 expansion and fresh evaluation\n\nThe corpus now includes 62 repositories. The original acquisition manifest and v1/v2 models remain preserved. See `expansion-v3/INVENTORY.md` and `expansion-v3/summary.json` for the additional histories and usable-case counts. The v3 model was frozen before conflict labels were generated for eight new evaluation families; results are in `training/run-v3/BENCHMARK.md`. The v3 default is balanced, with an optional precision threshold. Independent audit passed; the artifact remains an unpromoted research candidate.\n'
for p in [ROOT/'README.md',ROOT/'pipeline/README.md']:
    text=p.read_text(encoding='utf-8')
    if '## V3 expansion and fresh evaluation' not in text:p.write_text(text+note,encoding='utf-8')
print(json.dumps(expanded,indent=2))

"""Publish local run status only after mining, training and independent audit pass."""
import hashlib,json,shutil
from datetime import datetime,timezone
from pathlib import Path
from engine import ROOT,dump

def main():
    run=ROOT/'training'/'run-v1'
    audit=json.loads((run/'data_validation.json').read_text())
    evaluation=json.loads((run/'evaluation.json').read_text())
    mining=json.loads((run/'mining_summary.json').read_text())
    assert audit['passed'] and audit['outcomes']==mining['counts']['cases']
    model=run/'model'/'conflictradar.joblib'
    assert hashlib.sha256(model.read_bytes()).hexdigest()==audit['model_sha256']
    archive=run/'acquisition-status'
    archive.mkdir(exist_ok=True)
    for name in ['summary.json','README.md','INVENTORY.md']:
        if not (archive/name).exists():shutil.copy2(ROOT/name,archive/name)
    summary=json.loads((ROOT/'summary.json').read_text())
    summary.update(updated_at=datetime.now(timezone.utc).isoformat(),
        labeled_examples=mining['counts'].get('clean',0)+mining['counts'].get('conflicts',0),
        trained_model=True,model_status=evaluation['status'],offline_run='training/run-v1',
        feature_rows=audit['feature_rows'],usable_distinct_cases=evaluation['adequacy']['usable_distinct_cases'],
        primary_dataset_counts=evaluation['dataset_counts'],independent_audit_passed=True)
    dump(ROOT/'summary.json',summary)
    readme=(archive/'README.md').read_text(encoding='utf-8')
    readme=readme.replace('No model has been trained and no conflict labels have been inferred from merge messages.',
        'Offline replay, early-snapshot extraction, training and an independent audit are complete. Labels come from native Git replay, not merge messages. The exported model remains a research candidate.')
    readme=readme.replace('## Next stage','## Implemented offline protocol')
    readme=readme.replace('for future merge-conflict feature extraction','for merge-conflict feature extraction')
    status='\n## Offline run status\n\n'+f"Processed {mining['counts']['cases']:,} distinct parent pairs. Eligible snapshots cover {evaluation['adequacy']['usable_distinct_cases']:,} distinct cases. Primary train/validation/test counts and baseline comparisons are in [BENCHMARK.md](training/run-v1/BENCHMARK.md). See [pipeline documentation](pipeline/README.md) for feature definitions, limitations and inference commands.\n\nThe artifact is a research candidate; these results do not establish production readiness or verified historical developer outcomes.\n"
    (ROOT/'README.md').write_text(readme+status,encoding='utf-8')
    inventory=(archive/'INVENTORY.md').read_text(encoding='utf-8')
    inventory=inventory.replace('features, replay labels and model training remain pending.',
        'offline replay, feature extraction, model training and independent audit are complete. See training/run-v1/BENCHMARK.md; the model remains a research candidate.')
    (ROOT/'INVENTORY.md').write_text(inventory,encoding='utf-8')
    source=run/'source';source.mkdir(exist_ok=True)
    hashes={}
    for file in sorted((ROOT/'pipeline').iterdir()):
        if file.is_file() and file.suffix in ['.py','.json','.txt','.md']:
            shutil.copy2(file,source/file.name)
            hashes[file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
    dump(source/'sha256.json',hashes)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()

"""Rebuild the v5 candidate and repeat its published results in one go (about 3 minutes on a laptop CPU).

    python training_v5/reproduce.py            rebuild v5, compare it with the published candidate, score the sealed set
    python training_v5/reproduce.py --score    only score v3, v4 and v5 on the sealed set

Writes to training_v5/output/ and never touches the served model in model/. The frozen scripts train_v5.py and
evaluate_v5.py are used exactly as they were before the sealed test; this file only tells them where things are.
"""
import argparse, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path.insert(0, str(HERE))
import joblib, numpy as np
import evaluate_v5, train_v5

V4 = ROOT / 'model' / 'conflictradar.joblib'; CANDIDATE = HERE / 'candidate' / 'conflictradar_v5.joblib'; frozen_hash = train_v5.source_hash


def source_hash(name):                                   # engine_v5.py lives beside the candidate, not in the served pipeline
    if name != 'engine_v5.py': return frozen_hash(name)
    return hashlib.sha256((HERE / 'candidate' / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def same(a, b, where=''):
    """Largest difference between two result files; names and counts must match exactly."""
    if isinstance(a, dict): assert a.keys() == b.keys(), where; return max([same(a[k], b[k], where + '/' + k) for k in a] or [0.])
    if isinstance(a, list): assert len(a) == len(b), where; return max([same(x, y, where) for x, y in zip(a, b)] or [0.])
    if isinstance(a, (int, float)) and not isinstance(a, bool): return abs(a - b)
    assert a == b, where; return 0.


def main():
    p = argparse.ArgumentParser(); p.add_argument('--score', action='store_true'); a = p.parse_args(); model = CANDIDATE
    if not a.score:
        train_v5.source_hash = source_hash; sys.argv = ['train_v5.py', '--v4', str(V4), '--data', str(ROOT / 'data' / 'v5_development.npz')]; train_v5.main(); model = HERE / 'output' / 'conflictradar.joblib'
        new, old = joblib.load(model), joblib.load(CANDIDATE); print('same model as the published candidate:', new['model_id'] == old['model_id'], '| same thresholds:', new['thresholds'] == old['thresholds'])
    table = dict(np.load(ROOT / 'data' / 'v5_sealed.npz', allow_pickle=False)); v4 = joblib.load(V4); r = evaluate_v5.evaluate(table, v4, joblib.load(model))
    published = json.loads((ROOT / 'evaluation' / 'v5_sealed_evaluation.json').read_text(encoding='utf-8')); published.pop('files'); gap = same(r, published); print(f'largest difference from the published sealed results: {gap:.2g}', '(same)' if gap < 1e-9 else '(DIFFERENT)')
    m = table['snapshot_fraction'] == .5; X, y = table['X'][m], table['y'][m].astype(int); clean = X[:, list(table['feature_names']).index('snapshot_conflict')] == 0; v3 = joblib.load(ROOT / 'model' / 'v3' / 'conflictradar.joblib'); s3 = v3['model'].predict_proba(X[:, :25])[:, 1]
    for n, g in (('all', y >= 0), ('clean_today', clean)):
        d = evaluate_v5.describe(y[g], s3[g], v3['thresholds']); print(f"\n{n}: {int(g.sum())} pairs, {int(y[g].sum())} conflicts\n  v3   average precision {d['average_precision']:.4f}  ROC-AUC {d['roc_auc']:.4f}  F1 {d['balanced']['f1']:.4f}")
        for k in ('v4', 'v5'): q = r['scores'][n][k]; print(f"  {k}   average precision {q['average_precision']:.4f}  ROC-AUC {q['roc_auc']:.4f}  F1 {q['balanced']['f1']:.4f}")
        q = r['scores'][n]['v5_minus_v4']; print(f"  v5 minus v4: {q['difference']:+.4f}, 95% interval {q['low']:+.4f} to {q['high']:+.4f}")
    print('\nv5 replaces v4:', r['decision']['v5_replaces_v4'])
    if gap >= 1e-9: sys.exit(1)


if __name__ == '__main__': main()

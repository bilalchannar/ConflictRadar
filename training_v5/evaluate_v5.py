"""Score v4 and v5 side by side on the sealed v5 test set, exactly as registered in evaluation/protocol_v5.json.

    python training_v5/evaluate_v5.py                 reproduce the published numbers from data/v5_sealed.npz

Primary question (50% snapshots): is the average precision of v5 higher than that of v4 (a) on all pairs and (b) on pairs that
merge cleanly at prediction time? 95% intervals come from 2,000 resamples of whole repository owners. v5 replaces v4 only if both
intervals are above zero and F1 at the balanced setting is not lower on (a) or (b).
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '2')
import argparse, hashlib, json, sys
from pathlib import Path
import joblib, numpy as np
from sklearn.metrics import average_precision_score as AP, roc_auc_score as AUC

ROOT = Path(__file__).resolve().parents[1]
RESAMPLES = 2000


def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sigmoid(x): return 1 / (1 + np.exp(-x))
def trees(models, X): return np.mean([m.predict_proba(X)[:, 1] for m in models], 0)
def v4_score(b, X): return b['tree_weight'] * trees(b['trees'], X) + (1 - b['tree_weight']) * b['linear'].predict_proba(X)[:, 1]


def with_memory(repository, asked, finished, y, raw, last=50, prior=5., width=2., limit=2.5):
    """Repository memory as in live use: only merges of the same repository that were finished before the question."""
    out = raw.copy()
    for r in np.unique(repository):
        i = np.flatnonzero(repository == r); i = i[np.argsort(finished[i], kind='stable')]; p = np.clip(raw[i], 1e-4, 1 - 1e-4); l = logit(p); v = y[i]
        known = np.searchsorted(finished[i], asked[i], side='right')
        for k in range(len(i)):
            if known[k]:
                j = slice(max(0, known[k] - last), known[k]); w = np.exp(-np.abs(l[j] - l[k]) / width)
                out[i[k]] = sigmoid(l[k] + np.clip((w * (v[j] - p[j])).sum() / ((w * p[j] * (1 - p[j])).sum() + prior), -limit, limit))
    return out


def at_threshold(y, s, t):
    v = s >= t; tp = int((v & (y == 1)).sum()); fp = int((v & (y == 0)).sum()); fn = int((~v & (y == 1)).sum()); tn = int((~v & (y == 0)).sum()); P = tp / max(1, tp + fp); R = tp / max(1, tp + fn)
    return dict(threshold=float(t), precision=P, recall=R, f1=2 * P * R / max(1e-12, P + R), confusion_matrix=[[tn, fp], [fn, tp]])


def describe(y, s, thresholds):
    d = dict(n=int(len(y)), conflicts=int(y.sum())); two = 0 < y.sum() < len(y)
    d.update(average_precision=float(AP(y, s)) if two else None, roc_auc=float(AUC(y, s)) if two else None, brier=float(((s - y) ** 2).mean()), **{k: at_threshold(y, s, t) for k, t in thresholds.items()}); return d


def difference(y, a, b, owner, n=RESAMPLES, seed=0):
    """Average precision of b minus a with a 95% interval; whole owners are drawn with replacement."""
    where = {o: np.flatnonzero(owner == o) for o in np.unique(owner)}; names = sorted(where); r = np.random.default_rng(seed); d = []
    for _ in range(n):
        i = np.concatenate([where[names[k]] for k in r.integers(0, len(names), len(names))])
        if 0 < y[i].sum() < len(i): d.append(AP(y[i], b[i]) - AP(y[i], a[i]))
    lo, hi = np.quantile(d, [.025, .975]); return dict(difference=float(AP(y, b) - AP(y, a)), low=float(lo), high=float(hi), resamples=len(d))


def evaluate(table, v4, v5):
    m = table['snapshot_fraction'] == .5; T = {k: table[k][m] for k in ('X', 'Z', 'y', 'repository', 'owner', 'asked_at', 'finished_at')}; y = T['y'].astype(int)
    a = v4_score(v4, T['X']); names = list(table['context_feature_names']); Z = T['Z'][:, [names.index(n) for n in v5['context_feature_names']]]; raw = trees(v5['trees'], np.c_[T['X'], Z]); clone = Z.copy()
    clone[:, [i for i, n in enumerate(v5['context_feature_names']) if n.startswith(('fly_', 'trial_', 'wip_')) or 'fork' in n]] = np.nan; raw_clone = trees(v5['trees'], np.c_[T['X'], clone])
    memory = lambda s: with_memory(T['repository'], T['asked_at'], T['finished_at'], y, s); b, c = memory(raw), memory(raw_clone); clean = T['X'][:, list(table['feature_names']).index('snapshot_conflict')] == 0
    out = dict(pairs=int(len(y)), repositories=int(len(np.unique(T['repository']))), owners=int(len(np.unique(T['owner']))), scores={})
    for name, g in (('all', np.ones(len(y), bool)), ('clean_today', clean)):
        out['scores'][name] = dict(v4=describe(y[g], a[g], v4['thresholds']), v5=describe(y[g], b[g], v5['thresholds']), v5_without_memory=describe(y[g], raw[g], v5['thresholds']), v5_ordinary_clone=describe(y[g], c[g], v5['thresholds']),
                                   v5_minus_v4=difference(y[g], a[g], b[g], T['owner'][g]), v5_ordinary_clone_minus_v4=difference(y[g], a[g], c[g], T['owner'][g]))
    k, q = v5['calibration']; p = sigmoid(k * logit(b) + q); low, high = v5['risk_limits']
    out['risk_levels'] = {n: dict(share=float(z.mean()), conflict_rate=float(y[z].mean()) if z.any() else None, pairs=int(z.sum())) for n, z in (('low', p < low), ('uncertain', (p >= low) & (p < high)), ('high', p >= high))}
    out['per_repository'] = {str(r): dict(pairs=int(z.sum()), conflicts=int(y[z].sum()), clean_today=int((z & clean).sum()), v4_average_precision=float(AP(y[z], a[z])) if 0 < y[z].sum() < z.sum() else None, v5_average_precision=float(AP(y[z], b[z])) if 0 < y[z].sum() < z.sum() else None) for r in np.unique(T['repository']) for z in [T['repository'] == r]}
    s = out['scores']; checks = {f'average precision interval above zero ({n})': s[n]['v5_minus_v4']['low'] > 0 for n in s}; checks.update({f'F1 at the balanced setting not lower ({n})': s[n]['v5']['balanced']['f1'] >= s[n]['v4']['balanced']['f1'] for n in s})
    out['decision'] = dict(checks={k: bool(v) for k, v in checks.items()}, v5_replaces_v4=bool(all(checks.values()))); return out


def main():
    p = argparse.ArgumentParser(); p.add_argument('--table', default=str(ROOT / 'data' / 'v5_sealed.npz')); p.add_argument('--v4', required=False, default=str(ROOT / 'model' / 'v4' / 'conflictradar.joblib')); p.add_argument('--v5', default=str(ROOT / 'model' / 'conflictradar.joblib')); p.add_argument('--output'); a = p.parse_args()
    t = dict(np.load(a.table, allow_pickle=False)); r = evaluate(t, joblib.load(a.v4), joblib.load(a.v5)); r['files'] = {n: hashlib.sha256(Path(v).read_bytes()).hexdigest() for n, v in (('table', a.table), ('v4', a.v4), ('v5', a.v5))}
    if a.output: Path(a.output).write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8')
    for n, s in r['scores'].items():
        print(f"\n{n}: {s['v4']['n']} pairs, {s['v4']['conflicts']} conflicts")
        for m in ('v4', 'v5', 'v5_without_memory', 'v5_ordinary_clone'): q = s[m]; print(f"  {m:20s} AP {q['average_precision']:.4f}  AUC {q['roc_auc']:.4f}  | balanced P {q['balanced']['precision']:.3f} R {q['balanced']['recall']:.3f} F1 {q['balanced']['f1']:.4f}  | precision setting P {q['precision']['precision']:.3f} R {q['precision']['recall']:.3f}")
        for k in ('v5_minus_v4', 'v5_ordinary_clone_minus_v4'): d = s[k]; print(f"  {k}: {d['difference']:+.4f}  95% interval {d['low']:+.4f} to {d['high']:+.4f}")
    print('\nrisk levels', json.dumps(r['risk_levels'])); print('decision', json.dumps(r['decision'], indent=1))


if __name__ == '__main__': main()

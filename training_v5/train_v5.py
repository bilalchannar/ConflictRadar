"""Rebuild the v5 model from data/v5_development.npz.

    python training_v5/train_v5.py            cross-validation, thresholds and final fit (writes training_v5/output/, never model/)
    python training_v5/train_v5.py --fast     final fit only, with the published thresholds

What is learned: the average of four boosted-tree models on 130 v4 signals plus the v5 context signals. Which rows are learned
from and how much they weigh is written in SETTINGS below and was chosen in cross-validation on the development owners only.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1')
import argparse, collections, hashlib, json, sys, time
from pathlib import Path
import joblib, numpy as np
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score as AP, precision_recall_curve
from sklearn.model_selection import StratifiedGroupKFold

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path.insert(0, str(HERE))
from evaluate_v5 import logit, sigmoid, trees, with_memory

SETTINGS = json.loads((HERE / 'settings.json').read_text())
OPEN_WORK = ('fly_', 'trial_', 'wip_')


def open_work(name): return name.startswith(OPEN_WORK) or 'fork' in name


def load(path=ROOT / 'data' / 'v5_development.npz'):
    d = dict(np.load(path, allow_pickle=False)); keep = [i for i, n in enumerate(d['context_feature_names']) if not any(str(n).startswith(p) for p in SETTINGS['left_out'])]
    d['context'] = [str(d['context_feature_names'][i]) for i in keep]; d['M'] = np.c_[d['X'], d['Z'][:, keep]]; d['names'] = [str(n) for n in d['feature_names']] + d['context']; d['y'] = d['y'].astype(int)
    d['scored'] = (d['snapshot_fraction'] == .5) & (d['kind'] == 0); return d


def rows_and_weights(d, allowed):
    """Rows learned from and their weights: large owners count less per row; helper rows get the registered share."""
    half = d['snapshot_fraction'] == .5; pull = d['kind'] == 1; use = allowed & (d['scored'] | (~half & ~pull & (SETTINGS['weight_other_snapshots'] > 0)) | (half & pull & (SETTINGS['weight_pull_request_merges'] > 0)))
    n = collections.Counter(d['owner'][allowed & d['scored']]); w = np.array([max(1, n[o]) ** -.5 for o in d['owner']]); w[~half & ~pull] *= SETTINGS['weight_other_snapshots']; w[pull] *= SETTINGS['weight_pull_request_merges']; return use, w[use] / w[use].mean()


def fit(d, allowed, seed):
    use, w = rows_and_weights(d, allowed); X = d['M'][use]
    if SETTINGS['hide_open_work']:                      # some rows are learned as an ordinary clone shows them
        r = np.random.default_rng(seed).random(len(X)) < SETTINGS['hide_open_work']; X[np.ix_(r, [i for i, n in enumerate(d['names']) if open_work(n)])] = np.nan
    return HistGradientBoostingClassifier(**SETTINGS['trees'], early_stopping=False, random_state=seed).fit(X, d['y'][use], sample_weight=w)


def folds(d, seed, k=5):
    """Whole owners are held out together, so no repository is scored by a model that saw its owner."""
    i = np.flatnonzero(d['scored']); where = {}
    for j, (_, b) in enumerate(StratifiedGroupKFold(k, shuffle=True, random_state=seed).split(i, d['y'][i], d['owner'][i])):
        for o in set(d['owner'][i[b]]): where[o] = j
    return np.array([where.get(o, -1) for o in d['owner']])


def cross_validate(d, seeds=(1, 2), jobs=4):
    """Out-of-fold scores of the scored rows after the repository memory, averaged over the seeds."""
    F = {s: folds(d, s) for s in seeds}; m = d['scored']
    def job(s, k): te = m & (F[s] == k); return s, te, trees([fit(d, (F[s] != k) & (F[s] >= 0), s * 10 + j) for j in range(SETTINGS['cv_models'])], d['M'][te])
    P = {s: np.full(len(m), np.nan) for s in seeds}
    for s, te, p in Parallel(jobs)(delayed(job)(s, k) for s in seeds for k in range(5)): P[s][te] = p
    raw = np.mean([logit(p[m]) for p in P.values()], 0); raw = sigmoid(raw); return raw, with_memory(d['repository'][m], d['asked_at'][m], d['finished_at'][m], d['y'][m], raw)


def threshold(y, s, beta):
    p, r, t = precision_recall_curve(y, s); f = (1 + beta ** 2) * p[:-1] * r[:-1] / np.maximum(1e-12, beta ** 2 * p[:-1] + r[:-1]); return float(t[np.argmax(f)])


def risk_limits(y, p, low=.05, high=.75):
    """low: largest limit below which at most 5% of the pairs conflict. high: smallest limit above which at least 75% conflict."""
    o = np.argsort(p, kind='stable'); q, v = p[o], y[o].astype(float); n = np.arange(1, len(v) + 1); a = np.flatnonzero((np.cumsum(v) / n <= low) & (n >= 100)); b = np.flatnonzero((np.cumsum(v[::-1])[::-1] / n[::-1] >= high) & (n[::-1] >= 50))
    return [float(q[a[-1]]) if len(a) else 0., float(q[b[0]]) if len(b) else 1.]


def operating_settings(y, s):
    c = LogisticRegression(C=1e6).fit(logit(s)[:, None], y); k = [float(c.coef_[0, 0]), float(c.intercept_[0])]
    return dict(calibration=k, thresholds=dict(balanced=threshold(y, s, 1), precision=threshold(y, s, .5)), risk_limits=risk_limits(y, sigmoid(k[0] * logit(s) + k[1])))


def source_hash(name): return hashlib.sha256((ROOT / 'pipeline' / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def main():
    a = argparse.ArgumentParser(); a.add_argument('--fast', action='store_true'); a.add_argument('--jobs', type=int, default=4); a.add_argument('--v4', default=str(ROOT / 'model' / 'v4' / 'conflictradar.joblib')); a.add_argument('--data', default=str(ROOT / 'data' / 'v5_development.npz')); a = a.parse_args(); t0 = time.time(); out = HERE / 'output'; out.mkdir(exist_ok=True); d = load(a.data); y = d['y'][d['scored']]; report = {}
    if a.fast: chosen = json.loads((HERE / 'operating_settings.json').read_text())
    else:
        raw, s = cross_validate(d, jobs=a.jobs); clean = d['X'][d['scored'], [str(n) for n in d['feature_names']].index('snapshot_conflict')] == 0; chosen = operating_settings(y, s)
        report = dict(pairs=int(len(y)), conflicts=int(y.sum()), owners=int(len(set(d['owner'][d['scored']]))), average_precision=float(AP(y, s)), average_precision_clean_today=float(AP(y[clean], s[clean])), without_memory=float(AP(y, raw)), without_memory_clean_today=float(AP(y[clean], raw[clean])))
        (out / 'operating_settings.json').write_text(json.dumps(chosen, indent=1) + '\n'); (out / 'cross_validation.json').write_text(json.dumps(report, indent=1) + '\n'); np.savez(out / 'cross_validation_scores.npz', score=s, raw=raw, y=y, clean=clean, owner=d['owner'][d['scored']], repository=d['repository'][d['scored']]); print('cross-validation', json.dumps(report))
    every = np.ones(len(d['y']), bool); models = Parallel(a.jobs)(delayed(fit)(d, every, j) for j in range(4)); v4 = joblib.load(a.v4); n4 = len(v4['base_feature_names']); probe = trees(models, d['M'][d['scored']][:500])
    bundle = dict(kind='v5', version='5.0.0', model_id=hashlib.sha256(probe.round(9).tobytes()).hexdigest()[:16], base_feature_names=d['names'][:n4], extended_feature_names=d['names'][n4:len(d['feature_names'])], extended_feature_version=v4['extended_feature_version'], context_feature_names=d['context'], context_feature_version='5.0.0',
                  trees=models, threshold=chosen['thresholds']['balanced'], default_operating_point='balanced', **chosen, typical=np.nanmedian(d['M'][d['scored']], 0), fallback=v4, extractor_hashes={n: source_hash(n) for n in ('engine.py', 'engine_v4.py', 'engine_v5.py')}, settings=SETTINGS)
    joblib.dump(bundle, out / 'conflictradar.joblib', compress=3); print('settings', json.dumps(chosen)); print('model', bundle['model_id'], f'{time.time() - t0:.0f}s')


if __name__ == '__main__': main()

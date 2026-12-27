"""Everything predict.py needs for a v5 bundle: context of the repository, repository memory, risk level and reasons."""
import os, time
import numpy as np
from engine import ROOT, FEATURES, replay
from engine_v4 import RichExtractor
from engine_v5 import FILE_WINDOW, Question
from repository_context import NotReady, Store, learn, logit, open_history, read_files, remember, shift
from reasons import explain

READ_SECONDS = 20.      # reading the repository; afterwards v4 answers and the next question continues
LEARN_SECONDS = 12.     # scoring finished merges; what is missing is scored by later questions


def sigmoid(x): return 1 / (1 + np.exp(-x))
def trees(bundle, M): return np.mean([m.predict_proba(M)[:, 1] for m in bundle['trees']], axis=0)
def budget(name, default):
    try: return max(0., float(os.environ.get(name, default)))
    except ValueError: return default


def level(bundle, p):
    """Risk level from the calibrated probability. 'uncertain' is the middle zone where the model is wrong too often to decide."""
    low, high = bundle['risk_limits']
    return ('low', 'likely_clean') if p < low else ('high', 'likely_conflict') if p >= high else ('medium', 'uncertain')


class Asker:
    """Answers questions about one repository with one v5 bundle."""

    def __init__(self, bundle, path, extractor, git_history, scratch, store_folder=None):
        self.bundle, self.path, self.x, self.g, self.scratch = bundle, path, extractor, git_history, scratch
        self.store = Store(store_folder or ROOT / 'work' / 'repository-context', path); self.names = bundle['base_feature_names'] + bundle['extended_feature_names'] + bundle['context_feature_names']

    def vector(self, base, rich, context): f = {**base, **rich, **context}; return np.array([[f[n] for n in self.names]], float), f

    def half_way(self, h, m):
        """A finished merge as it looked at half of the source branch's life, scored without correction; with its real outcome."""
        a, b = (h.sha[p] for p in h.parents[m]); y = replay(self.path, [(a, b)], self.scratch)[0]['label']
        if y is None: return None
        try:
            base, meta = self.x.snapshot(dict(parents=[a, b], committed_at_epoch=h.ct[m]), .5); t = meta['snapshot_at']; r = replay(self.path, [(meta['snapshot_a'], meta['snapshot_b'])], self.scratch)[0]
            if r['label'] is None: return None
            base['snapshot_conflict'] = r['label']; rich = RichExtractor(self.x, self.g).rich(meta['snapshot_a'], meta['snapshot_b'], t, base, meta, r)
        except (ValueError, KeyError): return None                # the source side had no earlier state, or history is unusual
        read_files(h, h.window(t - FILE_WINDOW, t), self.store, h.deadline); h._file_index()
        context = Question(h, h.ix[meta['snapshot_a']], h.ix[meta['snapshot_b']], t).features()
        if h.cut_short: raise NotReady('own history of an earlier merge')
        return float(trees(self.bundle, self.vector(base, rich, context)[0])[0]), int(y)

    def ask(self, a, b, t, base, rich, meta, snapshot):
        """Raises NotReady when the repository cannot be read within the budget."""
        start = time.time(); bundle = self.bundle; h = None
        try:
            h = open_history(self.path, a, b, t, self.store, start + budget('CONFLICTRADAR_READ_SECONDS', READ_SECONDS)); q = Question(h, h.ix[a], h.ix[b], t); context = q.features()
            if h.cut_short: raise NotReady('earlier merges still to check')
            v, f = self.vector(base, rich, context)
            raw = float(trees(bundle, v)[0]); h.deadline = time.time() + budget('CONFLICTRADAR_LEARN_SECONDS', LEARN_SECONDS); saved = q.past, q.collides
            past, left = learn(h, q.landed, t, self.store, bundle['model_id'], lambda m: self.half_way(h, m), h.deadline)
            if left: past = []                                    # an unfinished memory would make the answer depend on timing
            d = shift(raw, past)
        finally:
            if h is not None: remember(h, self.store)
            self.store.save()
        q.past, q.collides = saved; score = float(sigmoid(logit(raw) + d)) if past else raw; k, c = bundle['calibration']; p = float(sigmoid(k * logit(score) + c)); risk, decision = level(bundle, p)
        memory = dict(merges_used=len(past), merges_waiting=left, complete=not left, shift=round(d, 4), score_before=raw)
        return dict(score=score, calibrated=p, context={n: None if np.isnan(context[n]) else float(context[n]) for n in bundle['context_feature_names']},
                    details=dict(risk_level=risk, decision=decision, open_work_known=bool(q.open_known), repository_memory=memory, seconds=round(time.time() - start, 2),
                                 reasons=explain(lambda M: trees(bundle, M), v, self.names, bundle['typical'], f, q, snapshot.get('conflicted_paths') or [], meta['shared_paths'], memory)))

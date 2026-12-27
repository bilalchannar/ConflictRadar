"""Live side of v5: a small on-disk store, a time budget and the repository memory.

Store     what was read once is kept in work/repository-context. Everything is addressed by commit hashes, so it cannot
          become stale; deleting the folder is always safe and only makes the next question slower.
Budget    reading a repository for the first time can be slow. When the time is used up, the caller answers with v4 and
          the next question continues from what is already stored.
Memory    the newest finished merges of the same repository are scored as they looked half-way through and compared with
          what really happened. The difference shifts the score of the new question. Only merges that were finished
          before the question are used.
"""
import bisect, hashlib, os, pickle, time
from pathlib import Path
import numpy as np
from engine_v5 import FILE_WINDOW, History, Question, VERSION

LAST, PRIOR, WIDTH, LIMIT = 50, 5., 2., 2.5      # merges remembered, pull towards zero, similarity of scores, largest shift


class NotReady(RuntimeError):
    """The time budget ended before the repository was read. The work done so far is kept in the store."""


class Store:
    def __init__(self, folder, repository):
        key = hashlib.sha256(str(Path(repository).resolve()).lower().encode()).hexdigest()[:24]
        self.path = Path(folder) / (key + '.pkl'); self.data = dict(version=VERSION, files={}, trials={}, scored={})
        try:
            d = pickle.loads(self.path.read_bytes())
            if d.get('version') == VERSION and all(isinstance(d.get(k), dict) for k in ('files', 'trials', 'scored')): self.data = d
        except Exception: pass                                   # missing or damaged: start again, never trust a broken file

    def save(self):
        """Losing the store costs time, never an answer, so a full disk or a locked file is not an error."""
        tmp = self.path.with_suffix('.%d.tmp' % os.getpid())
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True); tmp.write_bytes(pickle.dumps(self.data, 5))
            for _ in range(5):
                try: os.replace(tmp, self.path); return True
                except PermissionError: time.sleep(.1)
        except OSError: pass
        try: tmp.unlink(missing_ok=True)
        except OSError: pass
        return False


def read_files(h, commits, store, deadline, batch=400):
    known = store.data['files']; need = []
    for i in commits:
        if h.files[i] is None:
            f = known.get(h.sha[i])
            if f is not None: h.files[i] = [h._path(p) for p in f]
            else: need.append(i)
    for k in range(0, len(need), batch):
        if time.time() > deadline: raise NotReady(f'{len(need) - k} commits still to read')
        part = need[k:k + batch]; h.load_files(part)
        for i in part: known[h.sha[i]] = [h.paths[q] for q in h.files[i]]


def open_history(path, a, b, t, store, deadline):
    h = History(path, extra=[a, b])
    read_files(h, list(reversed(h.window(t - FILE_WINDOW, t))), store, deadline)
    for (x, y), r in store.data['trials'].items():
        if x in h.ix and y in h.ix: h.trials[h.ix[x], h.ix[y]] = None if r is None else frozenset(h._path(p) for p in r)
    h._file_index(); h.deadline = deadline; return h


def remember(h, store):
    for (x, y), r in h.trials.items(): store.data['trials'][h.sha[x], h.sha[y]] = None if r is None else [h.paths[q] for q in r]


def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))


def shift(score, past):
    """Correction in log-odds from (score, outcome) of this repository's finished merges; similar scores count most."""
    if not past: return 0.
    p = np.clip(np.array([s for s, _ in past], float), 1e-4, 1 - 1e-4); y = np.array([o for _, o in past], float)
    w = np.exp(-np.abs(logit(p) - logit(score)) / WIDTH)
    return float(np.clip((w * (y - p)).sum() / ((w * p * (1 - p)).sum() + PRIOR), -LIMIT, LIMIT))


def half_way(h, m):
    """The two branch tips of a finished merge at half of the source branch's life, or None when there was no such state."""
    a, b = h.parents[m]; z = h.base(a, b)
    if z is None or z in (a, b): return None
    start, end = h.ct[z], h.ct[b]
    if end <= start or max(h.newest[a], h.newest[b]) > h.ct[m]: return None
    t = int(start + .5 * (end - start)); tips = []
    if t >= h.ct[m]: return None
    for x in (a, b):
        while h.newest[x] > t:
            if not h.parents[x]: return None
            x = h.parents[x][0]
        tips.append(x)
    if tips[1] == b: return None
    z = h.base(*tips); return None if z is None or z in tips else (*tips, t)


def finished(h, landed, t, last=LAST, scan=4000):
    """Newest finished merges among the ancestors of the two branches that can be looked at half-way, newest first."""
    j = bisect.bisect_right(h.merge_ct, t); out = []
    for m in reversed(h.merges[max(0, j - scan):j]):
        if m in landed and half_way(h, m): out.append(m)
        if len(out) == last: break
    return out


def learn(h, landed, t, store, model, score, deadline):
    """score(merge, history) -> (score, outcome) or None when the merge cannot be used. Returns (usable pairs, merges left for later)."""
    scored = store.data['scored'].setdefault(model, {}); todo = finished(h, landed, t); left = 0; use = []
    for m in todo:
        k = h.sha[m]
        if k not in scored:
            if time.time() > deadline: left += 1; continue
            try: scored[k] = score(m)
            except NotReady: left += 1; continue
        if scored[k] is not None: use.append(scored[k])
    return use, left

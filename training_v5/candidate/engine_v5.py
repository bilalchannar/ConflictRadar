"""ConflictRadar v5 context features.

v4 looks at the two branches. v5 also looks at what surrounds them:
  own history      how earlier merges of this repository went: same pair of lines, same people, same files, same age
  roles            is a side a busy main line or a small feature branch? read from the commit graph, never from names
  open work        does either side already collide with other open branches or pull requests? (trial merges in memory)
  file groups      how active and how conflict-prone are the files changed by one side only, and by both

Rules that keep the answer honest:
  * only commits dated at or before the prediction time t are used, in every count, ordering and limit;
  * own history, roles and file activity use only ancestors of the two branches, so an ordinary clone and a clone that also
    holds pull-request branches give the same values;
  * open-work signals need the pull-request branches (refs/pull/*/head); without them they are missing (NaN), not zero.
No code of the analysed repository is executed.
"""
import bisect, collections, math, os, re, subprocess, time
import numpy as np
import pygit2

VERSION = '5.0.0'
DAY = 86400
OPEN_WINDOW = 90 * DAY        # open work older than this is ignored
FILE_WINDOW = OPEN_WINDOW     # commits whose file lists are read
PAST_MERGES = 600             # newest diverged merges used as own history
TRIAL_TIPS = 4                # open branches tried per side
BIG_COMMIT = 300              # commits touching more files say nothing about a single file
REFS = ['--branches', '--tags', '--remotes', '--glob=refs/pull/*/head']
NONE = '0' * 40


def _git(path, args, data=None, timeout=600):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
    p = subprocess.run(['git', '-C', str(path), *args], input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=timeout)
    if p.returncode: raise RuntimeError('git: ' + p.stderr.decode('utf-8', 'replace').strip()[:300])
    return p.stdout


class History:
    """Commit graph of a repository. File lists and trial merges are filled in only when a question needs them."""

    def __init__(self, path, graph=None, extra=(), delay=0):
        """graph: a prebuilt index (training); otherwise it is read from git. delay: hide the last seconds of other people's work (leak test)."""
        self.path, self.repo, self.delay = str(path), pygit2.Repository(str(path)), delay
        g = graph or self._read(extra)
        self.sha, self.parents, self.ct, self.author, self.pulls = g['sha'], g['parents'], [int(x) for x in g['ct']], [int(x) for x in g['author']], g['pr']
        self.ix = g.get('ix') or {h: i for i, h in enumerate(self.sha)}
        self.paths = list(g.get('paths', [])); self.pid = {p: i for i, p in enumerate(self.paths)}; self.folder = {}
        self.files = [None] * len(self.sha)
        for i, f in enumerate(g.get('files', [])):
            if f is not None: self.files[i] = f[0].tolist()
        n = len(self.sha)
        # git log --topo-order lists children first, so walking backwards sees every parent before its children
        self.newest = self.ct[:]
        for i in range(n - 1, -1, -1):
            for p in self.parents[i]:
                if self.newest[p] > self.newest[i]: self.newest[i] = self.newest[p]
        self.children = [[] for _ in range(n)]
        for i, ps in enumerate(self.parents):
            for p in ps: self.children[p].append(i)
        self.order = sorted(range(n), key=lambda i: (self.ct[i], self.sha[i])); self.order_ct = [self.ct[i] for i in self.order]
        self.same_work = [(a << 34) ^ int(t) for a, t in zip(self.author, g['at'])]           # a rebased copy keeps author and author date
        number = re.compile(r'(?:^Merge pull request #|\(#)(\d+)')
        self.lands = [int(m.group(1)) if (m := number.search(s)) else 0 for s in g['subject']]  # pull request number named by a landing commit
        self.pull_of = [0] * n
        for head, k in sorted(self.pulls.items(), key=lambda q: q[1]):
            c = head
            for _ in range(200):
                if self.pull_of[c]: break
                self.pull_of[c] = k
                if len(self.parents[c]) != 1: break
                c = self.parents[c][0]
        dates = [self.ct[i] for i, _ in sorted(self.pulls.items(), key=lambda q: q[1])[:10]]
        self.open_since = int(np.median(dates)) + 90 * DAY if len(dates) >= 10 else None       # from when open work is fully recorded
        self.by_author = collections.defaultdict(list)
        for i in self.order: self.by_author[self.author[i]].append(i)
        self.author_ct = {}
        self.merges = [i for i in self.order if len(self.parents[i]) == 2]; self.merge_ct = [self.ct[i] for i in self.merges]
        self.by_file = None; self.loaded = None; self.outcomes = {}; self.trials = {}; self.deadline = None; self.cut_short = False
        if graph is not None: self._file_index()

    # ---------------------------------------------------------------- reading
    def _read(self, extra):
        raw = _git(self.path, ['log', '-z', '--topo-order', *REFS, *extra, '--format=%H%x02%P%x02%ct%x02%at%x02%ae%x02%s']).decode('utf-8', 'replace')
        g = dict(sha=[], ct=[], at=[], author=[], subject=[]); par = []; people = {}
        for line in raw.split('\0'):
            if not line: continue
            h, p, c, a, e, s = line.split('\x02', 5)
            g['sha'].append(h); par.append(p.split()); g['ct'].append(int(c)); g['at'].append(int(a)); g['author'].append(people.setdefault(e.strip().lower(), len(people))); g['subject'].append(s[:160])
        g['ix'] = {h: i for i, h in enumerate(g['sha'])}; g['parents'] = [[g['ix'][q] for q in p if q in g['ix']] for p in par]; g['pr'] = {}
        for line in _git(self.path, ['for-each-ref', '--format=%(objectname) %(refname)', 'refs/pull/']).decode().splitlines():
            h, r = line.split()
            if r.endswith('/head') and h in g['ix']: g['pr'][g['ix'][h]] = int(r.split('/')[2])
        return g

    def _path(self, p):
        i = self.pid.get(p)
        if i is None: i = self.pid[p] = len(self.paths); self.paths.append(p)
        return i

    def load_files(self, commits):
        """File lists of the given commits (merge commits have none)."""
        need = [i for i in commits if self.files[i] is None and len(self.parents[i]) < 2]
        if need:
            raw = _git(self.path, ['log', '--no-walk=unsorted', '--stdin', '--no-renames', '--name-only', '-z', '--format=%x01%x02%H%x02'], ('\n'.join(self.sha[i] for i in need) + '\n').encode())
            for block in raw.split(b'\x01\x02')[1:]:
                h, rest = block.split(b'\x02', 1)
                self.files[self.ix[h.decode()]] = [self._path(p.decode('utf-8', 'surrogateescape')) for p in (q.lstrip(b'\n') for q in rest.split(b'\0')) if p]
        for i in commits:
            if self.files[i] is None: self.files[i] = []

    def prepare(self, t):
        """Live use: read the file lists of all commits that a question at time t can look at."""
        self.load_files([i for i in self.window(t - FILE_WINDOW, t)]); self._file_index()

    def _file_index(self):
        self.by_file = collections.defaultdict(list)
        for i in self.order:
            f = self.files[i]
            if f and len(f) <= BIG_COMMIT:
                for q in f: self.by_file[q].append(i)
        self.file_ct = {q: [self.ct[i] for i in l] for q, l in self.by_file.items()}

    # ---------------------------------------------------------------- walking
    def window(self, lo, hi): return self.order[bisect.bisect_right(self.order_ct, lo):bisect.bisect_right(self.order_ct, hi)]

    def touching(self, q, lo, hi):
        l = self.file_ct.get(q)
        return self.by_file[q][bisect.bisect_right(l, lo):bisect.bisect_right(l, hi)] if l else []

    def touches(self, q, lo, hi):
        l = self.file_ct.get(q); return bisect.bisect_right(l, hi) - bisect.bisect_right(l, lo) if l else 0

    def base(self, a, b):
        o = self.repo.merge_base(pygit2.Oid(hex=self.sha[a]), pygit2.Oid(hex=self.sha[b])); return None if o is None else self.ix[str(o)]

    def ancestors(self, tips, since):
        seen = set(tips); stack = list(tips)
        while stack:
            for p in self.parents[stack.pop()]:
                if p not in seen and self.newest[p] >= since: seen.add(p); stack.append(p)
        return seen

    def first_line(self, i, n, since=0):
        out = []
        while len(out) < n and self.ct[i] >= since:
            out.append(i)
            if not self.parents[i]: break
            i = self.parents[i][0]
        return out

    def side(self, tip, base, limit=2000):
        w = self.repo.walk(pygit2.Oid(hex=self.sha[tip]), pygit2.enums.SortMode.NONE); w.hide(pygit2.Oid(hex=self.sha[base])); out = []
        for c in w:
            out.append(self.ix[str(c.id)])
            if len(out) >= limit: break
        return out

    def changed(self, z, a):
        d = self.repo.diff(self.repo[self.sha[z]].tree, self.repo[self.sha[a]].tree, flags=pygit2.enums.DiffOption.INCLUDE_TYPECHANGE)
        return {self._path(e.old_file.path or e.new_file.path): (e.old_file, e.new_file) for e in d.deltas}

    def dir(self, q):
        d = self.folder.get(q)
        if d is None: d = self.folder[q] = self.paths[q].rpartition('/')[0]
        return d

    # ---------------------------------------------------------------- merges done in memory
    def trial(self, x, y):
        """Files that conflict when x and y are merged in memory; None when it cannot be tried."""
        k = (x, y)
        if k not in self.trials:
            try:
                c = self.repo.merge_commits(self.repo[self.sha[x]], self.repo[self.sha[y]]).conflicts
                self.trials[k] = frozenset() if c is None else frozenset(self._path(next(s for s in e if s is not None).path) for e in c)
            except Exception: self.trials[k] = None
        return self.trials[k]

    def outcome(self, m):
        """(conflict, hours open, files) of a finished merge, or None when the sides had not diverged."""
        if m not in self.outcomes:
            a, b = self.parents[m]; z = self.base(a, b); r = None
            if z is not None and z not in (a, b):
                f = self.trial(a, b)
                if f is not None: r = (int(bool(f)), max(0., (self.ct[m] - self.ct[z]) / 3600), sorted(f))
            self.outcomes[m] = r
        return self.outcomes[m]

    def past(self, landed, t, n=PAST_MERGES, scan=4000):
        """Newest diverged merges among the given commits, newest first. Sets cut_short when the time budget ended first."""
        out = []; j = bisect.bisect_right(self.merge_ct, t)
        for m in reversed(self.merges[max(0, j - 20 * scan):j]):
            if m not in landed: continue
            scan -= 1
            if m not in self.outcomes and self.deadline and time.time() > self.deadline: self.cut_short = True; break
            if self.outcome(m) is not None: out.append(m)
            if len(out) >= n or scan <= 0: break
        return out


class Question:
    """One question: will source b conflict with target a when merged, seen from time t? Shared pieces are computed once."""

    def __init__(self, h, a, b, t, base=None, trials=True):
        """trials=False skips everything about other open branches (the answer an ordinary clone gives)."""
        self.h, self.a, self.b, self.t = h, a, b, t
        self.z = z = h.base(a, b) if base is None else base
        if z is None: raise ValueError('unrelated_histories')
        self.age = (t - h.ct[z]) / DAY
        self.A, self.B = h.changed(z, a), h.changed(z, b)
        self.side_a, self.side_b = h.side(a, z), h.side(b, z)
        h.load_files(self.side_a); h.load_files(self.side_b)
        self.near = h.ancestors([a, b], t - OPEN_WINDOW)
        self.landed = h.ancestors([a, b], t - 5 * 365 * DAY)
        self.open_known = trials and h.open_since is not None and t >= h.open_since

    def features(self):
        f = {}
        self._open(f); self._lines(f); self._trials(f); self._own(f); self._roles(f); self._groups(f)
        if not self.open_known:
            for k in f:
                if k.startswith(('fly_', 'trial_', 'wip_')) or 'fork' in k: f[k] = math.nan
        return f

    # ---------------------------------------------------------------- other open work
    def _open(self, f):
        h, t = self.h, self.t; seen = {h.same_work[i] for i in self.near}; landed = {h.lands[i] for i in self.near} - {0}; recent = t - 14 * DAY
        self.is_open = lambda i: i not in self.near and h.same_work[i] not in seen and not (h.pull_of[i] and h.pull_of[i] in landed)
        fly = [i for i in h.window(t - OPEN_WINDOW, t - h.delay) if len(h.parents[i]) < 2 and self.is_open(i)]
        f['fly_n90'] = len(fly); f['fly_n14'] = sum(h.ct[i] > recent for i in fly); f['fly_authors14'] = len({h.author[i] for i in fly if h.ct[i] > recent})
        self.w90, self.w14, self.last_open = collections.defaultdict(set), collections.defaultdict(set), {}
        for i in fly:
            if not h.files[i] or len(h.files[i]) > BIG_COMMIT: continue
            w = h.pull_of[i] or -h.author[i] - 1; new = h.ct[i] > recent
            for q in h.files[i]:
                self.w90[q].add(w); self.last_open[q] = max(self.last_open.get(q, 0), h.ct[i])
                if new: self.w14[q].add(w)
        for s, X in (('b', self.B), ('a', self.A)):
            for n, W in (('90', self.w90), ('14', self.w14)):
                hit = [q for q in X if q in W]; f[f'fly_{s}_files{n}'] = len(hit); f[f'fly_{s}_share{n}'] = len(hit) / max(1, len(X))
                f[f'fly_{s}_max{n}'] = max((len(W[q]) for q in hit), default=0); f[f'fly_{s}_work{n}'] = len(set().union(*(W[q] for q in hit))) if hit else 0
            f[f'fly_{s}_days'] = min(((t - self.last_open[q]) / DAY for q in X if q in self.last_open), default=120)

    def _tips(self, X, days=30):
        """Tips of open branches that edit files in X: most shared files first, then the most recent."""
        h, t = self.h, self.t; lo = t - days * DAY; S = collections.defaultdict(set); memo = {}; end = t - h.delay
        def leaf(i):
            for _ in range(500):
                n = [c for c in h.children[i] if h.newest[c] <= end]
                if not n: return i
                i = max(n, key=lambda c: (h.ct[c], h.sha[c]))
            return i
        rank = sorted(X, key=lambda q: (h.touches(q, t - 90 * DAY, t), h.paths[q]))[:200]
        for q in rank:
            for i in h.touching(q, lo, end)[-40:]:
                if not self.is_open(i): continue
                if i not in memo: memo[i] = leaf(i)
                S[memo[i]].add(q)
        S = {l: v for l, v in S.items() if l not in self.near}
        return sorted(S, key=lambda l: (-len(S[l]), -h.ct[l], h.sha[l]))[:TRIAL_TIPS], len(S)

    def _trials(self, f):
        h, t = self.h, self.t; pace = collections.Counter(h.author[j] for j in h.window(t - 90 * DAY, t)); self.trial_hits = {}; self.collides = []
        for s, x, X in (('b', self.b, self.B), ('a', self.a, self.A)):
            tips, n = self._tips(X) if self.open_known else ([], 0); done = [(l, r) for l in tips if (r := h.trial(x, l)) is not None]; bad = [l for l, r in done if r]
            f[f'trial_{s}_n'] = n; f[f'trial_{s}_tested'] = len(done); f[f'trial_{s}_conflicts'] = len(bad); f[f'trial_{s}_share'] = len(bad) / len(done) if done else 0
            f[f'trial_{s}_days'] = min(((t - h.ct[l]) / DAY for l in bad), default=60); f[f'trial_{s}_landing'] = max((pace[h.author[l]] for l in bad), default=0)
            f[f'trial_{s}_files'] = max((len(r) for _, r in done), default=0)
            self.trial_hits[s] = collections.Counter(q for _, r in done for q in r); self.collides += [(s, l, r) for l, r in done if r]

    # ---------------------------------------------------------------- activity of the files, by who changed them
    def _groups(self, f):
        """Files changed by a only, by b only and by both: landed commits of the last 90 days, expected further commits
        (as many days again as the pair is old), earlier conflicts and commits of each side."""
        h, t = self.h, self.t; count, ca, cb = collections.Counter(), collections.Counter(), collections.Counter()
        for i in self.near:
            if t - 90 * DAY < h.ct[i] <= t and h.files[i] and len(h.files[i]) <= BIG_COMMIT: count.update(h.files[i])
        for i in self.side_a: ca.update(h.files[i] or ())
        for i in self.side_b: cb.update(h.files[i] or ())
        A, B = self.A.keys(), self.B.keys()
        for g, X in (('a', A - B), ('b', B - A), ('ab', A & B)):
            for n, v in (('t90', [count[q] for q in X]), ('hot', [self.hot[q] for q in X if q in self.hot]), ('hotdir', [self.hot_dir[h.dir(q)] for q in X]), ('commits_a', [ca[q] for q in X]), ('commits_b', [cb[q] for q in X])):
                f[f'group_{g}_{n}_sum'] = float(sum(v)); f[f'group_{g}_{n}_max'] = float(max(v, default=0))
            f[f'group_{g}_expected_sum'] = f[f'group_{g}_t90_sum'] / 90 * self.age; f[f'group_{g}_expected_max'] = f[f'group_{g}_t90_max'] / 90 * self.age

    # ---------------------------------------------------------------- the two lines and their past meetings
    def _lines(self, f):
        h, t = self.h, self.t; fa, fb = h.first_line(self.a, 400), h.first_line(self.b, 400)
        for n, l in (('a', fa), ('b', fb)):
            q = l[:50]; f[f'line_{n}_merge_share'] = sum(len(h.parents[i]) > 1 for i in q) / len(q); f[f'line_{n}_authors'] = len({h.author[i] for i in q}); f[f'line_{n}_days50'] = (t - h.ct[q[-1]]) / DAY
        def met(X, Y): y = set(Y); return [i for i in X if len(h.parents[i]) == 2 and h.parents[i][1] in y]
        for n, l in (('ab', met(fa, fb)), ('ba', met(fb, fa))):
            d = [(h.ct[i] - h.ct[j]) / 3600 for i, j in zip(l, l[1:])]; f[f'met_{n}'] = len(l); f[f'met_{n}_since'] = (t - h.ct[l[0]]) / 3600 if l else 1e5
            f[f'met_{n}_gap'] = float(np.median(d)) if d else 1e5; f[f'met_{n}_phase'] = f[f'met_{n}_since'] / max(1, f[f'met_{n}_gap']) if d else -1

    # ---------------------------------------------------------------- this repository's own past
    def _own(self, f):
        h, t = self.h, self.t; past = self.past = h.past(self.landed, t); O = h.outcomes; hours = self.age * 24
        def rate(w, k, p0): return (sum(x * O[m][0] for m, x in w) + k * p0) / (sum(x for _, x in w) + k)
        fade = lambda m, d: .5 ** ((t - h.ct[m]) / DAY / d)
        base = f['own_rate'] = rate([(m, 1) for m in past[:400]], 10, .12); f['own_n'] = len(past[:400]); f['own_rate_recent'] = rate([(m, fade(m, 60)) for m in past[:400]], 5, base)
        la = math.log1p(hours); f['own_rate_age'] = rate([(m, math.exp(-((math.log1p(O[m][1]) - la - .5) / .9) ** 2) * fade(m, 365)) for m in past[:400]], 4, base)
        who = {h.author[i] for i in self.side_b}; mine = [m for m in past if h.author[h.parents[m][1]] in who][:60]
        f['people_n'] = len(mine); f['people_rate'] = rate([(m, 1) for m in mine], 5, base)
        fa, fb = h.first_line(self.a, 1500), h.first_line(self.b, 1500); sa, sb = set(fa), set(fb)
        for n, line, other in (('ab', fa, sb), ('ba', fb, sa)):
            l = []
            for m in line:
                if len(h.parents[m]) == 2 and h.parents[m][1] in other and h.outcome(m) is not None:
                    l.append(m)
                    if len(l) == 12: break
            f[f'pair_{n}_n'] = len(l); f[f'pair_{n}_rate'] = rate([(m, .8 ** i) for i, m in enumerate(l)], 2, base); f[f'pair_{n}_last'] = O[l[0]][0] if l else -1
            f[f'pair_{n}_hours'] = float(np.median([O[m][1] for m in l])) if l else -1; f[f'pair_{n}_age_ratio'] = hours / max(1, f[f'pair_{n}_hours']) if l else -1
        self.hot, self.hot_dir, self.hot_n = collections.Counter(), collections.Counter(), collections.Counter()
        for m in past:
            if O[m][0]:
                w = fade(m, 270)
                for q in O[m][2][:200]: self.hot[q] += w; self.hot_n[q] += 1; self.hot_dir[h.dir(q)] += w / len(O[m][2])
        for n, X in (('b', self.B), ('a', self.A)):
            v = [self.hot[q] for q in X if q in self.hot]; f[f'hotfile_{n}_sum'] = sum(v); f[f'hotfile_{n}_max'] = max(v, default=0); f[f'hotfile_{n}_n'] = len(v)
            f[f'hotdir_{n}_sum'] = sum(self.hot_dir[d] for d in {h.dir(q) for q in X} if d in self.hot_dir)
        f['hotfile_new_side_max'] = max((self.hot[q] for q in self.A if q in self.hot and q not in self.B), default=0); f['hot_total'] = sum(self.hot.values())
        # merges made inside work that is still open (main taken into a pull request, for example)
        j = bisect.bisect_right(h.merge_ct, t - h.delay); wip = []
        if self.open_known:
            for m in reversed(h.merges[max(0, j - 400):j]):
                if m not in self.landed and (m in h.outcomes or not h.deadline or time.time() < h.deadline) and h.outcome(m) is not None: wip.append(m)
                if len(wip) == 60 or h.ct[m] < t - 180 * DAY: break
        f['wip_n'] = len(wip); f['wip_rate'] = rate([(m, 1) for m in wip], 8, .3)

    # ---------------------------------------------------------------- role of each side
    def _roles(self, f):
        h, t = self.h, self.t; L = {'a': h.first_line(self.a, 600, t - 120 * DAY), 'b': h.first_line(self.b, 600, t - 120 * DAY)}
        for n, l in L.items():
            S = set(l); fork = fork30 = 0; own = collections.Counter(h.author[i] for i in l)
            for i in l:
                for c in h.children[i]:
                    if c not in S and h.ct[c] <= t - h.delay and h.parents[c][0] == i: fork += 1; fork30 += h.ct[c] > t - 30 * DAY
            f[f'role_{n}_forks'] = fork; f[f'role_{n}_forks30'] = fork30; f[f'role_{n}_merges120'] = sum(len(h.parents[i]) > 1 for i in l); f[f'role_{n}_commits120'] = len(l); f[f'role_{n}_people120'] = len(own)
            f[f'role_{n}_landed120'] = sum(h.lands[i] > 0 for i in l); f[f'role_{n}_top_author'] = max(own.values(), default=0) / max(1, len(l)); f[f'role_{n}_pace7'] = sum(h.ct[i] > t - 7 * DAY for i in l)
            m = next((i for i in l if len(h.parents[i]) > 1), None); f[f'role_{n}_since_merge'] = (t - h.ct[m]) / 3600 if m is not None else 5000
            f[f'landings_{n}_14d'] = sum(h.ct[i] > t - 14 * DAY and (len(h.parents[i]) > 1 or h.lands[i] > 0) for i in l); f[f'tip_{n}_is_merge'] = int(len(h.parents[self.a if n == 'a' else self.b]) > 1)
            q = h.first_line(self.a if n == 'a' else self.b, 3000, h.ct[self.z] - DAY); f[f'base_on_{n}'] = int(self.z in q); f[f'steps_{n}'] = q.index(self.z) if self.z in q else -1
        f['fork_ratio'] = math.log1p(f['role_b_forks']) - math.log1p(f['role_a_forks']); f['people_ratio'] = math.log1p(f['role_b_people120']) - math.log1p(f['role_a_people120'])

"""ConflictRadar v4 feature extraction.

Adds repository-history, hunk-proximity, file-kind and branch-shape signals to the
25 v1 features produced by engine.py (which stays byte-for-byte unchanged).

Every signal is computed only from commits reachable from the two observed branch
tips and committed no later than the observation time, so nothing about the future
of either branch can leak in. Mining and live inference run this same module; they
differ only in where commit statistics come from (a prebuilt index or git itself).
No code from the analysed repository is executed.
"""
import math, re, subprocess
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from engine import Extractor, FEATURES as BASE_FEATURES, replay, run_git, pygit2, ranges_overlap

FEATURE_VERSION = '4.0.0'
DAY = 86400
HISTORY_DAYS = 365
MAX_HISTORY_COMMITS = 2000      # newest target commits inspected for file activity
MAX_PRIOR_MERGES = 200          # newest target merges replayed for conflict history
MAX_SIZED_FILES = 300
MAX_SCORED_FILES = 120         # source-branch files given their own file-level risk
MAX_HOT_FILES = 40

# ---------------------------------------------------------------- file kinds
LOCKS = {'package-lock.json','yarn.lock','pnpm-lock.yaml','gemfile.lock','cargo.lock','go.sum','composer.lock',
         'poetry.lock','pipfile.lock','npm-shrinkwrap.json','modules.txt','uv.lock'}
MANIFESTS = {'package.json','gemfile','cargo.toml','go.mod','composer.json','setup.py','setup.cfg','pyproject.toml',
             'pom.xml','build.gradle','build.gradle.kts','gradle.properties','requirements.txt','bower.json','tox.ini'}
CODE = {'.py','.js','.jsx','.ts','.tsx','.mjs','.cjs','.go','.rs','.java','.kt','.scala','.groovy','.rb','.erb','.c','.cc',
        '.cpp','.cxx','.h','.hpp','.hh','.php','.svelte','.vue','.pyx','.pxd','.sh','.s','.m','.swift','.cs','.coffee','.hbs'}
KINDS = ['changelog','lock','manifest','generated','test','doc','config','code','other']

def kind(path):
    p = path.lower(); name = PurePosixPath(p).name; suffix = PurePosixPath(p).suffix
    if re.match(r'(changelog|changes|history|news|release|releasenotes|authors|contributors)', name): return 'changelog'
    if '/changes/' in '/'+p or '/changelog' in '/'+p or 'whats_new' in p or 'whatsnew' in p: return 'changelog'
    if name in LOCKS: return 'lock'
    if name in MANIFESTS or suffix == '.gemspec' or name in ('version','version.rb','version.py','version.go','_version.py'): return 'manifest'
    if re.search(r'(^|/)(vendor|dist|node_modules|third_party|deps|generated)/', p) or '.min.' in name or name.endswith(('.pb.go','.snap')): return 'generated'
    if re.search(r'(^|/)(tests?|specs?|__tests__|testing|fixtures)(/|$)', p) or re.search(r'(_test|_spec|\.test|\.spec|test)\.[a-z]+$', name) or name.startswith('test_'): return 'test'
    if suffix in ('.md','.rst','.txt','.adoc','.html') or re.search(r'(^|/)docs?/', p): return 'doc'
    if suffix in ('.yml','.yaml','.json','.toml','.ini','.cfg','.xml','.properties','.conf','.gradle') or name.startswith('.'): return 'config'
    if suffix in CODE: return 'code'
    return 'other'

# ------------------------------------------------------------ commit history
class GitHistory:
    """Commit statistics read straight from git. Used for live inference."""
    def __init__(self, path, extractor, scratch):
        self.path, self.x, self.scratch = str(path), extractor, scratch
        self.commit_cache, self.merge_cache, self.tips, self.merge_tips = {}, {}, {}, {}
    def _git(self, args, data=None):
        p = run_git(self.path, args, data)
        if p.returncode: raise RuntimeError(p.stderr.decode('utf-8','replace')[:500])
        return p.stdout
    def ancestors(self, tip, since):
        if tip not in self.tips:
            self.tips[tip] = self._git(['rev-list','--no-merges','--max-count='+str(MAX_HISTORY_COMMITS),tip]).decode().split()
        return [s for s in self.tips[tip] if self.x.node(s)['committed_at_epoch'] >= since]
    def merges(self, tip):
        if tip not in self.merge_tips: self.merge_tips[tip] = self._merges(tip)
        return self.merge_tips[tip]
    def _merges(self, tip):
        return self._git(['rev-list','--min-parents=2','--max-parents=2','--max-count='+str(MAX_PRIOR_MERGES),tip]).decode().split()
    def load(self, shas):
        need = [s for s in shas if s not in self.commit_cache]
        if need:
            raw = self._git(['log','--no-walk=unsorted','--stdin']+LOG_ARGS, ('\n'.join(need)+'\n').encode())
            for c in parse_log(raw): self.commit_cache[c['sha']] = c
        return [self.commit_cache[s] for s in shas]
    def merge_outcomes(self, shas):
        need = [s for s in shas if s not in self.merge_cache]
        todo = []
        for s in need:
            info = merge_info(self.x, s)
            self.merge_cache[s] = info
            if info['eligible']: todo.append(s)
        results = replay(self.path, [tuple(self.x.node(s)['parents']) for s in todo], self.scratch)
        for s, r in zip(todo, results):
            self.merge_cache[s].update(label=r['label'], conflicted=[] if r['label'] is None else r['conflicted_paths'])
        return [self.merge_cache[s] for s in shas]

LOG_ARGS = ['--no-renames','--numstat','-z','--format=%x01%x02commit%x02%H%x02%ct%x02%ae%x02']

def parse_log(raw):
    for block in raw.split(b'\x01\x02commit\x02')[1:]:
        head = block.split(b'\x02', 3)
        sha, ct, email, rest = head
        files = []
        for item in rest.replace(b'\n', b'').split(b'\0'):
            parts = item.split(b'\t', 2)
            if len(parts) != 3: continue
            add, rem, path = parts
            files.append((path.decode('utf-8','surrogateescape'), 0 if add == b'-' else int(add), 0 if rem == b'-' else int(rem)))
        yield dict(sha=sha.decode(), ct=int(ct), email=email.decode('utf-8','replace').strip().lower(), files=files)

def merge_info(x, sha):
    n = x.node(sha); a, b = n['parents']
    info = dict(sha=sha, ct=n['committed_at_epoch'], eligible=False, hours=0.0, label=None, conflicted=[])
    try: base = x.base(a, b)
    except ValueError: return info
    if base in (a, b): return info
    info.update(eligible=True, hours=max(0.0, (n['committed_at_epoch'] - x.node(base)['committed_at_epoch']) / 3600))
    return info

# ------------------------------------------------------------------ features
FILE_CONTEXT = ['divergence_hours','commits_a','commits_b','files_a','files_b','shared_files','snapshot_conflict','conflicted_now',
    'repo_commits_90d','prior_conflict_rate_similar','prior_conflict_rate','prior_known','prior_expected_hours_left','age_vs_median',
    'b_back_merged','merges_b','idle_hours_b','same_commits_share_b']
FILE_FEATURES = ['in_a','hunks_a','hunks_b','churn_a','added_b','deleted_b','min_gap','conflicted_now_file','added_by_b','deleted_by_b',
    'missing_in_a','binary','kind','file_lines','deleted_share','touch_year','touch_90d','touch_30d','days_since_touch','file_authors',
    'file_churn_year','expected_touches','collision_risk','past_conflicts','dir_past_conflicts','hot_gap','hot_hunks','dir_files_a',
    'commits_a_file','commits_b_file'] + ['ctx_'+k for k in FILE_CONTEXT]

def gap(a, b):
    """Unchanged base lines between two edit ranges; 0 means touching or overlapping."""
    (x, n), (y, m) = a, b
    if ranges_overlap(a, b): return 0
    ea = x + max(n, 1); eb = y + max(m, 1)
    return max(0, y - ea) if x < y else max(0, x - eb)

def safe_log(v): return math.log1p(max(0.0, float(v)))

class RichExtractor:
    def __init__(self, extractor, history):
        self.x, self.h = extractor, history

    def rich(self, a, b, cutoff, base_features, meta, snapshot_replay):
        x = self.x; base = meta['snapshot_base']
        da, db = x.changes(base, a), x.changes(base, b)
        shared = set(da) & set(db); f = {}
        self._shape(f, da, db, shared, snapshot_replay)
        self._branches(f, a, b, base, cutoff, base_features)
        self._activity(f, a, b, base, cutoff, da, db, shared)
        self._merge_history(f, a, cutoff, da, db, shared, base_features)
        f['b_expected_touches_left'] = f['b_expected_touches'] * f['prior_expected_hours_left'] / max(24.0, base_features['divergence_hours'])
        f['b_collision_risk_left'] = f['b_collision_risk'] * f['prior_expected_hours_left'] / max(24.0, base_features['divergence_hours'])
        self._files(f, a, b, base, cutoff, da, db, shared, base_features, snapshot_replay)
        return f

    # what the two diffs look like right now
    def _shape(self, f, da, db, shared, rep):
        gaps = []; per_file = []
        for p in shared:
            g = [gap(u, v) for u in da[p]['ranges'][:200] for v in db[p]['ranges'][:200]]
            if g: gaps += g; per_file.append(min(g))
        f['min_hunk_gap'] = min(gaps) if gaps else 100000
        for n in (3, 20, 100): f[f'files_gap_le_{n}'] = sum(v <= n for v in per_file)
        f['hunks_a'] = sum(len(v['ranges']) for v in da.values()); f['hunks_b'] = sum(len(v['ranges']) for v in db.values())
        f['shared_hunks_a'] = sum(len(da[p]['ranges']) for p in shared); f['shared_hunks_b'] = sum(len(db[p]['ranges']) for p in shared)
        f['shared_share_of_b'] = len(shared) / max(1, len(db)); f['shared_share_of_a'] = len(shared) / max(1, len(da))
        pa = {str(PurePosixPath(p).parent) for p in da}; pb = {str(PurePosixPath(p).parent) for p in db}
        f['shared_dirs'] = len(pa & pb); f['dir_share_of_b'] = len(pa & pb) / max(1, len(pb))
        f['b_files_in_active_dirs'] = sum(str(PurePosixPath(p).parent) in pa for p in db) / max(1, len(db))
        ka, kb, ks = Counter(map(kind, da)), Counter(map(kind, db)), Counter(map(kind, shared))
        for k in KINDS:
            f['b_kind_'+k] = kb[k] / max(1, len(db)); f['shared_kind_'+k] = ks[k]
        for k in ('changelog','lock','manifest','generated'): f['a_has_'+k] = int(ka[k] > 0); f['b_has_'+k] = int(kb[k] > 0)
        conf = rep.get('conflicted_paths') or []
        f['conflicted_now'] = len(conf); kc = Counter(map(kind, conf))
        f['conflicted_now_code'] = kc['code'] + kc['test']; f['conflicted_now_trivial'] = kc['changelog'] + kc['lock'] + kc['manifest']
        f['conflicted_now_share'] = len(conf) / max(1, len(db))
        f['shared_not_conflicted'] = max(0, len(shared) - len(conf))

    # how the two branches have been developing
    def _branches(self, f, a, b, base, cutoff, bf):
        ca = self.x._side_commits(a, base, cutoff); cb = self.x._side_commits(b, base, cutoff)
        f['merges_a'] = sum(len(c.parents) > 1 for c in ca); f['merges_b'] = sum(len(c.parents) > 1 for c in cb)
        f['idle_hours_a'] = (cutoff - max(c.commit_time for c in ca)) / 3600; f['idle_hours_b'] = (cutoff - max(c.commit_time for c in cb)) / 3600
        f['idle_share_b'] = f['idle_hours_b'] / max(1.0, bf['divergence_hours'])
        f['b_span_hours'] = (max(c.commit_time for c in cb) - min(c.commit_time for c in cb)) / 3600
        days = max(1/24, bf['divergence_hours'] / 24)
        f['a_commits_per_day'] = len(ca) / days; f['b_commits_per_day'] = len(cb) / days
        ka = {(c.author.time, (c.author.email or '').lower()) for c in ca}; kb = {(c.author.time, (c.author.email or '').lower()) for c in cb}
        f['same_commits'] = len(ka & kb); f['same_commits_share_b'] = len(ka & kb) / max(1, len(kb))
        # Has the source branch already absorbed the target once (base is not on its first-parent line)?
        s = b; steps = 0
        while s != base and steps < 4000:
            ps = self.x.node(s)['parents']
            if not ps: break
            s = ps[0]; steps += 1
        f['b_back_merged'] = int(s != base)
        s = a; steps = 0
        while s != base and steps < 4000:
            ps = self.x.node(s)['parents']
            if not ps: break
            s = ps[0]; steps += 1
        f['a_absorbed_b'] = int(s != base)

    # how busy the target branch keeps the files that the source branch edits
    def _activity(self, f, a, b, base, cutoff, da, db, shared):
        since = cutoff - HISTORY_DAYS * DAY
        commits = self.h.load(self.h.ancestors(a, since))
        commits = [c for c in commits if since <= c['ct'] <= cutoff]
        n90 = sum(c['ct'] >= cutoff - 90*DAY for c in commits)
        f['repo_commits_30d'] = sum(c['ct'] >= cutoff - 30*DAY for c in commits); f['repo_commits_90d'] = n90; f['repo_commits_365d'] = len(commits)
        f['repo_authors_90d'] = len({c['email'] for c in commits if c['ct'] >= cutoff - 90*DAY})
        # Never extrapolate from a window longer than the history actually read.
        span = max(7.0, min(HISTORY_DAYS, (cutoff - min([c['ct'] for c in commits], default=cutoff - 7*DAY)) / DAY))
        year, quarter, lines, who, month, last = Counter(), Counter(), Counter(), defaultdict(set), Counter(), {}
        for c in commits:
            recent = c['ct'] >= cutoff - 90*DAY; fresh = c['ct'] >= cutoff - 30*DAY
            for p, add, rem in c['files']:
                year[p] += 1; lines[p] += add + rem
                if fresh: month[p] += 1
                if c['ct'] > last.get(p, 0): last[p] = c['ct']
                if recent: quarter[p] += 1
                if p in db: who[p].add(c['email'])
        horizon = max(1.0, (cutoff - self.x.node(base)['committed_at_epoch']) / DAY)   # assume as much time again
        def stats(prefix, paths):
            y = sorted((year[p] for p in paths), reverse=True); q = sorted((quarter[p] for p in paths), reverse=True)
            f[prefix+'_touch_year_sum'] = sum(y); f[prefix+'_touch_year_max'] = y[0] if y else 0
            f[prefix+'_touch_90d_sum'] = sum(q); f[prefix+'_touch_90d_max'] = q[0] if q else 0
            f[prefix+'_touch_year_mean'] = sum(y) / max(1, len(y))
        stats('b', db); stats('shared', shared); stats('b_only', set(db) - shared)
        f['b_file_authors_max'] = max((len(v) for v in who.values()), default=0)
        f['b_expected_touches'] = sum(year[p] for p in db) / span * horizon
        f['b_expected_touch_max'] = max((year[p] for p in db), default=0) / span * horizon
        # Expected collisions: future target edits of a file x chance that one lands near the source's lines.
        tree = self.x.repo[base].tree; risk = 0.0; top = 0.0; sized = 0; tot = 0
        order = sorted(db, key=lambda p: (-year[p], p))[:MAX_SIZED_FILES]
        for p in order:
            try: o = tree[p]
            except KeyError: continue
            if o.type_str != 'blob' or o.size > 2_000_000: continue
            n = o.data.count(b'\n') + 1; sized += 1; tot += n
            mine = db[p]['deleted'] + 6 * max(1, len(db[p]['ranges'])); per = lines[p] / max(1, year[p]) / 2 + 6
            hit = min(1.0, (mine + per) / n); r = year[p] / span * horizon * hit
            risk += r; top = max(top, r)
        f['b_collision_risk'] = risk; f['b_collision_risk_max'] = top; f['b_mean_file_lines'] = tot / max(1, sized)
        f['b_existing_files_share'] = sum(p in tree for p in order) / max(1, len(order))
        authors_b = {(c.author.email or c.author.name or '').strip().lower() for c in self.x._side_commits(b, base, cutoff)}
        known = Counter(c['email'] for c in commits)
        self._act = dict(year=year, quarter=quarter, month=month, lines=lines, who=who, last=last, span=span, horizon=horizon)
        f['b_authors_target_commits'] = sum(known[e] for e in authors_b); f['b_authors_target_share'] = f['b_authors_target_commits'] / max(1, len(commits))

    # how merges into this target branch went before
    def _merge_history(self, f, a, cutoff, da, db, shared, bf):
        past = [m for m in self.h.merge_outcomes(self.h.merges(a)) if m['ct'] <= cutoff]
        f['prior_merges'] = len(past); known = [m for m in past if m['eligible'] and m['label'] is not None]
        f['prior_diverged_share'] = len(known) / max(1, len(past))
        def rate(ms, k=8.0, p0=.12): return (sum(m['label'] * w for m, w in ms) + k * p0) / (sum(w for _, w in ms) + k)
        f['prior_known'] = len(known); f['prior_conflicts'] = sum(m['label'] for m in known)
        f['prior_conflict_rate'] = rate([(m, 1) for m in known]); f['prior_conflict_rate_20'] = rate([(m, 1) for m in known[:20]])
        # Merges that had been open about as long as this one count most.
        target = math.log1p(2 * bf['divergence_hours'])
        f['prior_conflict_rate_similar'] = rate([(m, math.exp(-((math.log1p(m['hours']) - target) / 1.2) ** 2)) for m in known], 3.0)
        # How long do branches here live? Expected time left given the age already reached.
        ages = sorted(m['hours'] for m in known); age = bf['divergence_hours']; left = [h - age for h in ages if h > age]
        f['prior_median_hours'] = ages[len(ages)//2] if ages else 168.0
        f['prior_longer_share'] = (len(left) + 1) / (len(ages) + 2)
        f['prior_expected_hours_left'] = (sum(min(v, 8760.0) for v in left) + 3 * max(24.0, age)) / (len(left) + 3)
        f['age_vs_median'] = age / max(1.0, f['prior_median_hours'])
        hist = Counter(p for m in known if m['label'] for p in set(m['conflicted']))
        dirs = Counter(d for m in known if m['label'] for d in {str(PurePosixPath(p).parent) for p in m['conflicted']})
        self._conf = (hist, dirs)
        f['b_conflict_files'] = sum(hist[p] > 0 for p in db); f['b_conflict_file_max'] = max((hist[p] for p in db), default=0)
        f['b_conflict_file_sum'] = sum(hist[p] for p in db); f['shared_conflict_file_sum'] = sum(hist[p] for p in shared)
        f['b_conflict_dir_max'] = max((dirs[d] for d in {str(PurePosixPath(p).parent) for p in db}), default=0)
        f['b_conflict_file_rate'] = max((hist[p] for p in db), default=0) / max(8, len(known))

    # one row per file edited on the source branch
    def _files(self, f, a, b, base, cutoff, da, db, shared, bf, rep):
        x = self.x; act = self._act; hist, dirs = self._conf; year = act['year']
        conf = set(rep.get('conflicted_paths') or [])
        ranked = sorted(db, key=lambda p: (p not in conf, p not in shared, -hist[p], -year[p], p))[:MAX_SCORED_FILES]
        tb, tA, tB = x.repo[base].tree, x.repo[a].tree, x.repo[b].tree
        base_time = x.node(base)['committed_at_epoch']
        window = min(180, max(30, (cutoff - base_time) / DAY)) * DAY
        try: old_tree = x.repo[x.at_time(base, int(base_time - window))].tree
        except ValueError: old_tree = None
        dir_a = Counter(str(PurePosixPath(p).parent) for p in da)
        ta, tb_n = Counter(), Counter()
        for tip, cnt in ((a, ta), (b, tb_n)):
            for c in x._side_commits(tip, base, cutoff):
                for p in x._summary(str(c.id))[1]:
                    if p in db: cnt[p] += 1
        def blob(t, p):
            try: o = t[p]
            except KeyError: return None
            return o if o.type_str == 'blob' and o.size <= 2_000_000 else None
        rows = []; hot_total = hot_near = 0; budget = MAX_HOT_FILES
        for p in ranked:
            B = db[p]; A = da.get(p); o = blob(tb, p); n = o.data.count(b'\n') + 1 if o else 0
            gmin = 100000.0
            if A: gmin = min((gap(u, v) for u in A['ranges'][:200] for v in B['ranges'][:200]), default=100000.0)
            hot = 100000.0; hot_n = 0                                  # edits just before the branch point, near these lines
            if o and old_tree is not None and budget > 0 and year[p] and not B['binary'] and o.size < 400_000:
                prev = blob(old_tree, p)
                if prev is not None and prev.id != o.id and prev.size < 400_000:
                    budget -= 1
                    spans = [(h.new_start, h.new_lines) for h in prev.diff(o, context_lines=0, interhunk_lines=0).hunks][:200]
                    hot_n = len(spans); hot = min((gap(u, v) for u in spans for v in B['ranges'][:200]), default=100000.0)
                    hot_total += hot_n; hot_near += hot <= 5
            exp = year[p] / act['span'] * act['horizon']; per = act['lines'][p] / max(1, year[p]) / 2 + 6
            hit = min(1.0, (B['deleted'] + 6 * max(1, len(B['ranges'])) + per) / n) if n else 0.0
            d = str(PurePosixPath(p).parent)
            rows.append((p, [int(A is not None), len(A['ranges']) if A else 0, len(B['ranges']), (A['added']+A['deleted']) if A else 0,
                B['added'], B['deleted'], gmin, int(p in conf), int(o is None and p not in tb), int(p not in tB), int(p not in tA), int(B['binary']),
                KINDS.index(kind(p)), n, B['deleted'] / max(1, n), year[p], act['quarter'][p], act['month'][p],
                (cutoff - act['last'][p]) / DAY if p in act['last'] else 1000.0, len(act['who'].get(p, ())), act['lines'][p],
                exp, exp * hit, hist[p], dirs[d], hot, hot_n, dir_a[d], ta[p], tb_n[p]]))
        f['hot_hunks'] = hot_total; f['hot_files_near'] = hot_near
        context = [f.get(k, bf.get(k)) for k in FILE_CONTEXT]
        self.file_rows = [(p, v + context) for p, v in rows]

    def extract(self, a, b, cutoff, snapshot_replay=None, scratch=None):
        f, meta = self.x.extract(a, b, cutoff)
        if snapshot_replay is None: snapshot_replay = replay(self.x.path, [(a, b)], scratch)[0]
        if snapshot_replay['label'] is None: raise ValueError('snapshot_replay_unavailable')
        f['snapshot_conflict'] = snapshot_replay['label']
        r = self.rich(a, b, cutoff, f, meta, snapshot_replay)
        return f, r, meta

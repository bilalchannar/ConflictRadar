"""Mine v4 training/evaluation rows for one repository: python mine_v4.py owner/name"""
import sys, json, hashlib, time, subprocess, pickle, collections, os
from pathlib import Path
from engine import ROOT, Extractor, replay, run_git, pygit2, FEATURES
from engine_v4 import RichExtractor, GitHistory, LOG_ARGS, parse_log, merge_info, FEATURE_VERSION
CUT = 1793630800   # 2026-11-02T14:46:40Z, when the v3 corpus was captured: later merges are ignored everywhere

class IndexedHistory(GitHistory):
    """Same git queries as live inference; statistics come from a prebuilt whole-repository index."""
    def __init__(self, path, x, scratch, commits, outcomes):
        super().__init__(path, x, scratch); self.commit_cache = commits; self.merge_cache = outcomes

class FastExtractor(Extractor):
    """Identical features; ordinary commits reuse the prebuilt line counts instead of being diffed again."""
    def _summary_uncached(self, sha):
        c = self.index.get(sha)
        if c is None or not self.graph[sha]['parents']: return super()._summary_uncached(sha)
        return sum(u+v for _, u, v in c['files']), frozenset(p for p, _, _ in c['files'])

def main(name):
    key = name.replace('/', '__'); repo = ROOT/'repos'/(key+'.git'); out = ROOT/'mined'/(key+'.jsonl'); out.parent.mkdir(exist_ok=True)
    if out.exists(): return
    t0 = time.time(); log = lambda *m: print(name, *m, f'{time.time()-t0:.0f}s', flush=True)
    subprocess.run(['git','-C',str(repo),'commit-graph','write','--reachable'], stderr=subprocess.DEVNULL)
    graph = {}; merges = []
    for line in run_git(repo, ['log','--all','--format=%H %ct %P']).stdout.decode().splitlines():
        s, ct, *ps = line.split(); graph[s] = dict(parents=ps, committed_at_epoch=int(ct))
        if len(ps) == 2: merges.append(s)
    commits = {c['sha']: c for c in parse_log(run_git(repo, ['log','--all','--no-merges']+LOG_ARGS, timeout=5400).stdout)}
    log('indexed', len(graph), 'commits', len(merges), 'merges')
    x = FastExtractor(repo, graph); x.index = commits; scratch = ROOT/'work'/'replay'/key
    outcomes = {s: merge_info(x, s) for s in merges}
    todo = [s for s in merges if outcomes[s]['eligible']]
    for i in range(0, len(todo), 200):
        part = todo[i:i+200]
        for s, r in zip(part, replay(repo, [tuple(graph[s]['parents']) for s in part], scratch)):
            outcomes[s].update(label=r['label'], conflicted=[] if r['label'] is None else r['conflicted_paths'])
    log('replayed', len(todo), 'diverged merges, conflicts', sum(outcomes[s]['label'] == 1 for s in todo))
    seen = {}
    for s in sorted(merges, key=lambda s: (graph[s]['committed_at_epoch'], s)):
        if graph[s]['committed_at_epoch'] > CUT: continue
        k = hashlib.sha256(' '.join(sorted(graph[s]['parents'])).encode()).hexdigest(); seen.setdefault(k, s)
    role = {r['repository']: r['role'] for r in json.loads((ROOT/'protocol_v4.json').read_text())['repositories']}[name]
    keys = sorted(seen)[:15000 if role == 'development' else 3000]   # held-out sets keep the original cap
    rx = RichExtractor(x, IndexedHistory(repo, x, scratch, commits, outcomes))
    why = collections.Counter(); snaps = []
    # Development repositories stop once 900 eligible merges are found; blocks follow hash order, never outcomes.
    blocks = [keys[i:i+1500] for i in range(0, len(keys), 1500)] if role == 'development' else [keys]
    for block in blocks:
        if role == 'development' and len({q[0] for q in snaps}) >= 500: break
        for k in sorted(block, key=lambda k: (graph[seen[k]]['committed_at_epoch'], seen[k])):
            s = seen[k]; o = outcomes[s]
            if not o['eligible'] or o['label'] is None: why['not_diverged_or_unknown'] += 1; continue
            case = dict(parents=graph[s]['parents'], committed_at_epoch=graph[s]['committed_at_epoch'])
            for fr in (.25, .5, .75):
                try: f, meta = x.snapshot(case, fr)
                except (ValueError, KeyError, pygit2.GitError) as e: why[str(e)[:40]] += 1; continue
                snaps.append((k, s, fr, f, meta))
    log('snapshots', len(snaps), dict(why.most_common(6)))
    tmp = out.with_suffix('.tmp'); n = 0; bad = collections.Counter()
    with tmp.open('w') as h:
        for i in range(0, len(snaps), 100):
            part = snaps[i:i+100]
            for (k, s, fr, f, meta), r in zip(part, replay(repo, [(m['snapshot_a'], m['snapshot_b']) for *_, m in part], scratch)):
                if r['label'] is None: continue
                f['snapshot_conflict'] = r['label']
                try: rich = rx.rich(meta['snapshot_a'], meta['snapshot_b'], meta['snapshot_at'], f, meta, r)
                except Exception as e: bad[repr(e)[:80]] += 1; continue
                h.write(json.dumps(dict(case_id=k, repository=name, family=name.split('/')[0].lower(), merge_commit=s, snapshot_fraction=fr,
                    label=outcomes[s]['label'], snapshot_a=meta['snapshot_a'], snapshot_b=meta['snapshot_b'], snapshot_at=meta['snapshot_at'],
                    merge_at=meta['merge_at'], file_overlap_baseline=meta['file_overlap_baseline'], line_overlap_baseline=meta['line_overlap_baseline'],
                    features=f, rich=rich,
                    files=[[p, int(p in set(outcomes[s]['conflicted'])), [round(float(q), 4) for q in v]] for p, v in rx.file_rows],
                    final_conflicted=outcomes[s]['conflicted'][:200]))+'\n'); n += 1
    tmp.replace(out); subprocess.run(['rm','-rf',str(scratch)])
    log('DONE rows', n, 'errors', dict(bad))
main(sys.argv[1])

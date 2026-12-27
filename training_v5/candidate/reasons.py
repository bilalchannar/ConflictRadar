"""Plain reasons for one v5 prediction.

How a reason gets its weight: the signals of one topic are replaced by the values of a typical pair, everything else stays,
and the model is asked again. The change in log-odds is the effect of that topic for this pair. Effects are therefore about
this model and this pair; they are not proof of a cause, and they do not add up exactly to the score.
The sentences only state facts that were measured in the repository.
"""
import math
import numpy as np

TOPICS = [   # first match wins
    ('conflict_now', lambda n: n in ('snapshot_conflict', 'conflicted_now', 'conflicted_now_code', 'conflicted_now_trivial', 'conflicted_now_share', 'shared_not_conflicted')),
    ('open_work', lambda n: n.startswith(('trial_', 'fly_', 'wip_'))),
    ('same_lines_before', lambda n: n.startswith(('pair_', 'met_'))),
    ('conflict_prone_files', lambda n: n.startswith(('hot', 'b_conflict_', 'shared_conflict_')) or '_hot' in n),
    ('repository_history', lambda n: n.startswith(('own_', 'people_', 'prior_'))),
    ('overlap', lambda n: n.startswith(('shared', 'overlap', 'line_overlap', 'min_hunk', 'files_gap', 'file_jaccard', 'dir_share', 'group_ab_', 'b_files_in_active', 'same_commits'))),
    ('branch_roles', lambda n: n.startswith(('role_', 'line_', 'landings_', 'tip_', 'base_on', 'steps_', 'fork_', 'people_ratio', 'merges_', 'b_back', 'a_absorbed')) ),
    ('age', lambda n: n in ('divergence_hours', 'age_vs_median', 'last_commit_gap_hours') or n.startswith(('idle_', 'b_span'))),
    ('size_and_activity', lambda n: True)]


USUAL_CONFLICT_SHARE = .24     # conflicts among the merges the model learned from


def topic(name): return next(t for t, f in TOPICS if f(name))


def _names(paths, n=3):
    paths = sorted(paths); more = len(paths) - n
    return ', '.join(paths[:n]) + (f' and {more} more' if more > 0 else '')


def _share(k, n): return f'{k} of {n}'


def facts(f, q, conflicted, shared):
    """One sentence per topic from measured values. f: all features by name; q: the engine_v5 question (None after a fallback)."""
    s = {}; days = f['divergence_hours'] / 24
    if f['snapshot_conflict']: s['conflict_now'] = f'The two branches already conflict today in {len(conflicted)} file(s): {_names(conflicted)}.'
    else: s['conflict_now'] = 'The two branches merge without a conflict today.'
    if shared:
        g = f['min_hunk_gap']; s['overlap'] = f'{len(shared)} file(s) were changed on both sides: {_names(shared)}.' + (' Some edits touch the same lines.' if g == 0 else f' The closest edits are {int(g)} lines apart.' if g < 1000 else '')
    else: s['overlap'] = 'No file was changed on both sides so far.'
    s['age'] = f'The branches separated {days:.0f} day(s) ago.' if days >= 1 else f'The branches separated {f["divergence_hours"]:.0f} hour(s) ago.'
    s['size_and_activity'] = f'Since then the target changed {int(f["files_a"])} file(s) in {int(f["commits_a"])} commit(s) and the source changed {int(f["files_b"])} file(s) in {int(f["commits_b"])} commit(s).'
    if q is None: return s
    h, O = q.h, q.h.outcomes; past = q.past[:400]
    if past: s['repository_history'] = f'{_share(sum(O[m][0] for m in past), len(past))} earlier merges of diverged branches in this repository had a conflict.'
    n = int(f['pair_ab_n'])
    if n: s['same_lines_before'] = f'The source line was merged into the target line before; {"the last time it conflicted" if f["pair_ab_last"] == 1 else "the last time it was clean"} ({n} earlier merge(s) checked).'
    hot = sorted((x for x in q.hot_n if x in q.A or x in q.B), key=lambda x: (-q.hot_n[x], h.paths[x]))
    if hot: s['conflict_prone_files'] = f'{h.paths[hot[0]]} was part of {q.hot_n[hot[0]]} earlier conflict(s)' + (f', and {len(hot) - 1} other changed file(s) also conflicted before.' if len(hot) > 1 else '.')
    else: s['conflict_prone_files'] = 'None of the changed files was part of an earlier conflict.'
    if q.open_known:
        if q.collides:
            pr = [f'#{h.pull_of[l]}' if h.pull_of[l] else h.sha[l][:8] for _, l, _ in q.collides]; files = {h.paths[x] for _, _, r in q.collides for x in r}
            s['open_work'] = f'Other open work already collides with these branches ({", ".join(dict.fromkeys(pr))}), for example in {_names(files, 2)}.'
        else: s['open_work'] = 'No collision was found with the most closely related open pull requests.'
    a, b = f['role_a_people120'], f['role_b_people120']
    s['branch_roles'] = 'Kind of branches: a busy shared line is being merged into a smaller branch.' if f['people_ratio'] > .7 else 'Kind of branches: a smaller branch is being merged into a busy shared line.' if f['people_ratio'] < -.7 else f'Kind of branches: both had a similar number of authors in the last 120 days ({int(a)} on the target, {int(b)} on the source).'
    return s


def leaning(topic, f, q, shared):
    """Does the sentence itself sound risky (1), safe (-1) or neutral (0)? A sentence that sounds opposite to its effect would mislead."""
    if topic == 'conflict_now': return 1 if f['snapshot_conflict'] else -1
    if topic == 'overlap': return 1 if shared else -1
    if topic == 'conflict_prone_files': return 1 if any(x in q.A or x in q.B for x in q.hot_n) else -1
    if topic == 'open_work': return 1 if q.collides else -1
    if topic == 'same_lines_before': return 1 if f['pair_ab_last'] == 1 else -1
    if topic == 'repository_history': return 1 if np.mean([q.h.outcomes[m][0] for m in q.past[:400]]) > USUAL_CONFLICT_SHARE else -1
    return 0


def explain(score_of, vector, names, typical, f, q, conflicted, shared, memory=None, top=6, smallest=.05):
    """score_of: function from a matrix to scores. Returns reasons, strongest first."""
    groups = {}
    for i, n in enumerate(names): groups.setdefault(topic(n), []).append(i)
    keys = list(groups); M = np.repeat(np.asarray(vector, float).reshape(1, -1), len(keys) + 1, 0)
    for r, k in enumerate(keys, 1): M[r, groups[k]] = typical[groups[k]]
    p = np.clip(score_of(M), 1e-4, 1 - 1e-4); l = np.log(p / (1 - p)); text = facts(f, q, conflicted, shared); out = []
    for r, k in enumerate(keys, 1):
        e = float(l[0] - l[r])
        if k in text and abs(e) >= smallest and leaning(k, f, q, shared) * e >= 0: out.append(dict(topic=k, effect='raises' if e > 0 else 'lowers', strength=round(e, 3), text=text[k]))
    if memory and memory['merges_used'] and abs(memory['shift']) >= smallest:
        out.append(dict(topic='repository_memory', effect='raises' if memory['shift'] > 0 else 'lowers', strength=round(memory['shift'], 3),
                        text=f'On the last {memory["merges_used"]} finished merges of this repository the model was too {"low" if memory["shift"] > 0 else "high"} for similar cases, so the score was corrected.'))
    return sorted(out, key=lambda d: -abs(d['strength']))[:top]

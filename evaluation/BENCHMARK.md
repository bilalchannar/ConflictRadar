# ConflictRadar v4: what changed and how well it works

v4 predicts whether two diverged branches will conflict **when they are eventually merged**, looking only at what was known halfway through the source branch's life.

## Result in one table

Balanced setting, 50% snapshots, repositories the model never saw.

| Test set | Model | Precision | Recall | F1 | ROC-AUC | Average precision | False alarms | Missed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Original v3 benchmark (2,047 merges, 423 conflicts, 7 repos) | v3 | 0.504 | 0.669 | 0.575 | 0.851 | 0.632 | 278 | 140 |
| | **v4** | 0.525 | 0.773 | **0.625** | **0.880** | **0.666** | 296 | 96 |
| New sealed set (2,715 merges, 884 conflicts, 10 repos) | v3 | 0.666 | 0.741 | 0.701 | 0.858 | 0.723 | 329 | 229 |
| | **v4** | 0.604 | 0.861 | **0.710** | **0.886** | **0.791** | 499 | 123 |

### Pairs that merge cleanly today but conflict later

This is the early-warning case. A plain Git trial merge catches none of them.

| Test set | Model | Precision | Recall | F1 | ROC-AUC | Average precision |
|---|---|---:|---:|---:|---:|---:|
| Original (1,740 pairs, 235 conflicts) | v3 | 0.342 | 0.430 | 0.381 | 0.793 | 0.334 |
| | **v4** | 0.373 | 0.600 | **0.460** | **0.829** | **0.375** |
| Sealed (2,101 pairs, 408 conflicts) | v3 | 0.477 | 0.466 | 0.471 | 0.783 | 0.418 |
| | **v4** | 0.428 | 0.718 | **0.537** | **0.828** | **0.528** |

### Same number of false alarms, how many conflicts are caught?

This removes the effect of v4 simply alerting more often. It was computed after the evaluation and chose nothing.

| Test set | False alarms allowed | v3 catches | v4 catches |
|---|---:|---:|---:|
| Original, all pairs | 278 | 283 of 423 | 317 of 423 |
| Original, clean today | 194 | 101 of 235 | 122 of 235 |
| Sealed, all pairs | 329 | 655 of 884 | 687 of 884 |
| Sealed, clean today | 208 | 190 of 408 | 212 of 408 |

## How certain is the improvement?

95% intervals for v4 minus v3, from 2,000 resamples of whole repositories:

| | F1 | ROC-AUC | Average precision |
|---|---|---|---|
| Original benchmark | +0.032 to +0.079 | -0.001 to +0.063 | -0.027 to +0.103 |
| Sealed set | -0.006 to +0.033 | +0.015 to +0.039 | +0.019 to +0.092 |

- An interval above zero is a clear gain. F1 is clear on the original set; ROC-AUC and average precision are clear on the sealed set.
- **Overall F1 on the sealed set is not a clear gain.** v4 misses far fewer conflicts there but raises more false alarms.
- v4 is not better on every repository. Its F1 is lower on celery, ipython and jruby, and its ROC-AUC is lower on scipy.

## Why v3 had stalled

v3 saw 25 counts describing the two diffs. Trying other algorithms on those inputs did not help. v4 adds 105 signals:

| Signal group | Examples |
|---|---|
| Branch behaviour | idle time, merges on each side, whether the branch already absorbed the target, duplicated commits |
| Merge history of the repository | how often earlier merges conflicted, which files conflicted, how long branches usually stay open |
| Edit proximity and file kinds | distance between edits, changelog / lock / generated files, shared folders |
| File activity on the target | how often others edit the files this branch touches |

Cross-validated average precision on development repositories: 0.681 with the v3 inputs, 0.740 with all inputs. Branch behaviour and merge history contribute most. The other two groups overlap with them and add little once they are present.

Other changes: 16,437 development merges from 72 repositories (v3: 7,046 from 38 families), 25% and 75% snapshots added as extra training rows, and a blend of four boosted-tree models with a logistic regression.

**Tried and dropped:** a separate file-level risk model (no gain), LightGBM and CatBoost (no gain over scikit-learn, and extra dependencies).

## The ceiling

In development data, only about a third of future conflicts among currently clean pairs involve a file the source branch had already edited. The rest come from edits not yet made. No model can see those; it can only estimate how likely they are. Metrics near 0.95 on this task would suggest leaked future information, not a better model.

## Scores as probabilities

On both test sets, predicted and observed conflict rates track each other closely, slightly overestimating in the 0.4 to 0.6 range of the sealed set. The API returns this as `calibrated_probability`. `risk_score` is still what the thresholds use.

## Is it production ready?

Good enough for an **advisory warning** that a person reads. Not good enough to **block merges automatically**: at the balanced setting, roughly 6 in 10 alerts on currently clean pairs do not end in a conflict. A pilot on real teams, with outcomes recorded, would be the next evidence needed.

## How the evaluation was kept honest

- Training and test repositories, including owner families, do not overlap. Both test lists were written down before any repository was cloned.
- The v3 benchmark was first reproduced exactly: same 2,047 cases, same F1.
- Features, settings and thresholds were chosen on development repositories only. The model was then frozen by hash and scored once.
- Every signal uses only commits reachable from the two branches at the observation time. Automated test ATC-20 checks that later commits cannot change a score.
- 24 of 24 live extractions matched the training rows exactly.
- To save time, large development repositories mined late were capped at 900 or 500 eligible merges, taken in hash order. Test repositories were not affected. See `protocol.json`.

## Limits

- Test repositories are a convenience sample of open-source projects that use merge commits. Squash and rebase workflows are not represented.
- Labels come from replaying merges with modern Git, not from developer reports.
- The original 25%-to-75% snapshot checks, per-repository results and calibration bins are in `fresh_evaluation.json`. The v3 files are kept in `v3/`.

## Reproduce

`python training_v4/train_v4.py` rebuilds the model from `data/v4_development.npz` and prints both benchmark results.

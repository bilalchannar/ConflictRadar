# ConflictRadar models: v3, v4 and v5

**The app uses v4.** A v5 candidate was built and tested in December 2026. It ranked pairs better overall, but it did not pass the rule that was written down before the test, so it was not adopted.

All three models predict whether two diverged branches will conflict **when they are eventually merged**, looking only at what was known halfway through the source branch's life.

## v3, v4 and v5 on 22 repositories nobody had used before

4,188 merges, 1,235 conflicts, 22 repositories from 22 owners that were never used in v1 to v4. Balanced setting, 50% snapshots.

| Pairs | Model | Precision | Recall | F1 | ROC-AUC | Average precision | False alarms | Missed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All (4,188) | v3 | 0.632 | 0.746 | 0.684 | 0.853 | 0.717 | 536 | 314 |
| | **v4 (active)** | 0.614 | 0.797 | 0.693 | 0.878 | 0.753 | 619 | 251 |
| | v5 candidate | 0.663 | 0.777 | 0.716 | 0.889 | 0.776 | 487 | 275 |
| Merge cleanly today (3,226, of which 551 conflict later) | v3 | 0.439 | 0.459 | 0.449 | 0.772 | 0.408 | 323 | 298 |
| | **v4 (active)** | 0.418 | 0.570 | 0.482 | 0.809 | 0.441 | 438 | 237 |
| | v5 candidate | 0.477 | 0.534 | 0.504 | 0.829 | 0.452 | 322 | 257 |

For comparison, simple rules on all pairs: "a file was changed on both sides" F1 0.605, "the same lines were changed" F1 0.629, "Git reports a conflict today" F1 0.623. The last rule finds none of the 551 later conflicts.

### Why v5 was not adopted

The rule in `protocol_v5.json` was committed before any new repository was cloned: v5 replaces v4 only if the 95% interval of the gain in average precision is above zero on **both** groups, and F1 is not lower.

| Check | Result | Passed |
|---|---|---|
| Gain on all pairs | +0.023 (+0.008 to +0.038) | yes |
| Gain on pairs that merge cleanly today | +0.012 (**-0.024** to +0.045) | **no** |
| F1 not lower, all pairs | 0.716 against 0.693 | yes |
| F1 not lower, clean today | 0.504 against 0.482 | yes |

The early warning on currently clean pairs is the reason this project exists, and there the gain may be zero. v5 also needs more time and more moving parts. The rule was not changed after seeing the result, and the test was not repeated with other settings.

### What this test says about v4

- v4 beats v3 again on new repositories: average precision +0.036 (+0.020 to +0.055) on all pairs and +0.033 (+0.001 to +0.052) on clean pairs. v3 was added after the v5 decision, for reference only.
- v4's `calibrated_probability` matched reality on repositories it had never seen: 30.0% predicted on average, 29.5% observed.

| Predicted by v4 | Pairs | Average prediction | Really conflicted |
|---|---:|---:|---:|
| 0 to 5% | 1,280 | 2.4% | 2.9% |
| 5 to 10% | 431 | 7.1% | 9.0% |
| 10 to 20% | 466 | 14.7% | 16.3% |
| 20 to 40% | 668 | 29.3% | 26.5% |
| 40 to 60% | 451 | 49.0% | 46.1% |
| 60 to 80% | 400 | 71.7% | 68.5% |
| 80 to 100% | 492 | 86.5% | 86.2% |

On clean pairs above 60% v4 is too sure of itself: 67% predicted, 57% observed (131 pairs).

### Cross-validation promised more than the test delivered

| Average precision | v4 | v5 | Gain |
|---|---:|---:|---:|
| Cross-validation, all pairs (22,025 pairs, 97 owners) | 0.742 | 0.776 | +0.034 |
| Cross-validation, clean today | 0.484 | 0.564 | **+0.081** |
| Sealed test, all pairs | 0.753 | 0.776 | +0.023 |
| Sealed test, clean today | 0.441 | 0.452 | **+0.012** |

- Chance alone does not explain it. Of 2,000 random draws of 22 development owners, only 0.1% showed a gain this small.
- No fault was found in the sealed data: none of the 271 signals differed clearly between development and sealed repositories, and all 22 repositories were complete.
- The most likely reason is that dozens of design choices were made on the same development owners, which makes cross-validation optimistic even when every fold is separated by owner. This was not proven.
- v5 was better on clean pairs in 9 repositories and worse in 11 (one tie, one without conflicts). The clearest gains were in large ones (pip, minikube, yii2), the losses mostly in small ones (activeadmin, guzzle, phoenix, video.js).

## What was examined for v5

| Aspect | Finding |
|---|---|
| Problem definition | Kept. "Will these branches conflict when merged?" is useful mainly for pairs that are clean today, so that group became a test condition of its own. |
| Data | 31 new development repositories were added (101 used in total). Two methods of replaying merges agree on 99.2% of the labels. Merges made inside pull requests helped as extra training rows. Squash and rebase merges leave no two branches to replay, so they remain uncovered. |
| Features | 141 new signals: how the same two lines merged before, how the repository's own merges ended, who works where, files that change together, and trial merges against other open pull requests. The repository's own history mattered most (without it, average precision on clean pairs fell from 0.551 to 0.522 in an early check on 60 owners). |
| Modelling | Boosted trees stayed best. A file-level model, a neural network, a linear partner and other tree settings gave no gain. |
| Learning from each repository | Correcting the score with the last 50 finished merges gave a small gain (+0.007 in cross-validation, +0.006 in the test). |
| Error analysis | In a sample of 195 later conflicts, the source branch had touched the conflicting file at the halfway point in 38% of the cases. In the rest, the edit that causes the conflict did not exist yet on that side. |
| Decisions | v5 had risk levels low, uncertain and high. In the test, "low" pairs conflicted in 7.5% of the cases instead of the intended 5%, "high" pairs in 73.6% instead of 75%. |
| Evaluation | Owners kept apart, model frozen by hash, one sealed test, whole owners resampled. A leak check that hid other people's work of the last day changed little (0.707 to 0.702). |
| Explainability | v5 can name reasons in plain sentences, with the effect of each on the score. This is kept with the candidate, not in the app. |
| Robustness | If v5 cannot read a repository in time, v4 answers and says so. Tested. |
| Speed | v4 answers in 5 to 13 seconds on rails, moby and pandas. On nodejs/node it took 80 seconds the first time and 39 the second, so the app's 60 second limit can be hit. v5 needed 12 to 66 seconds on five very large repositories, and 168 on nodejs/node the first time (measured while another job was running). |

### Tried and dropped

- File-level model that scores each file and combines the results: no gain on 60 owners.
- Neural network, linear partner model, other tree sizes: no gain.
- Richer models learned per repository: no gain over the simple correction.
- A model trained only on repositories with pull request data: worse than v4 on an ordinary clone. Fixed by also training on rows without that data.
- `bitcoin/bitcoin` and `git/git` were left out of v5 training because working out their signals took too long on the laptop. This was decided before any result with their v5 signals was seen.

### What limits any model here

Many later conflicts come from edits nobody has made yet at prediction time. A model can estimate how likely they are, but it cannot see them. More signals about the past brought large gains in cross-validation and little on new repositories. The next real step is different data: teams that record what happened after each warning, and squash or rebase workflows.

## Is it production ready?

**Yes as an advisory warning in a pilot. No as an automatic gate.**

| Use | Verdict |
|---|---|
| Sort open branches by risk so that a person looks at the riskiest first | Safe |
| Show `calibrated_probability` as a rough chance of a conflict | Safe for open-source style repositories with merge commits |
| Suggest an early sync with the target branch | Safe, a wrong alarm costs little |
| Block or approve merges automatically | Unsafe: on currently clean pairs about 6 in 10 alerts are false and 4 in 10 later conflicts are missed |
| Treat a low score as proof that a merge will be clean | Unsafe |
| Judge developers or teams | Unsafe, never tested for this |
| Squash or rebase workflows, private company repositories | Unknown, no evidence |

Missing evidence: a pilot with real teams, private repositories, squash and rebase workflows, meaning conflicts (code that merges but breaks), and behaviour over time.

### Running it over time

- **Watch:** save each score and what happened at the merge. Compare the average `calibrated_probability` with the real conflict rate every 200 finished merges.
- **Drift:** if the two differ by more than 10 percentage points, or average precision falls below that of the "same lines" rule, stop trusting the score for that repository.
- **Retrain:** add the new repositories to the development table, run the training script, and test once on owners nobody has used. The 22 repositories above are now used and cannot serve as a sealed test again.
- **Go back:** v3 is kept in `model/v3/`; the steps are in the main README.

None of this monitoring is built into the app yet.

## Reproduce

- `python training_v4/train_v4.py` rebuilds the active model and prints its two original test results.
- `python training_v5/reproduce.py` rebuilds the v5 candidate and repeats the comparison above. With `--score` it only scores.
- Full results: `v5_sealed_evaluation.json`. Rule and repository list: `protocol_v5.json`. Hashes recorded before the test: `frozen_model_v5.json`.

---

# The earlier v4 report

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

# ConflictRadar offline pipeline

All project data and generated artifacts live under `D:\ConflictRadar-Corpus`.

## Run

Use the Windows account that owns the cloned repositories.

```powershell
python D:\ConflictRadar-Corpus\pipeline\test_pipeline.py
python D:\ConflictRadar-Corpus\pipeline\mine.py --output run-v1 --workers 3
python D:\ConflictRadar-Corpus\pipeline\train.py --run run-v1
python D:\ConflictRadar-Corpus\pipeline\audit.py --run run-v1
python D:\ConflictRadar-Corpus\pipeline\predict.py --model D:\ConflictRadar-Corpus\training\run-v1\model\conflictradar.joblib --request D:\ConflictRadar-Corpus\training\run-v1\model\example_request.json
```

`pilot-v1` is a small engineering smoke test only. Its scores must not be reported as the project benchmark. `run-v1` processes the entire deduplicated corpus. Mining writes atomic 32-case checkpoints and resumes completed batches. Changed mining code or parameters require a new run name; the source hash is recorded in config.json. Model training does not resume partial model fitting.

## Artifacts

- `training/run-v1/outcomes.jsonl`: parent pairs, reconstructed labels, Git output tree IDs, conflicted paths and unknown/error evidence.
- `training/run-v1/features.jsonl`: eligible early snapshots, labels, observation provenance, feature vectors and baseline predictions.
- `training/run-v1/split_audit.json`: owner-family and shared-commit audit, frozen repository splits and deduplication counts.
- `training/run-v1/mining_summary.json`: exclusions, class counts and snapshot counts by split.
- `training/run-v1/evaluation.json`: both-class metrics, all baseline comparisons, currently-clean subset, per-repository results, calibration and exploratory uncertainty.
- `training/run-v1/BENCHMARK.md` and `benchmark.png`: readable findings and plot.
- `training/run-v1/model/`: research candidate, schema and inference example.
- `training/run-v1/data_validation.json`: independent modern-Git replay checks and feature/inference parity.
- `training/run-v1/progress/`: live per-repository progress during mining.

## Observation and feature contract

Branch A is the target-side ancestor and branch B is the source-side ancestor. Keep this convention in the future service. Observation times are retrospectively defined at 25%, 50% and 75% of the source lifetime from a selected best common ancestor. At each common time cutoff, walk each parent's first-parent ancestry to a commit whose entire reachable ancestry has no later commit timestamp. The source must not be its final tip. Both observed branches must diverge beyond their observed merge base. These are reconstruction rules, not claims about actual GitHub branch creation or push times.

The model receives only the numeric allowlist in engine.FEATURES. It never receives repository names, commit IDs, snapshot fractions, eventual merge times, time remaining until merge, or future labels/history. Cumulative commit churn sums additions/deletions against each unique commit's first parent. Feature diffs use zero context and handle renames as delete/add. Author identities are used transiently to count set overlaps; identities are not exported as features.

Feature extraction selects one best merge base using pinned libgit2. Label replay uses native Git's complete merge machinery with rename detection. These are intentionally documented feature/label implementations; do not claim exact replication of a research paper's entire feature set. The original five SRS feature families are implemented. Prior-conflict frequency and merge-order proximity are deferred until historical availability can be established without leakage.

## Evaluation contract

Primary training uses one 50% row per merge. Whole repositories and owner families stay in one split. The audit also joins repositories if they share any captured commit. Parent pairs are deduplicated before model development. Validation chooses tree settings and the F1 threshold; test repositories never choose model settings. All baselines see the same eligible rows as the model. Empty/single-class metrics are undefined rather than invented. The model without the current-conflict feature is an ablation. Results on currently-clean pairs distinguish future warning from present-state detection.

The artifact is a research candidate. No GitHub App, live alerts, automated merging, cloud deployment or retraining promotion is performed. Model probabilities are not separately calibrated. The product's default alert threshold is not changed by this offline experiment.

## Requirements status

FR1.2 through FR1.5 and FR2.1 through FR2.5 are implemented for offline evaluation, subject to the measured checks and limitations in the benchmark. FR1.1 now has GitHub REST provenance sampling: one pinned historical merge per repository across all 42 repositories matched local commit, parent and tree IDs. Bulk acquisition still uses native Git over HTTPS; full API-based enumeration is not claimed. Modern replay agreement and synthetic outcomes can be checked automatically, but the requirement to match documented historical developer outcomes still requires external evidence. Do not mark that external-evidence acceptance criterion passed on the basis of replay alone.

The pipeline runs on CPU and uses no dedicated hardware. It executes no cloned project code or hooks and does not update cloned refs. Temporary replay objects are kept separately under work/. License texts remain with the acquired corpus. Planning targets of 50,000 usable cases and 3,000 conflicting cases are diagnostics, not guarantees; raw candidate counts cannot satisfy them by themselves.

## Compatible performance revision

run-v1/checkpoint_compatibility.json records a cache-only implementation revision, the previous and current source hashes, hashes of retained checkpoints, and exact equality on all 202 pilot vectors. The original source is retained in source-before-optimization/. Six synthetic correctness tests also passed after the revision. Feature definitions and model-selection rules were unchanged.


## Replay cache

`graph_cache.py` writes native Git commit-graph indexes into `work/replay-objects/` for the larger remaining repositories. These auxiliary caches do not change captured refs or feature definitions. Each cache is verified against its object database; `training/run-v1/commit_graph_cache.json` records verification and ref equality. `graph_parity.py` compares cached and uncached replay output trees and labels on sampled cases; results are in `commit_graph_parity.json`. The final independent audit remains required.

`finalize.py` updates the root status and archives the completed pipeline source only after the full mining, training and independent audit artifacts pass its checks.

A second performance-only migration caches repeated merge-base lookups and checks the existing 2,000-commit branch cap before expanding net diffs. All 202 saved pilot vectors and observation metadata matched exactly, and six synthetic tests passed. Archived source and per-checkpoint hashes are in `training/run-v1/source-before-precheck-optimization/` and `precheck_checkpoint_compatibility.json`.

## Additional v2 research candidate

`training/run-v2/BENCHMARK.md` documents nested repository-family validation over 4,449 development cases and two explicit alert operating points. `pipeline/predict.py --operating-point balanced` selects the F1-oriented threshold; `--operating-point precision` selects the stricter F0.5 threshold. Specify the operating point when comparing candidates. The experimental v2 artifact defaults to precision, as fixed before diagnostic test evaluation.

The reused test comparison shows fewer false positives with both v2 settings, but recall decreases. In the currently-clean subset, balanced recall is 55.7%; precision recall is only 11.4%. The strict setting is unsuitable when the priority is broad early warning. These comparisons are diagnostic, not new external validation. V1 is preserved and no model is promoted to live alerts.

Nine tests and the v2 provenance/inference audit passed. Model, schema, protocol, nested predictions and archived sources are under `training/run-v2/`.

## V3 expansion and fresh evaluation

The corpus now includes 62 repositories. The original acquisition manifest and v1/v2 models remain preserved. See `expansion-v3/INVENTORY.md` and `expansion-v3/summary.json` for the additional histories and usable-case counts. The v3 model was frozen before conflict labels were generated for eight new evaluation families; results are in `training/run-v3/BENCHMARK.md`. The v3 default is balanced, with an optional precision threshold. Independent audit passed; the artifact remains an unpromoted research candidate.

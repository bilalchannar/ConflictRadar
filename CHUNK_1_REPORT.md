# ConflictRadar — Chunk 1 Report

**Status: COMPLETE.** Python 3.13 was installed side-by-side with Python 3.14, the pinned dependencies were installed into `.venv`, the frozen model loaded, a real local prediction completed, and all 9 included tests passed. The original model, extractor, prediction script, schema, and ZIP were not modified.

## 1. Project folder structure

The original `ConflictRadar-v3-handoff-complete.zip` was extracted to `ConflictRadar\` and remains unchanged.

```text
ConflictRadar\
  .gitignore
  README.md
  CHUNK_1_REPORT.md
  data\
    development_features.jsonl
    nested_predictions.jsonl
  docs\
    FRIEND-HANDOFF.txt
    README.md
  evaluation\
    BENCHMARK.md
    data_validation.json
    development_evaluation.json
    fresh_evaluation.json
    frozen_model.json
    protocol.json
  model\
    conflictradar.joblib
    example_request.json
    example_responses.json
    expected_example.json
    schema.json
  pipeline\
    audit.py
    audit_v3.py
    engine.py
    expand_v3.py
    feature_dictionary.json
    finalize.py
    finalize_v3.py
    graph_cache.py
    graph_parity.py
    mine.py
    predict.py
    requirements.txt
    status_v3.py
    supplement_v3.py
    test_pipeline.py
    test_selection.py
    train.py
    train_v2.py
    train_v3.py
  protocols\
    all-repositories.json
    ancestry_audit.json
    manifest.json
    original-selection-42.json
    protocol.json
    README.md
  testdata\
    prediction-fixture.git\       (bare local Git repository)
    prediction_request.json
  prediction_test_output.json
  .venv\                           (Python 3.13; ignored)
  work\                            (empty; ignored scratch directory)
```

The top-level README and `docs\README.md` describe setup, inference, offline mining/training, evaluation boundaries, and artifact paths. `docs\FRIEND-HANDOFF.txt` states that the handoff ran on Python 3.13, warns not to change `pipeline\engine.py`, and notes that raw Git clones are not included. `protocols\README.md` describes the acquisition and fresh-evaluation protocol.

Important files:

- `model\conflictradar.joblib`: frozen serialized v3 model bundle.
- `model\schema.json`: ordered feature names, thresholds, default operating point, and extractor hash.
- `model\example_request.json`: repository path, two commit IDs, and observation timestamp for the documented example.
- `model\example_responses.json` and `model\expected_example.json`: saved reference outputs; they are not a prediction run on this machine.
- `pipeline\predict.py`: command-line inference and output serialization.
- `pipeline\engine.py`: shared feature extraction and native Git merge replay.
- `pipeline\feature_dictionary.json`: meanings of the feature fields and metadata-only fields.
- `pipeline\requirements.txt`: pinned Python package dependencies.
- `pipeline\train.py`, `train_v2.py`, `train_v3.py`: training, candidate selection, and evaluation logic; training was not run.
- `pipeline\test_pipeline.py`, `test_selection.py`: synthetic pipeline/selection tests; all 9 tests were run and passed.
- `pipeline\mine.py`, `expand_v3.py`, `supplement_v3.py`, `audit.py`, `audit_v3.py`, `graph_cache.py`, `graph_parity.py`, `status_v3.py`, `finalize.py`, `finalize_v3.py`: corpus mining, expansion, audit, cache/parity, status, and finalization helpers. These are not needed for a model-only prediction.
- `data\development_features.jsonl`, `data\nested_predictions.jsonl`: development feature rows and nested predictions; they do not contain the raw local Git repositories needed by inference.
- `evaluation\*.json` and `evaluation\BENCHMARK.md`: frozen model metadata, validation/provenance checks, and evaluation summaries.
- `protocols\*.json`: repository selection, acquisition metadata, ancestry audit, and protocol records.
- `testdata\prediction-fixture.git`: disposable bare test repository with a base commit and two diverged commits that conflict on `conflict.txt`.
- `testdata\prediction_request.json`: valid request using the fixture's two full commit SHAs and an observation timestamp after both commits.
- `prediction_test_output.json`: actual response saved by the successful `pipeline\predict.py` run.
- `.gitignore`: excludes `.venv/` and `work/`.

## 2. Model architecture and algorithm

The v3 artifact uses scikit-learn's `HistGradientBoostingClassifier`, wrapped in the bundle stored at `model\conflictradar.joblib`. The training code specifies `max_iter=150`, `learning_rate=0.06`, `early_stopping=False`, `min_samples_leaf=20`, `l2_regularization=1`, and `random_state=20261031`; v3 selected `max_leaf_nodes=7` and `class_weight=null`.

The trained estimator is stored at `model\conflictradar.joblib`. This identifies the algorithm from the trainer and evaluation metadata; **the serialized model could not be loaded in this session** because the required Python runtime and isolated dependencies are not available.

## 3. The 25 input features

Feature order is defined in `pipeline\engine.py` and recorded in `model\schema.json`. The extractor computes the first 24 from the two observed commits and their merge base. The prediction script obtains the 25th with a native Git replay.

1. `files_a` — changed paths on target branch A relative to the observed merge base.
2. `files_b` — changed paths on source branch B relative to the observed merge base.
3. `shared_files` — paths changed on both branches.
4. `file_jaccard` — shared changed paths divided by the union of changed paths.
5. `overlap_hunk_pairs` — overlapping pairs of zero-context diff hunks on shared paths.
6. `line_overlap_files` — shared paths with at least one overlapping hunk pair.
7. `net_added_a` — lines added on A relative to the merge base.
8. `net_deleted_a` — lines deleted on A relative to the merge base.
9. `net_added_b` — lines added on B relative to the merge base.
10. `net_deleted_b` — lines deleted on B relative to the merge base.
11. `shared_net_churn` — additions plus deletions across both branches' shared paths.
12. `commits_a` — unique commits reachable from A but not the merge base.
13. `commits_b` — unique commits reachable from B but not the merge base.
14. `authors_a` — distinct normalized author identifiers on A's unique commits.
15. `authors_b` — distinct normalized author identifiers on B's unique commits.
16. `shared_authors` — number of author identifiers common to both sides.
17. `author_jaccard` — common authors divided by the author-set union.
18. `commit_churn_a` — additions and deletions against each unique A commit's first parent.
19. `commit_churn_b` — additions and deletions against each unique B commit's first parent.
20. `shared_commit_touches` — unique-commit path-change occurrences touching shared paths.
21. `file_type_count` — distinct lowercase path suffixes across both sides; extensionless paths count as one type.
22. `binary_files` — binary changed-path occurrences across both sides.
23. `divergence_hours` — observation time minus merge-base committer time, in hours.
24. `last_commit_gap_hours` — absolute difference between observed branch-tip committer times, in hours.
25. `snapshot_conflict` — native Git replay label: 0 for clean, 1 for conflict; unavailable replay results are rejected.

Author identities are counted transiently and are not exported as features. Renames are represented as delete/add in feature diffs. The dictionary also identifies `prior conflict frequency` and `merge-order proximity` as not implemented.

## 4. Prediction pipeline workflow

1. The request supplies `repository_path`, `branch_a`, `branch_b`, and `observed_at` (Unix epoch seconds).
2. `predict.py` loads the bundle and checks its feature version/order and, when present, the SHA-256 of `engine.py`.
3. It requires two lowercase, full 40-character commit SHAs and opens the supplied local repository with `pygit2`.
4. The extractor selects a merge base using pinned libgit2, checks timestamp and divergence constraints, walks the two branch histories, and computes the features. The branch walk is capped at 2,000 commits per side.
5. Native Git `merge-tree` replay obtains the current-snapshot conflict label, which becomes `snapshot_conflict`.
6. The ordered 25-value vector is passed to the estimator's `predict_proba`; its conflict-class score is compared with the selected threshold.
7. The JSON result includes `risk_score`, `threshold`, `above_threshold`, `operating_point`, `risk_score_kind`, `operating_points`, `model_status`, all `features`, `shared_files`, `snapshot_conflict`, `observed_at`, and `feature_version`.

The README's example targets a local **bare clone**. A local Git repository containing both commit objects is required; GitHub API access is not used by this offline inference path. The source also invokes the native `git` executable for merge replay.

The score comes from `predict_proba`, but the project explicitly labels it `uncalibrated_model_score`. Do not interpret it as a calibrated probability. The default `balanced` threshold is `0.3268790762894316`; the optional `precision` threshold is `0.6064933025812974`. A score equal to or above the selected threshold sets `above_threshold=true`. The frozen evaluation protocol says the balanced threshold was selected by development F1 and precision by development F0.5.

## 5. Python version and dependencies

The handoff specifies **Python 3.13**. The pinned dependencies in `pipeline\requirements.txt` are:

```text
scikit-learn==1.8.0
numpy==2.4.2
joblib==1.5.3
matplotlib==3.11.2
pygit2==1.20.1
```

Python 3.13.17 was installed per-user alongside Python 3.14.10. `py --list` reports both versions; the default `python --version` remains 3.14.10, and the project environment was explicitly created with `py -3.13`.

The `.venv` interpreter is Python 3.13.17. All five direct dependencies were imported and their installed versions verified:

| Package | Installed version |
|---|---:|
| scikit-learn | 1.8.0 |
| numpy | 2.4.2 |
| joblib | 1.5.3 |
| matplotlib | 3.11.2 |
| pygit2 | 1.20.1 |

`pygit2` reports libgit2 1.9.7. Native Git is `2.56.1.windows.1`. `python -m pip check` returned `No broken requirements found.`

## 6. Environment setup commands

The actual setup used:

```powershell
winget install --id Python.Python.3.13 --exact --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pipeline\requirements.txt
```

Python 3.13.17 was installed side-by-side; Python 3.14.10 was retained as the default. `.gitignore` contains `.venv/` and `work/`, so the virtual environment and generated scratch are excluded.

Interpreter discovery before installation showed only Python 3.14. After installation, `py --list` showed both 3.14 and 3.13, and `py -3.13 --version` returned `Python 3.13.17`.

The required Python packages were installed only inside `ConflictRadar\.venv`; no global pip installation was used.

## 7. Model integrity and compatibility checks

- Model file exists. SHA-256 matches `evaluation\frozen_model.json`: `9b2f6276b57749d9ecc9c54f2dc0308fd20d0b5bbbe050b9108732f7b4b54d5f`.
- Feature schema hash matches frozen metadata: `4a91a0ad80a81cfdfc2d2898d57407b5ef7296cc2b26ffa2e7c110d3f64614cd`.
- `pipeline\engine.py` SHA-256 matches the expected extractor hash in the schema/protocol: `3cb3a2c1433904750f965173f7707554f977f1b633ca8d134c19eecd79c30021`.
- `pipeline\train_v3.py` and `pipeline\train_v2.py` hashes match their recorded trainer/helper hashes.
- `evaluation\protocol.json` SHA-256 matches the frozen protocol hash.
- The engine's declared feature version is `1.0.0`; its ordered 25-feature list matches the model schema.
- `joblib.load` succeeded in the Python 3.13 venv. The loaded estimator class is `sklearn.ensemble._hist_gradient_boosting.gradient_boosting.HistGradientBoostingClassifier`; the bundle version is `1.0.0`.
- All required package imports and versions were verified, and `pip check` passed.
- The actual `predict.py` run also loaded the model, passed the extractor/schema checks, generated 25 features, and completed prediction.
- No source, schema, model, or ZIP files were changed.

## 8. Exact prediction test command

The actual successful command, run from the project root using the Python 3.13 venv, was:

```powershell
Get-ChildItem Env: | Where-Object { $_.Name -match '^GIT_CONFIG_(COUNT|KEY_\d+|VALUE_\d+)$' } | ForEach-Object { Remove-Item -LiteralPath ('Env:' + $_.Name) }
.\.venv\Scripts\python.exe pipeline\predict.py --model model\conflictradar.joblib --request testdata\prediction_request.json --operating-point balanced --output prediction_test_output.json
```

The first line removes only the VS Code-injected Git config environment entries from this PowerShell process; the next line is the original prediction script invocation.

The fixture repository is `testdata\prediction-fixture.git`. The request uses branch A `5072d31ccbe1665957dc31aacf0852f6ad3c73c8`, branch B `76c89134917dfc7b959b3b554257aba3c4be8709`, and `observed_at` `1796907411`. Native Git confirmed both inputs resolve to commit objects.

## 9. Actual prediction output

The actual response was saved to `prediction_test_output.json`:

```json
{
  "risk_score": 0.3412210080284825,
  "threshold": 0.3268790762894316,
  "above_threshold": true,
  "operating_point": "balanced",
  "risk_score_kind": "uncalibrated_model_score",
  "operating_points": {
    "balanced": {
      "threshold": 0.3268790762894316,
      "above_threshold": true
    },
    "precision": {
      "threshold": 0.6064933025812974,
      "above_threshold": false
    }
  },
  "model_status": "research_candidate",
  "features": {
    "files_a": 1,
    "files_b": 1,
    "shared_files": 1,
    "file_jaccard": 1.0,
    "overlap_hunk_pairs": 1,
    "line_overlap_files": 1,
    "net_added_a": 1,
    "net_deleted_a": 1,
    "net_added_b": 1,
    "net_deleted_b": 1,
    "shared_net_churn": 4,
    "commits_a": 1,
    "commits_b": 1,
    "authors_a": 1,
    "authors_b": 1,
    "shared_authors": 1,
    "author_jaccard": 1.0,
    "commit_churn_a": 2,
    "commit_churn_b": 2,
    "shared_commit_touches": 2,
    "file_type_count": 1,
    "binary_files": 0,
    "divergence_hours": 0.06666666666666667,
    "last_commit_gap_hours": 0.016666666666666666,
    "snapshot_conflict": 1
  },
  "shared_files": [
    "conflict.txt"
  ],
  "snapshot_conflict": 1,
  "observed_at": 1796907411,
  "feature_version": "1.0.0"
}
```

The score is an uncalibrated model score, not a calibrated probability. It exceeds the balanced threshold, so `above_threshold` is true. The output contains all 25 expected features and the shared file.

## 10. Errors and next steps

- Before setup, `py --list` showed only Python 3.14. Python 3.13.17 was installed per-user alongside it; 3.14 remains installed and remains the default interpreter.
- The bundled example repository is not included, so a local bare fixture was created with two divergent commits that conflict on the same line. Its request uses real commit SHAs and a valid observation timestamp.
- The first prediction attempt failed with `ValueError: Snapshot replay unavailable: fatal: cannot use bare repository 'E:/Final Year Project/Implementation/ConflictRadar/testdata/prediction-fixture.git' (safe.bareRepository is 'explicit')`. VS Code had injected `safe.bareRepository=explicit` through `GIT_CONFIG_*` variables. Those host-injected variables were removed only from the prediction process environment, allowing the project's existing isolated Git invocation to run; no source files were changed.
- A fixture-generation command initially used the workspace root as its working directory. The generated repository/request were moved into `ConflictRadar\testdata`, the unintended workspace-root `testdata` directory was removed, and the request path was corrected and verified.
- The 9 included tests passed. Generated read-only Git scratch directories were cleaned from the ignored `work\` directory after tests.
- The successful prediction emitted no Python warnings or errors.

## 11. Current model limitations

- This is documented as an unpromoted research candidate, not an automatic merge blocker.
- Scores are uncalibrated.
- Evaluation is based on historical native Git merge replays, not independently verified historical developer conflict outcomes.
- The fresh evaluation is small and described as a convenience sample; the handoff reports 2,047 cases from seven repositories with eligible data.
- The model requires local Git history and rejects unsupported snapshots, including cases with future ancestry, no two-sided divergence, unavailable replay, or more than 2,000 unique commits on a branch.
- Prior-conflict frequency and merge-order proximity are not implemented.

## 12. Chunk 1 completion status

**Complete.** Python 3.13.17 and the exact pinned dependencies are installed in the project-local `.venv`; all imports and versions were checked, and `pip check` passed. The model loaded and passed its recorded integrity checks. A real prediction ran through the unchanged extractor and model against two valid commits in a local bare Git repository, returned all 25 features, and was saved to `prediction_test_output.json`. All 9 included pipeline and selection tests passed. No Chunk 2 work was started.

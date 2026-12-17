# ConflictRadar GitHub Repository Demonstration

## Status

**Partially verified; end-to-end dashboard/database verification is blocked.**

The four public repositories were mirrored with their real Git histories. The selected branch pairs below were run through the existing `pipeline/predict.py` prediction function and trained model. The model, feature extractor, schema, and default threshold were not changed.

The PostgreSQL service configured at `127.0.0.1:60049` is not accepting connections. Therefore, no database records were inserted or deleted, backend integration tests could not pass, and the dashboard could not be run against the live API. No dashboard screenshots were captured.

## Prediction results

All scores are **uncalibrated model scores**, not calibrated probabilities. Predictions used model version `1.0.0`, operating point `balanced`, threshold `0.3268790762894316`, and observation timestamp `1797421408` (Unix seconds).

| Repository | Selected branch A (commit) | Selected branch B (commit) | Merge base | Score | Threshold | Decision / UI category |
|---|---|---|---|---:|---:|---|
| [pallets/flask](https://github.com/pallets/flask) | [`automatic-options`](https://github.com/pallets/flask/tree/automatic-options) (`a82e942870b6472bb40017349cca772c242eb1ad`) | [`main`](https://github.com/pallets/flask/tree/main) (`49943b5a94413a530761350f04e896f76e8d620e`) | [`d8eaaba824655046958d1a97f11780de460c3271`](https://github.com/pallets/flask/commit/d8eaaba824655046958d1a97f11780de460c3271) | `0.3006754616` | `0.3268790763` | Below threshold / **NEAR THRESHOLD** |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | [`bump-python-to-3.11-for-dev-dependencies`](https://github.com/fastapi/fastapi/tree/bump-python-to-3.11-for-dev-dependencies) (`425bb891c18f48aea52f3ccb6fab5621836c4c69`) | [`translate-de-add-missing-3f9149da`](https://github.com/fastapi/fastapi/tree/translate-de-add-missing-3f9149da) (`9de3b22fa313c8a72dbd04111608464f15666f05`) | [`9653034b8d459607a4b7f761e6c23a6f287fa5fa`](https://github.com/fastapi/fastapi/commit/9653034b8d459607a4b7f761e6c23a6f287fa5fa) | `0.1770435554` | `0.3268790763` | Below threshold / **SAFE** |
| [encode/httpx](https://github.com/encode/httpx) | [`add-socket-options-to-client`](https://github.com/encode/httpx/tree/add-socket-options-to-client) (`f88fa846d9eb82fa55acc1965459a4a488c5938a`) | [`limit-supported-codecs`](https://github.com/encode/httpx/tree/limit-supported-codecs) (`4a29723dd93d838ecba06082e6a0aab794d9d7dd`) | [`12be5c44caa7a34bfe19f82eace5150ddeba2612`](https://github.com/encode/httpx/commit/12be5c44caa7a34bfe19f82eace5150ddeba2612) | `0.5330709733` | `0.3268790763` | Above threshold / **HIGH RISK** |
| [psf/requests](https://github.com/psf/requests) | [`init_level_types`](https://github.com/psf/requests/tree/init_level_types) (`35ba878a7266b02bd392db1d57f7d06dc2ec71be`) | [`update-3.0`](https://github.com/psf/requests/tree/update-3.0) (`190a68550ac2172d9651470558f90cb6b754d065`) | [`56971482af7ff5d2b0ea9b0908eb90a1369b57a3`](https://github.com/psf/requests/commit/56971482af7ff5d2b0ea9b0908eb90a1369b57a3) | `0.8029864394` | `0.3268790763` | Above threshold / **HIGH RISK** |

The FastAPI, HTTPX, and Requests results fall in their requested score bands. Flask's lowest score among its four valid, two-sided divergent branch-pair candidates was `0.3006754616`; its requested `0.08–0.15` band was not naturally reached. It is below the model threshold, but the UI's existing classification rule calls it **NEAR THRESHOLD**, not SAFE.

## Scenario evidence

The production predictor generated all 25 features for each selected pair. Relevant measured evidence:

| Repository | Shared files | Overlap hunk pairs | Native snapshot replay | Interpretation |
|---|---:|---:|---|---|
| Flask | 4 | 0 | No conflict | Changes touch `src/flask/app.py`, `src/flask/cli.py`, `src/flask/sansio/app.py`, and `tests/test_basic.py`; the extractor found no overlapping hunks. |
| FastAPI | 0 | 0 | No conflict | The selected branch changes were independent by the extractor's shared-file and overlap measures. |
| HTTPX | 1 | 4 | Conflict | Both branches touch `httpx/_utils.py`; native replay reports a conflict for that file. |
| Requests | 16 | 150 | Conflict | The selected branches have broad shared edits; replay reported conflicts in `HISTORY.rst`, `requests/__version__.py`, `requests/adapters.py`, `requests/auth.py`, `requests/compat.py`, `requests/utils.py`, `src/requests/api.py`, `src/requests/cookies.py`, `src/requests/exceptions.py`, `src/requests/models.py`, `src/requests/sessions.py`, and `tests/test_requests.py`. |

“Native snapshot replay conflict” is the result of the application's Git merge replay for these pinned commits. It is not a claim that the historical GitHub pull request had a merge conflict.

Commit-to-pull-request lookups found:

- Flask `automatic-options`: [PR #5918](https://github.com/pallets/flask/pull/5918), open. No historical merge-conflict claim is made.
- FastAPI: no associated pull request was returned for either selected commit.
- HTTPX: [PR #3587](https://github.com/encode/httpx/pull/3587) and [PR #2896](https://github.com/encode/httpx/pull/2896), both open. Their association does not establish a historical merge conflict.
- Requests `update-3.0`: [PR #4120](https://github.com/psf/requests/pull/4120), merged; its merge commit is [`f3cdbcb86d9535f054f56d937e29293cebc3c55d`](https://github.com/psf/requests/commit/f3cdbcb86d9535f054f56d937e29293cebc3c55d). The PR description calls the merge difficult, but that alone does not prove a conflict occurred.

## Feature schema and prediction output

The unchanged 25-feature schema is:

`files_a`, `files_b`, `shared_files`, `file_jaccard`, `overlap_hunk_pairs`, `line_overlap_files`, `net_added_a`, `net_deleted_a`, `net_added_b`, `net_deleted_b`, `shared_net_churn`, `commits_a`, `commits_b`, `authors_a`, `authors_b`, `shared_authors`, `author_jaccard`, `commit_churn_a`, `commit_churn_b`, `shared_commit_touches`, `file_type_count`, `binary_files`, `divergence_hours`, `last_commit_gap_hours`, `snapshot_conflict`.

The chosen pairs were evaluated with the existing `predict(model_path, request, "balanced")` function using their real 40-character commit IDs and the timestamp above. Each returned 25 features, shared-file details, replay result, model version, threshold, and `above_threshold` decision. The automated ML test also passed against the public repository mirrors.

## API and database state

The implemented analysis request is `POST /api/analysis`:

```json
{
  "repositoryId": "httpx",
  "branchA": "add-socket-options-to-client",
  "branchB": "limit-supported-codecs",
  "threshold": 0.3268790762894316
}
```

`threshold` is optional; the server uses the balanced model threshold when omitted. The response includes repository identity and URL, selected branch names and commit SHAs/links, score, selected threshold, decision, model details, features, shared files, and replay status. `conflict_analyses` already stores the selected threshold and prediction details; no schema migration was needed.

**No database changes occurred in this run.** PostgreSQL refused connections at `127.0.0.1:60049`, so existing history was not inspected or deleted and no new analysis rows were saved. The API-to-database behavior and history display remain unverified until the configured database is available.

## Files changed

Created:

- `scripts/setup-github-repositories.ps1`
- `backend/tests/helpers/repository-scenarios.js`
- `frontend/src/components/AnchoredMenu.jsx`
- `GITHUB_DEMO_REPORT.md`

Modified:

- `.gitignore`, `README.md`
- `backend/src/config.js`, `backend/src/services/git.service.js`, `backend/src/services/analysis.service.js`
- `backend/tests/atc-backend-api.test.js`, `backend/tests/atc-postgres.test.js`, `backend/tests/atc-error-handling.test.js`
- `frontend/src/App.jsx`, `frontend/src/components/AnalysisDetails.jsx`, `frontend/src/components/AnalysisForm.jsx`, `frontend/src/components/BranchPanel.jsx`, `frontend/src/components/BranchSelect.jsx`, `frontend/src/components/Icon.jsx`, `frontend/src/components/HistoryList.jsx`, `frontend/src/components/RepositoryOverview.jsx`, `frontend/src/index.css`, `frontend/tests/e2e/automated.spec.js`
- `pipeline/test_automated_suite.py`

The trained model and `pipeline/engine.py` / `pipeline/predict.py` were not modified. The local mirror directory is ignored by Git.

## Verification

Passed:

- Four local bare mirrors and their public origins/branch refs were verified.
- The production predictor ran on one selected pair per repository; all produced finite scores and 25 features.
- `pipeline/test_automated_suite.py -v` passed, including model/schema/extractor integrity and real mirror predictions.
- Backend build and frontend production build passed.
- Repository metadata API smoke check passed without requiring PostgreSQL.
- PowerShell mirror setup script parsed successfully.

Blocked or failed because PostgreSQL is unavailable:

- Backend automated tests: `0/9` passed; setup failed with `ECONNREFUSED 127.0.0.1:60049`.
- Frontend Playwright tests: the API web server exited before tests started with the same connection error.
- API health and repository-list runtime probes could not start for the same reason.
- Database persistence, history cleanup, live frontend/backend communication, and screenshots were not verified.

## Remaining work

Start the PostgreSQL instance configured for ConflictRadar, then rerun the backend and frontend suites, perform four analyses through `POST /api/analysis`, verify persisted rows and history, and capture the dashboard/dropdown screenshots. Flask remains outside its requested low-score band; no model or feature changes were made to force it.

The branch-pair search is post-hoc scenario selection for a demonstration, not an independent model evaluation. The project research manifest lists Flask and Requests in the training split, HTTPX in validation, and no FastAPI entry; treat these scores as illustrative model outputs, not evidence of generalization performance.

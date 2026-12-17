# ConflictRadar Four-Repository Demo Implementation Report

## 1. Scope and completion

The existing ConflictRadar model, feature extractor, Express API, PostgreSQL
schema, and React dashboard were extended in place. The four-repository demo,
configurable threshold workflow, persistence, browser flow, and all 18 existing
automated test cases have been verified. No backend restart performs data
cleanup.

## 2. Four local Git fixtures

Each fixture is a real bare Git repository with `main`, `source`, and `target`
branches. `main` is the shared base; analyses use the diverged `source` and
`target` tips. Their actual full commit IDs and default-threshold results are:

| Repository | Branch A (`source`) | Branch B (`target`) | Score | Threshold | Above threshold | Replay/shared-file result | Dashboard category |
|---|---|---|---:|---:|---|---|---|
| Safe Scenario - Independent Changes | `2a65379ad28cc282efbf5efc7b4302fd5b5c1021` | `b140ab292f9085c7cace00bc7a3de0e809e469e9` | 0.02865988768360534 | 0.3268790762894316 | No | No conflict; no shared files | SAFE |
| Safe Scenario - Separate Files | `ce79db9c947d51769bd99e5741f6fe49725be37d` | `402672927b8e3e5b3d2298c6b242c66b47b25511` | 0.02865988768360534 | 0.3268790762894316 | No | No conflict; no shared files | SAFE |
| Moderate Scenario - Related Code Changes | `3f7a52981d4f581569721f3fa405dde01bc1ccd3` | `5b82b766b1fcf1514675c2d0862dfc0c4b57ddc2` | 0.2672240932959894 | 0.3268790762894316 | No | Conflict; `src/policy.py` shared | SAFE |
| High-Conflict Scenario - Same-Line Changes | `3dff918f62d879785f81111f76882de7d47cf295` | `7b1a6b9fa35efe1ab75f69881651138f32ebddb1` | 0.290552049933377 | 0.3268790762894316 | No | Conflict; `src/settings.py` shared | NEAR THRESHOLD |

All four rows are persisted PostgreSQL analyses generated through the real API
and predictor. The result includes 25 extracted features and model version
`1.0.0`.

## 3. Model and prediction behavior

- The existing trained model remains `model/conflictradar.joblib`; it was not
  retrained or replaced.
- The model's existing balanced operating point and default threshold remain
  unchanged. The API reads the default (`0.3268790762894316`) from
  `model/schema.json`.
- `pipeline/engine.py` and the feature schema were not changed. The integrity
  suite confirms the extractor hash still matches the model bundle.
- The existing `pipeline/predict.py` accepts an optional numeric
  `--threshold`. It rejects non-finite values and values outside `[0, 1]`.
- The score is an **uncalibrated model score**, not a calibrated probability.
  The selected threshold changes only the decision:
  `above_threshold = risk_score >= threshold`.
- Each analysis response returns the selected threshold, its source
  (`model_default` or `custom`), the decision, model/operating-point metadata,
  all 25 features, shared files, snapshot conflict, and commit SHAs.
- The same selected threshold is stored in the existing SQL `threshold` column
  and in the prediction details, so historical rows retain their original
  decision boundary. No schema migration was needed.

Example request:

```json
{
  "repositoryId": "high-same-line-conflict",
  "branchA": "source",
  "branchB": "target",
  "threshold": 0.25
}
```

The response also contains repository and branch data, full commit SHAs,
analysis timestamp, `risk_score`, selected `threshold`, `above_threshold`,
`threshold_source`, operating point, model version/status, all feature values,
shared files, snapshot conflict status, and a nested `prediction` object. In
the real browser flow, the high-conflict fixture returned the same score
(`0.290552049933377`) with threshold `0.25`, and the API returned
`above_threshold: true`. This confirms that the threshold changes the decision,
not the model score. That was a test run; the final four persisted demo rows
use the model default.

## 4. Risk categories and measured limitation

The dashboard uses the shared `getRiskBand` helper: above threshold is
`HIGH RISK`; a below-threshold score within 0.05 of the threshold is
`NEAR THRESHOLD`; otherwise it is `SAFE`.

With the unchanged default threshold, neither conflict fixture is above
threshold. The related-code score is more than 0.05 below it and therefore
shows `SAFE`, despite native replay finding a conflict. The same-line fixture
is within 0.05 below it and shows `NEAR THRESHOLD`, not `HIGH RISK`. These are
the actual model outputs; scores were not altered to force the expected
categories. A custom threshold can change the decision as described above.

## 5. Analysis history cleanup and database changes

The one-time pre-demo cleanup deleted exactly **20 existing rows** from
`conflict_analyses` inside a transaction. The table was then verified empty.
No other table or pre-existing project data was deleted, and the cleanup is
not run during application startup.

Automated browser tests subsequently created five temporary custom-threshold
analysis rows; those test-only rows were removed by targeted ID/condition
checks. The final history contains exactly **four new real demo analyses**, one
for each repository, all using the model default threshold. The existing
database schema was retained. Fourteen `work/atc-clean-*` and
`work/atc-conflict-*` directories and the generated `frontend/test-results/`
folder were also removed after validation; these were test artifacts created
during this run.

The local ignored `backend/.env` PostgreSQL port was corrected from `55432` to
the active local cluster port `60049`; the database credentials were preserved
and not printed.

## 6. Dashboard and API changes

- The dashboard displays all four configured repositories, branch counts,
  latest saved scores/timestamps/thresholds, category labels, and a score versus
  threshold comparison. It displays no fabricated scores.
- The analysis form accepts a threshold from 0 to 1, shows the current value,
  validates empty/out-of-range input, and includes a reset-to-default action.
- Analysis details include repository and branch names, full commit SHAs, score,
  threshold and decision, model version/operating point, timestamp, all 25
  features, shared files, and snapshot conflict status.
- History is newest first and includes repository, branch pair, score,
  threshold, and category.
- Existing PostgreSQL persistence was extended through the current threshold
  column; there is no migration or startup cleanup.

## 7. Files created and modified

Created:

- `pipeline/create_demo_repositories.py`
- `testdata/demo-safe-independent.git/`
- `testdata/demo-safe-separate-files.git/`
- `testdata/demo-moderate-related.git/`
- `testdata/demo-high-risk.git/`
- `frontend/src/components/RepositoryOverview.jsx`
- `IMPLEMENTATION_REPORT.md`
- `frontend/.tsupgrader/runtime-validation/eval-plan.json`
- `frontend/.tsupgrader/runtime-validation/standalone-result.json`

Modified:

- Root docs/config: `README.md`, `.gitignore`
- Backend: `backend/.env` (local port only), `backend/.env.example`,
  `backend/src/config.js`, `backend/src/app.js`,
  `backend/src/services/git.service.js`,
  `backend/src/services/analysis.service.js`,
  `backend/src/services/prediction.service.js`
- Backend tests: `backend/tests/atc-backend-api.test.js`,
  `backend/tests/atc-postgres.test.js`,
  `backend/tests/atc-error-handling.test.js`
- ML interface/tests: `pipeline/predict.py`,
  `pipeline/test_automated_suite.py`
- Frontend: `frontend/src/App.jsx`, `frontend/src/index.css`,
  `frontend/src/components/AnalysisForm.jsx`,
  `frontend/src/components/AnalysisDetails.jsx`,
  `frontend/src/components/HistoryList.jsx`,
  `frontend/src/components/RiskPairList.jsx`,
  `frontend/src/utils/risk.js`,
  `frontend/tests/e2e/automated.spec.js`

The model file, `pipeline/engine.py`, model schema, and PostgreSQL schema were
not changed.

## 8. Verification results

| Validation | Result |
|---|---|
| Python model/integrity suite: `.venv\Scripts\python.exe pipeline\test_automated_suite.py -v` | 5 passed |
| Backend syntax/build: `npm run build` in `backend` | Passed |
| Backend API/PostgreSQL suite: `npm test` in `backend` | 9 passed |
| Frontend production build: `npm run build` in `frontend` | Passed |
| Frontend Playwright suite: `npm test` in `frontend` | 4 passed |
| Final dashboard/API comparison check: `npx playwright test -g "ATC-14"` | Passed |
| Standalone runtime validation plan | 7 of 7 assertions passed, including build, test, health, and repository-list checks |

The runtime-validation runner did not parse individual test counts from the
Node test output, but both test commands exited successfully; the direct test
runs above reported their counts. Expected negative-path error logs in the
backend tests verified invalid branch and missing-Python handling and did not
cause suite failures. Initial browser assertions were corrected to scope
repeated repository labels, wait for real branch data, and match the actual
validation messages; the final full browser suite passed. The first Python
test invocation used a module path that did not expose `pipeline/engine.py`;
invoking the test file directly fixed the command. npm also emitted a
non-blocking warning about the host's unknown `scripts-prepend-node-path`
config; it did not affect builds or tests.

## 9. Remaining limitations

- The model is a research candidate and its score is uncalibrated.
- The default-threshold output does not classify the conflicting same-line
  fixture as `HIGH RISK`; the recorded result is `NEAR THRESHOLD`.
- Snapshot conflict is a native Git replay signal and is not the same as a
  calibrated forecast of a developer-reported conflict.
- The fixtures are local demonstration repositories, not additional model
  training or evaluation data.

**Chunk status: Four-repository local demo and configurable-threshold workflow
implemented and verified.**

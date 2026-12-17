# ConflictRadar — Software QA and 30% Implementation Audit

**Audit date:** 2026-12-13  
**Audit type:** Read-only implementation and testing-gap audit  
**Evaluation target:** 30% FYP implementation scope

## 1. Audit Basis

This report uses the following project documents and evidence as its source:

- `E:\Final Year Project\ConflictRadar_Proposal_SRS.docx`
- `E:\Final Year Project\ConflictRadar_Project_Proposal.docx`
- `CHUNK_1_REPORT.md`
- `CHUNK_2_REPORT.md`
- `CHUNK_3_REPORT.md`
- Existing source code, test files, database schema, model artifacts and evaluation reports

No separate Software Scope Document was found inside or beside the project folder.

No application code or test files were modified during this audit.

---

## 2. Executive Summary

ConflictRadar is only partially implemented. The project contains a working local demonstration slice covering:

- Local configured repository selection
- Branch discovery
- Branch-pair validation
- Python ML prediction integration
- PostgreSQL persistence
- REST API retrieval
- React dashboard display
- Saved-analysis history and detail display

The complete product described in the approved documents is not implemented. The missing product areas include GitHub App and webhook integration, GitHub OAuth, push-triggered branch-pair scoring, pull-request comments/status checks, team management, analytics, mobile alerting, feedback outcome logging and scheduled retraining.

Overall 30% implementation status: **The core local ML/backend/dashboard path is largely demonstrable, but the GitHub-integrated 30% product scope is not complete.**

---

## 3. Existing Implementation Audit

### 3.1 ML and Model Pipeline

**Status: Partially functional**

Evidence:

- Trained model: `model/conflictradar.joblib`
- Feature schema: `model/schema.json`
- Feature extraction and Git replay: `pipeline/engine.py`
- Prediction interface: `pipeline/predict.py`
- Pinned dependencies: `pipeline/requirements.txt`
- Evaluation report: `evaluation/BENCHMARK.md`
- Pipeline tests: `pipeline/test_pipeline.py`
- Threshold/fold tests: `pipeline/test_selection.py`

The implementation:

- Loads the frozen model successfully.
- Validates model, feature and extractor compatibility.
- Computes the 25 documented features.
- Uses native Git merge replay to produce `snapshot_conflict`.
- Applies the balanced or precision threshold.
- Returns an uncalibrated model score.

The implementation does not currently:

- Mine repositories through the GitHub REST/GraphQL APIs.
- Perform automatic repository/branch discovery from GitHub.
- Implement repository-specific retraining.
- Implement the two baseline comparisons as live product features.

The proposal's stated XGBoost implementation is not the frozen model implementation. The existing frozen model uses `HistGradientBoostingClassifier`.

### 3.2 Backend

**Status: Partially functional**

Evidence:

- Express application: `backend/src/app.js`
- Configuration: `backend/src/config.js`
- Database pool: `backend/src/database.js`
- Git operations: `backend/src/services/git.service.js`
- Python process integration: `backend/src/services/prediction.service.js`
- Analysis persistence: `backend/src/services/analysis.service.js`
- Database schema: `backend/database/schema.sql`
- Backend tests: `backend/tests/api.test.js`

Implemented endpoints:

- `GET /api/health`
- `GET /api/repositories`
- `GET /api/repositories/:repositoryId/branches`
- `POST /api/analysis`
- `GET /api/analysis`
- `GET /api/analysis/:id`

The backend supports:

- One configured local bare repository.
- Real branch names and commit SHAs.
- Validation of same branches and invalid branch names.
- Real Python prediction execution.
- Prediction JSON validation.
- PostgreSQL persistence.
- Saved analysis retrieval.
- Prediction subprocess timeout handling.
- Child-process isolation from injected Git configuration variables.

The backend does not support:

- GitHub OAuth or authenticated requests.
- GitHub App installation.
- Push or pull-request webhooks.
- HMAC webhook verification.
- Discovery of arbitrary or remote active branches.
- Scoring every active branch pair.
- Pull-request comments or status checks.
- Threshold configuration.
- Team roles or invitations.
- Outcome logging or retraining.

### 3.3 PostgreSQL

**Status: Fully functional for the implemented local analysis slice**

Evidence:

- `backend/database/schema.sql`
- `backend/src/database.js`
- `backend/src/server.js`

The database stores:

- Analysis UUID
- Repository ID
- Branch names
- Full commit SHAs
- Risk score
- Threshold
- Above-threshold decision
- Operating point
- Model status
- Snapshot conflict label
- Analysis timestamp
- Complete prediction JSON

The schema does not contain user, OAuth token, repository, team, outcome or model-version tables.

### 3.4 React Dashboard

**Status: Partially functional**

Evidence:

- Dashboard state/data flow: `frontend/src/App.jsx`
- API service: `frontend/src/services/api.js`
- Branch form: `frontend/src/components/AnalysisForm.jsx`
- Branch selector: `frontend/src/components/BranchSelect.jsx`
- Repository panel: `frontend/src/components/BranchPanel.jsx`
- Saved-pair view: `frontend/src/components/RiskPairList.jsx`
- History view: `frontend/src/components/HistoryList.jsx`
- Prediction detail dialog: `frontend/src/components/AnalysisDetails.jsx`
- Dashboard styling: `frontend/src/index.css`

The dashboard can:

- Display backend status.
- Display the configured local repository.
- Display real branches and full SHAs.
- Prevent identical branch selection.
- Run an actual branch-pair prediction.
- Show loading, error, empty and retry states.
- Display the score, threshold, operating point and model status.
- Display shared files and all 25 feature values.
- Refresh and open persisted saved analyses.
- Switch between four visual themes.
- Collapse and expand the sidebar.

The dashboard does not provide:

- GitHub OAuth login.
- Repository connection/permission workflows.
- A complete pairwise risk heatmap for every active branch.
- Suggested merge-order ranking.
- Analytics, trends or accuracy reports.
- CSV/PDF export.
- Repository switching across real connected repositories.

The repository switcher and saved-pair UI are connected to existing local API data, but only one local fixture repository exists.

### 3.5 Authentication and GitHub Integration

**Status: Not implemented**

No implementation exists for:

- GitHub OAuth
- GitHub App installation
- Webhook subscription
- HMAC signature verification
- PR comment/status-write integration
- Repository permissions
- Team roles
- User sessions

The dependency `@octokit/rest` is present, but no application code calls it.

### 3.6 Analytics and Reporting

**Status: Not implemented**

No implementation exists for:

- Prediction-versus-actual accuracy
- Historical conflict trends
- Per-developer conflict frequency
- CSV/PDF export
- Accuracy dashboards

Dashboard metric cards count saved records and above-threshold records, but they are not the SRS analytics module.

### 3.7 Mobile Application

**Status: Not implemented**

No Flutter project, Android application or Firebase Cloud Messaging integration exists.

### 3.8 Feedback Loop and Retraining

**Status: Not implemented**

No implementation exists for:

- Merge-outcome logging
- Label provenance
- Per-repository training sets
- Scheduled retraining
- Model versioning
- Promotion safeguards
- Deployed-model rollback

---

## 4. Module-wise 30% Status

| Module | Full status | 30% audit status | Demonstrable |
|---|---|---|---|
| Module 1 — Mining and feature extraction | Partial | Offline feature extraction works | Yes |
| Module 2 — Trained classifier | Partial | Frozen model prediction works | Yes |
| Module 3 — GitHub/risk service | Partial | Local REST prediction works; no GitHub events | Yes, limited |
| Module 4 — React dashboard | Partial | Local repository/analysis dashboard works | Yes |
| Module 5 — Analytics/reporting | Not implemented | No coverage in this slice | No |
| Module 6 — Mobile app | Not implemented | No coverage | No |
| Module 7 — Authentication/team management | Not implemented | No coverage | No |
| Module 8 — Feedback/retraining | Not implemented | No coverage | No |

---

## 5. Existing Working Features

The following features have actual source implementation and executed evidence:

1. PostgreSQL database health check.
2. Local repository listing.
3. Local branch listing.
4. Full commit-SHA resolution.
5. Same-branch validation.
6. Missing and unknown branch validation.
7. Real Python model execution.
8. Exactly 25 extracted features.
9. Native Git snapshot conflict label.
10. Uncalibrated risk score and threshold decision.
11. Prediction persistence in PostgreSQL.
12. Analysis history retrieval.
13. Individual analysis retrieval.
14. Frontend repository/branch loading.
15. Frontend branch-pair selection.
16. Frontend real-analysis submission.
17. Frontend saved-analysis refresh.
18. Prediction detail display.
19. Backend-unavailable error and retry states.
20. Dark/light visual theme selection.

---

## 6. Automated Test Inventory

### 6.1 Existing Tests

| Area | Framework | Test file | Current count |
|---|---|---|---:|
| Backend APIs, database and Python integration | Node `node:test` + Supertest | `backend/tests/api.test.js` | 9 |
| Frontend API and risk utilities | Node `node:test` | `frontend/tests/*.test.js` | 6 |
| ML feature/replay pipeline | Python `unittest` | `pipeline/test_pipeline.py` | 6 |
| ML threshold/fold selection | Python `unittest` | `pipeline/test_selection.py` | 3 |
| React component tests | None | — | 0 |
| Browser E2E tests | None in repository | — | 0 |
| Load/performance tests | None | — | 0 |
| Security tests | None | — | 0 |

Existing backend coverage includes:

- Database health
- Repository listing
- Real branch SHAs
- Unknown repository
- Unknown branch
- Same-branch rejection
- Invalid request fields
- Real prediction, persistence and retrieval
- Missing Python executable failure
- Undiverged-branch error and no-persistence behavior
- Unknown analysis ID

Existing frontend coverage includes:

- Successful JSON API response
- JSON backend errors
- Invalid JSON
- Connection failures
- Risk labels
- Near-threshold risk
- Invalid timestamp handling

Existing Python coverage includes:

- Clean/conflict replay
- Early snapshot behavior
- Hunk overlap
- Shared changes
- Non-overlapping shared lines
- Fast-forward rejection
- Threshold exhaustive search
- Disjoint repository-family folds
- Precision-vs-balance false-positive behavior

---

## 7. Automated Testing Gaps

### Backend/API gaps

- Database connection degradation and recovery.
- SQL write failure and partial-write prevention.
- Invalid JSON body.
- Oversized JSON body.
- Unknown route.
- Invalid repository ID.
- Invalid commit-SHA handling.
- Python timeout.
- Malformed prediction JSON.
- Missing/extra/invalid feature fields.
- Snapshot replay unavailable.
- Duplicate analysis handling.
- Parameterized SQL injection attempts.
- CORS behavior in deployed browser mode.
- HTTP status and error-response consistency.

### Frontend gaps

- React component rendering and interactions.
- Branch selector keyboard behavior.
- Same-branch prevention.
- Submit duplicate prevention.
- Loading-state transitions.
- Empty-history state.
- Repository and branch error states.
- Detail modal open/close behavior.
- Malformed API payload handling.
- History refresh after successful submission.
- Theme persistence.
- Responsive layout.
- Browser console/page errors.
- Backend unavailable and recovery behavior.

### ML gaps

- Model load failure.
- Extractor SHA mismatch.
- Schema mismatch.
- Invalid commit SHA.
- Future ancestry.
- Unrelated histories.
- More than 2,000 commits.
- Unavailable merge replay.
- Nonfinite feature values.
- Model output outside the expected range.
- Direct predictor-versus-API output comparison.
- Baseline comparison verification.
- Per-repository and fresh evaluation completeness.

### Integration gaps

- Full browser-to-backend-to-Python-to-PostgreSQL workflow.
- Backend restart and database recovery.
- Python process timeout under real browser use.
- Frontend production build against a configured backend origin.
- Existing backend tests under a clean database.

### Security gaps

Authentication and GitHub security tests are not applicable because those features do not exist.

There is no test coverage for:

- OAuth tokens
- HMAC webhook verification
- Role-authorized writes
- GitHub permission boundaries
- HTTPS/TLS
- Secret exposure

### Performance gaps

- 50-branch repository fixture.
- 20 concurrent repository simulation.
- 60-second prediction target.
- Dashboard three-second render target.
- Analysis API timeout load testing.

---

## 8. Recommended Test Case Matrix

All test cases below are for existing functionality or explicitly required 30% evidence.

| Test ID | Module | Requirement | Test scenario | Preconditions | Test steps | Test data | Expected result | Actual | Status |
|---|---|---|---|---|---|---|---|---|---|
| TC-API-01 | Backend | FR3.4 | Health returns database status | PostgreSQL running | Call `/api/health` | None | HTTP 200; healthy; database connected | Pending | Not Executed |
| TC-API-02 | Backend | REL-3 | Health reports database outage | PostgreSQL stopped | Call `/api/health` | None | HTTP 503; degraded/unavailable | Pending | Not Executed |
| TC-API-03 | Backend | FR3.2 local equivalent | Repository listing | Fixture configured | Call `/api/repositories` | None | One `prediction-fixture` record | Pending | Not Executed |
| TC-API-04 | Backend | FR3.2 local equivalent | Branch listing | Fixture available | Call branch endpoint | `prediction-fixture` | 3 real branches and 40-character SHAs | Pending | Not Executed |
| TC-API-05 | Backend | Local 30% | Unknown repository | Fixture available | Request unknown repository | `not-configured` | HTTP 404 | Pending | Not Executed |
| TC-API-06 | Backend | Local 30% | Missing branch | Fixture available | Submit missing branch | `missing-branch` | HTTP 404 | Pending | Not Executed |
| TC-API-07 | Backend | Local 30% | Same branch rejected | Valid fixture | Submit target/target | target,target | HTTP 422; no row inserted | Pending | Not Executed |
| TC-API-08 | Backend | Local 30% | Missing request field | Valid fixture | Submit partial JSON | No `branchB` | HTTP 400 | Pending | Not Executed |
| TC-API-09 | Backend | Local 30% | Invalid JSON | Backend running | POST malformed JSON | `{` | HTTP 400; `invalid_json` | Pending | Not Executed |
| TC-API-10 | Backend/ML | FR3.3/FR3.4 | Real positive prediction | PostgreSQL/Python/fixture ready | Submit source/target | Source + target SHAs | HTTP 201; 25 features; score and threshold | Pending | Not Executed |
| TC-API-11 | Backend/ML | FR3.3 | Undiverged pair | Fixture available | Submit main/target | Main + target | HTTP 422; no persisted row | Pending | Not Executed |
| TC-API-12 | Backend/ML | Error handling | Missing Python executable | Other services available | Submit valid pair | Missing executable path | HTTP 502/504; no persisted row | Pending | Not Executed |
| TC-API-13 | Backend | FR3.4 | History persistence | Prediction succeeds | Query history | `/api/analysis` | New record is newest | Pending | Not Executed |
| TC-API-14 | Backend | FR3.4 | Individual retrieval | Prediction succeeds | Query returned UUID | Valid UUID | Complete matching record | Pending | Not Executed |
| TC-API-15 | Backend | Local 30% | Unknown analysis | Database available | Query null UUID | Zero UUID | HTTP 404 | Pending | Not Executed |
| TC-API-16 | Backend | Local 30% | Invalid analysis ID | Database available | Query malformed ID | `not-an-id` | HTTP 400 | Pending | Not Executed |
| TC-ML-01 | ML | FR1.2/FR2.5 | Complete feature vector | Valid fixture | Run predictor | source/target SHAs | Exactly 25 finite features | Pending | Not Executed |
| TC-ML-02 | ML | FR1.4 | Conflict replay | Divergent fixture | Run predictor | Known conflict pair | `snapshot_conflict=1` | Pending | Not Executed |
| TC-ML-03 | ML | FR1.4 | Clean replay | Synthetic clean pair | Run replay | Non-overlap pair | `snapshot_conflict=0` | Pending | Not Executed |
| TC-ML-04 | ML | FR1.3 | Future snapshot rejection | Valid fixture | Supply future cutoff | Commit after cutoff | Prediction rejected | Pending | Not Executed |
| TC-ML-05 | ML | FR2.5 | Integrity mismatch | Model/source available | Change test copy hash only | Mismatched engine copy | Loader/extractor mismatch rejected | Pending | Not Executed |
| TC-ML-06 | ML | FR2.3 | Evaluation artifact completeness | Evaluation data exists | Inspect report | v3 benchmark | Metrics and baselines present | Pending | Not Executed |
| TC-FE-01 | Frontend | FR4.1 local equivalent | Repository load | Backend running | Open dashboard | `/api/repositories` | Repository displayed | Pending | Not Executed |
| TC-FE-02 | Frontend | FR4.2 local equivalent | Branch load | Repository loaded | Open branch section | `/branches` | Three branches and SHAs displayed | Pending | Not Executed |
| TC-FE-03 | Frontend | Local 30% | Same branch prevention | Two branches available | Select source in both controls | source/source | Same option disabled; submit disabled | Pending | Not Executed |
| TC-FE-04 | Frontend | Local 30% | Real browser prediction | Valid fixture pair | Submit source/target | source,target | Real result and 25 features displayed | Pending | Not Executed |
| TC-FE-05 | Frontend | Local 30% | History refresh | Initial history loaded | Submit analysis | source,target | New pair and history row appear | Pending | Not Executed |
| TC-FE-06 | Frontend | USE-3 | Detail drill-down | Saved analysis exists | Open details | Existing UUID | Branches, score, threshold, files, features | Pending | Not Executed |
| TC-FE-07 | Frontend | USE-4 | Backend unavailable | Stop backend | Reload dashboard | Stopped API | Actionable errors and retry controls | Pending | Not Executed |
| TC-FE-08 | Frontend | USE-4 | Invalid API payload | Mock malformed response | Reload dashboard | Invalid JSON/shape | Error state, no silent fallback | Pending | Not Executed |
| TC-FE-09 | Frontend | USE-2 | Risk category display | Saved records exist | Inspect score cards | Above/below values | Correct green/yellow/red category | Pending | Not Executed |
| TC-FE-10 | Frontend | Usability | Responsive layout | Browser available | Test desktop/mobile widths | 1280 px and narrow width | Controls remain usable | Pending | Not Executed |

---

## 9. Exact Demonstration Sequence for 30% Evaluation

1. Start PostgreSQL.
2. Start the Express backend.
3. Start the Vite frontend.
4. Open `GET /api/health`.
5. Show `GET /api/repositories`.
6. Show `GET /api/repositories/prediction-fixture/branches`.
7. Demonstrate the same-branch rejection.
8. Select `source` and `target`.
9. Run the real model through the dashboard.
10. Display:
   - Risk score
   - Threshold
   - Above-threshold decision
   - Model status
   - Operating point
   - Snapshot conflict
   - Shared file
   - All 25 features
11. Refresh and show the saved record in history.
12. Open the saved record detail dialog.
13. Stop the backend and show the graceful error state.
14. Restart the backend and show successful recovery.

The source/target prediction is the strongest existing end-to-end demonstration. It proves the actual ML, backend, PostgreSQL and frontend workflow.

---

## 10. Recommended Testing Framework

### Backend

Keep:

- Node.js `node:test`
- Supertest
- PostgreSQL test database

Recommended improvements:

- Add isolated database setup/cleanup.
- Separate unit tests from live prediction tests.
- Add invalid JSON and malformed prediction tests.
- Add timeout and subprocess error tests.

### Frontend

Keep:

- Node `node:test`
- Current API/risk utility tests

Add:

- Vitest
- React Testing Library
- Playwright

Recommended browser suite:

- Dashboard load
- Branch selection
- Real prediction
- History refresh
- Detail dialog
- Backend unavailable state
- Responsive layout

### ML

Keep:

- Python `unittest`

Recommend:

- pytest for fixture-based parametrization
- A direct model integrity test
- A direct predictor/API output parity test
- Evaluation artifact validation

### CI

Use separate CI jobs for:

1. Backend unit/API tests
2. PostgreSQL integration tests
3. ML pipeline tests
4. Frontend unit tests
5. Frontend build
6. Browser E2E tests

---

## 11. Exact Files Requiring Testing

### Backend

- `backend/src/app.js`
- `backend/src/config.js`
- `backend/src/database.js`
- `backend/src/server.js`
- `backend/src/errors.js`
- `backend/src/services/git.service.js`
- `backend/src/services/prediction.service.js`
- `backend/src/services/analysis.service.js`
- `backend/src/scripts/setup-db.js`
- `backend/tests/api.test.js`
- `backend/database/schema.sql`

### Frontend

- `frontend/src/App.jsx`
- `frontend/src/services/api.js`
- `frontend/src/utils/risk.js`
- `frontend/src/components/AnalysisForm.jsx`
- `frontend/src/components/BranchSelect.jsx`
- `frontend/src/components/BranchPanel.jsx`
- `frontend/src/components/AnalysisDetails.jsx`
- `frontend/src/components/HistoryList.jsx`
- `frontend/src/components/RiskPairList.jsx`
- `frontend/src/components/RiskTag.jsx`
- `frontend/src/components/Sidebar.jsx`
- `frontend/src/components/MetricCard.jsx`
- `frontend/src/components/StatusMessage.jsx`
- `frontend/tests/api.test.js`
- `frontend/tests/risk.test.js`

### ML

- `pipeline/predict.py`
- `pipeline/engine.py`
- `pipeline/test_pipeline.py`
- `pipeline/test_selection.py`
- `model/conflictradar.joblib`
- `model/schema.json`
- `evaluation/BENCHMARK.md`
- `testdata/prediction-fixture.git`

---

## 12. 30% Evaluation Conclusion

ConflictRadar has a working local proof of integration across the ML model, Express API, PostgreSQL and React dashboard. It can demonstrate a real prediction, persisted analysis and retrievable details.

It should not be described as implementing the complete approved system.

The first implementation/reporting priority should be automated testing of the existing working local slice. GitHub App, OAuth, mobile, analytics and retraining features should remain outside scope until they are actually implemented and verified.

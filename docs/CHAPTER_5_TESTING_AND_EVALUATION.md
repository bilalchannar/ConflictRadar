# Chapter 5: Testing and Evaluation

## 5.1 Unit Testing

Unit-level verification covered model loading and schema integrity, 25-feature extraction, synthetic Git replay, API validation, prediction utility behavior and no-persistence error behavior.

## 5.2 Functional Testing

Functional testing covered repository discovery, branch selection, prediction execution, result display, persistence, history retrieval and detail retrieval.

## 5.3 Business Rules Testing

Tested rules included rejection of identical branches, rejection of non-diverged branch pairs, threshold comparison and uncalibrated-score handling.

## 5.4 Integration Testing

Integration testing verified Python-to-Node, Node-to-PostgreSQL and React-to-Node-to-Python-to-PostgreSQL workflows.

## 5.5 Automated Testing

### 5.5.1 Automated Testing Strategy

Exactly 18 critical tests were selected: 5 ML/prediction, 5 backend/API, 3 PostgreSQL, 3 frontend browser integration and 2 error/recovery tests.

### 5.5.2 Automation Tools and Environment

| Tool | Version | Purpose |
|---|---:|---|
| Python unittest | Python 3.13.17 | ML and feature/replay tests |
| Node node:test | Node 20.20.2 | Backend and PostgreSQL tests |
| Supertest | 7.1.4 | Express HTTP integration tests |
| PostgreSQL | 15.20 | Persistence and history tests |
| Playwright Test | 1.66.0 | Chromium browser integration tests |
| Selenium/Java/JUnit/TestNG | Not used | Not applicable to this stack |

### 5.5.3 Automated Test Cases

| ID | Module | Requirement | Scenario | Preconditions | Steps | Test data | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|---|---|---|
| ATC-01 | ML | FR2.2, FR2.5 | Model load, schema and extractor integrity | Project `.venv`; model and schema present | Load model/schema; compare feature names and SHA-256 values. | Fixture/request specified in the scenario | Model, 25-feature schema and extractor hash match. | Passed | Pass |
| ATC-02 | ML | FR1.2, FR2.5 | Real fixture prediction and 25 features | Prediction fixture and valid request | Run predict.py through the automated suite; validate result fields. | Fixture/request specified in the scenario | All 25 features, finite risk score and threshold decision are returned. | Passed | Pass |
| ATC-03 | ML | FR1.4 | Synthetic clean replay | Synthetic bare Git repository | Create clean left/right commits and run replay. | Fixture/request specified in the scenario | Replay label is safe/clean and replay status is ok. | Passed | Pass |
| ATC-04 | ML | FR1.2, FR1.4 | Synthetic conflict replay | Synthetic conflict fixture | Create both sides of a same-file conflict and extract features. | Fixture/request specified in the scenario | Conflict label is 1, shared file is listed and features are complete. | Passed | Pass |
| ATC-05 | ML | FR1.3, FR2.3 | Future cutoff and threshold boundary | Fixture and model thresholds | Set observed cutoff to zero and validate balanced/precision thresholds. | Fixture/request specified in the scenario | Future cutoff is rejected; thresholds are in range 0 to 1. | Passed | Pass |
| ATC-06 | Backend | Health/local 30% | PostgreSQL health | PostgreSQL running | Call `GET /api/health`. | Fixture/request specified in the scenario | HTTP 200; status healthy; database connected. | Passed | Pass |
| ATC-07 | Backend | FR3.2 local equivalent | Repository and branch discovery | Configured fixture | Call repository and branch endpoints. | Fixture/request specified in the scenario | One repository and three branches with full SHAs are returned. | Passed | Pass |
| ATC-08 | Backend | Local validation | Invalid analysis requests | Valid fixture | Submit same branch, missing branch and invalid fields. | Fixture/request specified in the scenario | 422/404/400 responses are returned without success. | Passed | Pass |
| ATC-09 | Backend | FR3.3, FR3.5 | Real API prediction | PostgreSQL, Python and fixture available | POST source/target through Express. | Fixture/request specified in the scenario | HTTP 201 with 25 features and an uncalibrated threshold decision. | Passed | Pass |
| ATC-10 | Backend | Local validation | Invalid ID and undiverged branch | Valid fixture/database | Query malformed/unknown IDs and submit main/target. | Fixture/request specified in the scenario | 400/404/422 responses; no `main`/`target` row is inserted. | Passed | Pass |
| ATC-11 | PostgreSQL | FR3.4 | Complete prediction persistence | Database and fixture | Create analysis and query direct SQL row. | Fixture/request specified in the scenario | Branches, SHAs, score, threshold and prediction JSON match. | Passed | Pass |
| ATC-12 | PostgreSQL | FR3.4 | Saved analysis history | One or more saved analyses | POST an analysis and call `GET /api/analysis`. | Fixture/request specified in the scenario | Record appears in history with matching score and prediction. | Passed | Pass |
| ATC-13 | PostgreSQL | FR3.4 | Individual saved detail | Saved analysis ID | Call `GET /api/analysis/:id`. | Fixture/request specified in the scenario | Complete prediction details and 25 features are returned. | Passed | Pass |
| ATC-14 | Playwright | FR4.2 local equivalent | Dashboard repository/branch loading | Backend/frontend running | Open dashboard and wait for repository/branch data. | Fixture/request specified in the scenario | Prediction Fixture and three real branches are visible. | Passed | Pass |
| ATC-15 | Playwright | Local interaction | Same-branch selection prevention | At least two branches | Select source in first picker and inspect second picker. | Fixture/request specified in the scenario | Second picker disables source and Analyze remains blocked. | Passed | Pass |
| ATC-16 | Playwright | FR3.3, FR4.2 local equivalent | Real browser prediction and history | Backend, PostgreSQL, frontend and fixture | Select source/target, run analysis and open details. | Fixture/request specified in the scenario | Dialog shows real score, threshold, 25 features and shared file; history refreshes. | Passed | Pass |
| ATC-17 | Playwright | USE-4 | Backend failure and recovery | Backend initially unavailable | Abort API routes, verify errors, restore routes and retry. | Fixture/request specified in the scenario | Actionable error and retry state appear; backend recovery succeeds. | Passed | Pass |
| ATC-18 | Backend error | Local error handling | Missing Python executable | Backend/database available | Set a missing interpreter and submit source/target. | Fixture/request specified in the scenario | HTTP 502 gateway error; no new database row is inserted. | Passed | Pass |

### 5.5.4 Automated Test Execution and Results

**Execution date:** 2026-12-13

**Execution commands:**

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\pipeline"
..\.venv\Scripts\python.exe test_automated_suite.py -v

Set-Location "E:\Final Year Project\Implementation\ConflictRadar\backend"
npm test

Set-Location "E:\Final Year Project\Implementation\ConflictRadar\frontend"
npm test
```

| Suite | Executed | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| Python unittest | 5 | 5 | 0 | 0 |
| Node/Supertest/PostgreSQL | 9 | 9 | 0 | 0 |
| Playwright | 4 | 4 | 0 | 0 |
| **Total** | **18** | **18** | **0** | **0** |

**Actual evidence:** All rerun suites passed. The Playwright run showed a real browser score of 0.4035 in one rerun, while the fixed balanced threshold remained 0.3269.

### 5.5.5 Requirement Traceability for Automated Testing

| Requirement ID | Requirement description | Automated test IDs | Framework | Status |
|---|---|---|---|---|
| FR1.2 | Compute Git feature overlaps, divergence, churn and author overlap | ATC-02, ATC-04 | Python unittest | Pass |
| FR1.3 | Reconstruct branch snapshots at earlier history | ATC-05 | Python unittest | Pass |
| FR1.4 | Label merge outcomes by replay | ATC-03, ATC-04 | Python unittest | Pass |
| FR2.2 | Train/use gradient-boosted classifier | ATC-01 | Python unittest | Pass |
| FR2.3 | Report evaluation metrics | ATC-05 | Python unittest | For review — threshold evidence only |
| FR2.5 | Export/load model for inference | ATC-01, ATC-02 | Python unittest | Pass |
| FR3.2 | Identify active branches | ATC-07, ATC-14 | Node/Supertest, Playwright | Pass for configured local fixture |
| FR3.3 | Extract live features and score branch pairs | ATC-09, ATC-16 | Supertest, Playwright | Pass for local fixture |
| FR3.4 | Persist computed scores | ATC-11, ATC-12, ATC-13 | Node/PostgreSQL | Pass |
| FR3.5 | Expose current branch-pair scores | ATC-09 | Node/Supertest | Pass for local API |
| FR4.2 | Display every-active-pair heatmap | ATC-14, ATC-16 | Playwright | Partially mapped; full heatmap not implemented |
| USE-4 | Actionable error messages | ATC-17 | Playwright | Pass |
| Local business rule | Reject identical and undiverged branches | ATC-08, ATC-10, ATC-15 | Node/Playwright | Pass |

## Evidence Captions
![Figure 5.1 — Python ML test execution: 5 passed](testing/screenshots/python_ml_5_passed.png)

![Figure 5.2 — Backend API test execution](testing/screenshots/backend_api_5_passed.png)

![Figure 5.3 — PostgreSQL persistence/history test execution](testing/screenshots/postgres_persistence_history_3_passed.png)

![Figure 5.4 — Playwright browser test execution](testing/screenshots/playwright_4_passed.png)

![Figure 5.5 — Combined execution summary: 18 passed](testing/screenshots/combined_18_tests_passed.png)

![Figure 5.6 — Actual ConflictRadar dashboard](testing/screenshots/01_actual_application_dashboard.png)

![Figure 5.7 — Real source/target selection](testing/screenshots/02_prediction_workflow_selected.png)

![Figure 5.8 — Actual prediction details](testing/screenshots/03_prediction_details_displayed.png)

![Figure 5.9 — Saved prediction history](testing/screenshots/04_prediction_history_saved.png)

# ConflictRadar — Automated Testing Report

**Report date:** 2026-12-13  
**Testing objective:** Exactly 18 active automated test cases for the currently implemented ConflictRadar core functionality  
**Project state:** Final 30% local implementation slice

## 1. Project Testing Overview

ConflictRadar uses a layered testing strategy:

| Area | Technology | Active test count |
|---|---|---:|
| ML model and prediction | Python `unittest` | 5 |
| Backend API and validation | Node.js `node:test` + Supertest | 5 |
| PostgreSQL persistence and history | Node.js `node:test` + Supertest + PostgreSQL | 3 |
| Frontend-to-backend integration | Playwright | 3 |
| Error handling and recovery | Playwright + Node.js `node:test` | 2 |
| **Total** | | **18** |

The tests cover implemented local functionality only. They do not claim coverage for unimplemented GitHub OAuth, webhooks, mobile alerting, team management, analytics or retraining modules.

## 2. Testing Frameworks and Versions

| Component | Version/status |
|---|---|
| Operating system | Microsoft Windows |
| Node.js | v20.20.2 |
| npm | 10.8.2 |
| Express | 4.22.3 |
| Supertest | 7.1.4 |
| PostgreSQL | 15.20 |
| Python | 3.13.17 |
| scikit-learn | 1.8.0 |
| NumPy | 2.4.2 |
| joblib | 1.5.3 |
| pygit2 | 1.20.1 |
| React | 18.3.1 |
| Vite | 6.4.1 |
| Tailwind CSS | 3.4.17 |
| Playwright Test | 1.66.0 |
| Chromium installed by Playwright | Playwright Chromium build 1259 |
| Selenium/Java/TestNG/JUnit | Not used |

## 3. Test Distribution

### ML Model and Prediction — 5 tests

| Test ID | File | Requirement mapping | Description |
|---|---|---|---|
| ATC-01 | `pipeline/test_automated_suite.py` | FR2.2, FR2.5 | Verify model load, 25-name schema, extractor hash and operating points |
| ATC-02 | `pipeline/test_automated_suite.py` | FR1.2, FR2.5 | Run the real fixture prediction and verify 25 features and threshold decision |
| ATC-03 | `pipeline/test_automated_suite.py` | FR1.4 | Verify synthetic clean Git replay |
| ATC-04 | `pipeline/test_automated_suite.py` | FR1.2, FR1.4 | Verify synthetic conflict replay and shared-file feature extraction |
| ATC-05 | `pipeline/test_automated_suite.py` | FR1.3, FR2.3 | Verify future-cutoff rejection and operating-point threshold boundaries |

### Backend API and Validation — 5 tests

| Test ID | File | Requirement mapping | Description |
|---|---|---|---|
| ATC-06 | `backend/tests/atc-backend-api.test.js` | Health/local 30% | Verify PostgreSQL health response |
| ATC-07 | `backend/tests/atc-backend-api.test.js` | FR3.2 local equivalent | Verify configured repository and real branch SHAs |
| ATC-08 | `backend/tests/atc-backend-api.test.js` | Local 30% validation | Verify same, missing and invalid branch/request handling |
| ATC-09 | `backend/tests/atc-backend-api.test.js` | FR3.3, FR3.5 | Verify real Python prediction through the API |
| ATC-10 | `backend/tests/atc-backend-api.test.js` | Local validation | Verify invalid analysis IDs and undiverged-pair rejection |

### PostgreSQL Persistence and History — 3 tests

| Test ID | File | Requirement mapping | Description |
|---|---|---|---|
| ATC-11 | `backend/tests/atc-postgres.test.js` | FR3.4 | Verify direct SQL persistence of prediction JSON and fields |
| ATC-12 | `backend/tests/atc-postgres.test.js` | FR3.4 | Verify saved record appears in analysis history |
| ATC-13 | `backend/tests/atc-postgres.test.js` | FR3.4 | Verify individual saved-analysis detail retrieval |

### Frontend-to-Backend Integration — 3 tests

| Test ID | File | Requirement mapping | Description |
|---|---|---|---|
| ATC-14 | `frontend/tests/e2e/automated.spec.js` | FR4.2 local equivalent | Verify the dashboard loads the repository and real branches |
| ATC-15 | `frontend/tests/e2e/automated.spec.js` | Local 30% interaction | Verify same-branch selection is disabled |
| ATC-16 | `frontend/tests/e2e/automated.spec.js` | FR3.3, FR4.2 local equivalent | Verify browser-triggered real prediction, details and history refresh |

### Error Handling and Recovery — 2 tests

| Test ID | File | Requirement mapping | Description |
|---|---|---|---|
| ATC-17 | `frontend/tests/e2e/automated.spec.js` | USE-4 | Verify backend/API failure shows retryable dashboard errors and recovery |
| ATC-18 | `backend/tests/atc-error-handling.test.js` | Error handling | Verify missing Python executable returns a gateway error without persistence |

## 4. Exact 18 Test Files

No duplicate or obsolete project test files remain in the active test inventory.

1. `pipeline/test_automated_suite.py`
2. `backend/tests/atc-backend-api.test.js`
3. `backend/tests/atc-postgres.test.js`
4. `backend/tests/atc-error-handling.test.js`
5. `frontend/tests/e2e/automated.spec.js`

## 5. Removed and Replaced Tests

The following old project test files were removed after their useful behavior was consolidated or replaced:

| Removed file | Previous coverage | Reason |
|---|---|---|
| `backend/tests/api.test.js` | 9 Node/Supertest tests | Replaced by the 5-case API suite, 3-case PostgreSQL suite and 1-case error suite |
| `frontend/tests/api.test.js` | 4 frontend API utility tests | Utility-only fetch mocking was not enough for meaningful browser integration and was outside the final 18 |
| `frontend/tests/risk.test.js` | 2 frontend risk utility tests | Utility-only coverage was consolidated into ATC-16's real prediction display |
| `pipeline/test_pipeline.py` | 6 Python pipeline tests | Replaced with 5 stronger scenario-based ML tests |
| `pipeline/test_selection.py` | 3 Python threshold/fold tests | Threshold and boundary behavior is preserved in ATC-05; repository-family fold testing was not needed for the implemented core 30% scope |

No application source file was removed.

## 6. Execution Commands

### ML suite — 5 tests

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\pipeline"
..\.venv\Scripts\python.exe test_automated_suite.py -v
```

### Backend/API/PostgreSQL/error suites — 9 tests

The existing PostgreSQL data directory was started on test port `60049` because Windows had reserved port `55432` for the current session. The test command used an environment-only database URL override; no credentials or application source were changed.

```powershell
$nodeDir = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\OpenJS.NodeJS.20_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v20.20.2-win-x64'
$env:PATH = "$nodeDir;$env:PATH"
$envLine = Get-Content "E:\Final Year Project\Implementation\ConflictRadar\backend\.env" |
  Where-Object { $_ -match '^DATABASE_URL=' } |
  Select-Object -First 1
$env:DATABASE_URL = ($envLine -replace '^DATABASE_URL=', '') -replace '127\.0\.0\.1:\d+', '127.0.0.1:60049'
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\backend"
npm test
```

`npm test` executes:

```text
node --test tests/atc-backend-api.test.js tests/atc-postgres.test.js tests/atc-error-handling.test.js
```

### Playwright suite — 4 tests

```powershell
$nodeDir = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\OpenJS.NodeJS.20_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v20.20.2-win-x64'
$env:PATH = "$nodeDir;$env:PATH"
$envLine = Get-Content "E:\Final Year Project\Implementation\ConflictRadar\backend\.env" |
  Where-Object { $_ -match '^DATABASE_URL=' } |
  Select-Object -First 1
$env:DATABASE_URL = ($envLine -replace '^DATABASE_URL=', '') -replace '127\.0\.0\.1:\d+', '127.0.0.1:60049'
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\frontend"
npm test
```

`npm test` executes:

```text
playwright test
```

The Playwright configuration starts the existing backend and frontend through its `webServer` settings and runs Chromium with one worker.

### Application build verification

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\backend"
npm run build

Set-Location "E:\Final Year Project\Implementation\ConflictRadar\frontend"
npm run build
```

## 7. Execution Environment

| Item | Actual value |
|---|---|
| Execution date | 2026-12-13 |
| Platform | Windows |
| PostgreSQL test port | 60049 |
| PostgreSQL | 15.20 |
| Backend | Express 4.22.3 |
| Browser | Playwright Chromium |
| Playwright package | @playwright/test 1.66.0 |
| Node | v20.20.2 |
| npm | 10.8.2 |
| Python | 3.13.17 |

## 8. Execution Summary

| Suite | Tests executed | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| Python ML | 5 | 5 | 0 | 0 |
| Node backend/API/PostgreSQL/error | 9 | 9 | 0 | 0 |
| Playwright browser | 4 | 4 | 0 | 0 |
| **Total** | **18** | **18** | **0** | **0** |

**Result: 18/18 active automated tests passed.**

## 9. Execution Results Table

| Test ID | Suite | Result | Actual evidence |
|---|---|---|---|
| ATC-01 | Python | Passed | Model, schema and extractor hashes verified |
| ATC-02 | Python | Passed | Real fixture prediction completed with 25 features |
| ATC-03 | Python | Passed | Synthetic clean replay completed |
| ATC-04 | Python | Passed | Synthetic conflict replay returned conflict label |
| ATC-05 | Python | Passed | Future cutoff rejected; both thresholds are valid |
| ATC-06 | Node | Passed | Backend health and PostgreSQL connectivity verified |
| ATC-07 | Node | Passed | `prediction-fixture` and 3 real branch refs verified |
| ATC-08 | Node | Passed | Invalid/same/missing branch inputs returned expected errors |
| ATC-09 | Node | Passed | Real target/source prediction completed through Express |
| ATC-10 | Node | Passed | Invalid IDs and undiverged pair rejected with no matching row |
| ATC-11 | Node/PostgreSQL | Passed | Complete prediction JSON and fields stored in SQL |
| ATC-12 | Node/PostgreSQL | Passed | Saved row returned through analysis history |
| ATC-13 | Node/PostgreSQL | Passed | Individual analysis returned matching prediction details |
| ATC-14 | Playwright | Passed | Dashboard loaded the fixture and 3 real branch SHAs |
| ATC-15 | Playwright | Passed | Same branch was disabled and submit stayed blocked |
| ATC-16 | Playwright | Passed | Browser analysis displayed details and refreshed history |
| ATC-17 | Playwright | Passed | Backend failure/recovery states worked |
| ATC-18 | Node | Passed | Missing Python executable returned 502 and no row was inserted |

## 10. Bugs and Test-Environment Issues Found

### Bug/issue 1: PostgreSQL port reservation

**Cause:** Windows reserved port `55432` for the current session.

**Fix:** Started PostgreSQL on port `60049` and supplied an environment-only `DATABASE_URL` override to test processes. No application credential or source file was changed.

### Bug/issue 2: Host-injected Git configuration

**Cause:** VS Code/host `GIT_CONFIG_*` variables could make bare Git repository replay unavailable.

**Fix:** Removed only `GIT_CONFIG_*` variables from the Python test process environment for ATC-01–ATC-05. Application code was not changed.

### Bug/issue 3: ML test import location

**Cause:** The initial ML suite invocation from the project root could not resolve `engine.py` directly.

**Fix:** Executed the suite from `pipeline`, where the existing pipeline import convention works.

### Bug/issue 4: Node ATC-10 global row-count assertion

**Cause:** The PostgreSQL test files execute concurrently, so a global row count is not isolated.

**Fix:** Changed ATC-10 to assert that no row exists for the exact `main`/`target` undiverged pair.

### Bug/issue 5: Playwright ATC-16 strict locator ambiguity

**Cause:** The same score label is visible both behind and inside the open prediction dialog.

**Fix:** Scoped all detail assertions to `.detail-dialog[open]`.

### Bug/issue 6: Fixed score assertion

**Cause:** ATC-16 used a historical fixed fixture score, but observation-time-dependent features can change the returned score.

**Fix:** ATC-16 now verifies a valid four-decimal numeric risk score and fixed threshold text instead of hardcoding a historical score.

### Bug/issue 7: Playwright regex escaping

**Cause:** The initial numeric regex was escaped as a literal backslash pattern.

**Fix:** Corrected the JavaScript regex to `/^\d\.\d{4}$/`.

## 11. Build Verification

| Check | Result |
|---|---|
| Backend syntax build | Passed |
| Frontend production build | Passed |
| ML suite | Passed |
| Node suite | Passed |
| Playwright suite | Passed |

Frontend build output:

- Vite build completed successfully.
- 2235 modules transformed.
- `frontend/dist` generated.

## 12. Screenshot and Execution Evidence

Successful Playwright execution evidence:

- [ATC-16 success screenshot](../frontend/test-results/automated-ATC-16---real-br-10101-tails-and-refreshes-history-chromium/ATC-16-success.png)

The screenshot shows the real browser prediction dialog with the uncalibrated model score, threshold decision, snapshot-conflict state, shared file and extracted-feature grid.

## 13. Unique-ID Verification

Unique IDs found across the active test files:

```text
ATC-01 through ATC-18
```

No duplicate ATC IDs remain.

## 14. Final Testing Coverage Summary

Coverage is meaningful within the implemented 30% local core:

- ML model load and integrity
- Real fixture prediction
- Synthetic clean/conflict replay
- Future snapshot and threshold boundaries
- Backend health and repository/branch discovery
- Request validation
- Real Python API prediction
- Invalid and undiverged branch handling
- PostgreSQL persistence
- History and detail retrieval
- Browser repository/branch loading
- Browser same-branch prevention
- Browser prediction and history refresh
- Backend failure and recovery
- Missing Python process and no-persistence behavior

No claim is made for measured 100% project or SRS coverage. Selenium, Java, JUnit and TestNG remain intentionally unused.

# Testing Evidence Index

| Screenshot | Test area | Test IDs | Evidence description |
|---|---|---|---|
| `python_ml_5_passed.png` | Python ML suite | ATC-01 to ATC-05 | Python unittest rerun showing 5 passed |
| `backend_api_5_passed.png` | Backend API suite | ATC-06 to ATC-10 | Node/Supertest rerun showing API and validation tests passed |
| `postgres_persistence_history_3_passed.png` | PostgreSQL suite | ATC-11 to ATC-13 | Direct SQL, history and detail retrieval execution evidence |
| `node_backend_postgres_9_passed.png` | Combined Node suite | ATC-06 to ATC-13, ATC-18 | Node/Supertest run showing 9 passed |
| `playwright_4_passed.png` | Playwright suite | ATC-14 to ATC-17 | Chromium run showing 4 passed |
| `combined_18_tests_passed.png` | Combined summary | ATC-01 to ATC-18 | Combined 18 executed, 18 passed, 0 failed, 0 skipped |
| `01_actual_application_dashboard.png` | Application dashboard | ATC-14 | Actual dashboard loaded with repository and branch data |
| `02_prediction_workflow_selected.png` | Branch selection workflow | ATC-15, ATC-16 | Real source/target pair selected |
| `03_prediction_details_displayed.png` | Prediction details | ATC-16 | Actual modal with model score, threshold, shared file and 25 features |
| `04_prediction_history_saved.png` | Prediction history | ATC-12, ATC-16 | Saved source/target record visible after browser analysis |
| `atc16_real_browser_analysis_success.png` | ATC-16 success | ATC-16 | Successful Playwright browser-analysis screenshot |

## Evidence Location

All screenshots are stored under:

`docs/testing/screenshots/`

Raw suite output is stored under:

`docs/testing/raw-output/`

The evidence is actual rerun output or actual browser application state. No synthetic test-result text was inserted into terminal screenshots.
# ConflictRadar — Chunk 3 Report

**Status: COMPLETE.** The React dashboard is connected to the existing local Express API, and a real analysis was run, saved, and displayed without changing the backend or Python model.

## 1. Implementation summary

Created a responsive, dark-themed, single-page dashboard using React, JavaScript, Vite, Tailwind CSS, and the browser Fetch API. It displays the configured local repository and actual branch SHAs, runs analyses through the existing API, and presents saved results and prediction details.

No sample predictions, fabricated repository data, or unscored branch-pair values are displayed. Risk scores are identified as **uncalibrated model scores**, not probabilities.

## 2. Frontend architecture

- `src/App.jsx` loads repository, branch, health, and analysis data; coordinates analysis submissions and detail retrieval; and derives dashboard metrics from API responses.
- `src/services/api.js` centralizes requests, timeout handling, JSON and HTTP error handling, and backend URL selection.
- `src/components/` contains the sidebar, status/empty states, metrics, branch table, analysis form, saved-pair view, history, and detail panel.
- `src/utils/risk.js` formats scores/timestamps and maps returned threshold decisions to consistent display colors.
- `src/index.css` defines the responsive dark theme and dashboard layout.
- `vite.config.js` proxies development `/api` requests to `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`), avoiding backend CORS or architecture changes.

React Router was not added because this scope uses one dashboard page. Recharts was not added: the available API returns individual saved pair analyses, so the dashboard shows only those actual pairs and their scores rather than inventing heatmap cells.

## 3. Features completed

- Displays API health, configured repository information, real branches and full 40-character commit SHAs.
- Allows two different branch selections; the same branch is disabled in the other selector and submission remains disabled until both branches are selected.
- Submits the selected repository and branches to the existing analysis endpoint and prevents duplicate submissions while waiting.
- Displays the returned score, threshold decision, model status, operating point, snapshot conflict label, timestamp, shared files, and all returned feature values.
- Displays saved branch-pair comparisons and analysis history; opens saved records through the individual-analysis endpoint.
- Calculates repository, branch, analysis, and above-threshold counts from API data.
- Provides loading, empty, retry, and error states, including an observed backend-unavailable state.
- Uses the requested near-black, blue-grey, cyan, and green/yellow/red risk palette and responsive layout.

## 4. API integration

The dashboard uses only these existing endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Backend/database health |
| `GET` | `/api/repositories` | Configured local repositories |
| `GET` | `/api/repositories/:repositoryId/branches` | Real branch names and full SHAs |
| `POST` | `/api/analysis` | Run and persist a prediction |
| `GET` | `/api/analysis` | Retrieve saved analyses |
| `GET` | `/api/analysis/:id` | Retrieve full details for one saved analysis |

Development requests use the Vite proxy to the existing backend at `http://127.0.0.1:8000`. No credentials are embedded in frontend code. Malformed response shapes and non-2xx, non-JSON, timeout, and connection failures are surfaced to the user.

## 5. Final frontend structure

```text
frontend\
  .env.example
  .gitignore
  index.html
  package.json
  package-lock.json
  postcss.config.js
  README.md
  tailwind.config.js
  vite.config.js
  src\
    App.jsx
    index.css
    main.jsx
    components\
      AnalysisDetails.jsx
      AnalysisForm.jsx
      BranchPanel.jsx
      HistoryList.jsx
      Icon.jsx
      MetricCard.jsx
      RiskPairList.jsx
      RiskTag.jsx
      Sidebar.jsx
      StatusMessage.jsx
    services\
      api.js
    utils\
      risk.js
  tests\
    api.test.js
    risk.test.js
```

## 6. Files created, modified, or removed

- Created `CHUNK_3_REPORT.md`.
- Updated the root `.gitignore` for frontend dependencies, build output, and local Vite environment files.
- Created the frontend Vite/React application configuration, package manifest and lockfile, README, and `.env.example`.
- Replaced the Vite starter `frontend/src/App.jsx`; updated `frontend/src/main.jsx` and `frontend/src/index.css`.
- Added the components, API service, risk-formatting utilities, and focused Node tests listed in the structure above.
- Removed unused Vite starter assets/configuration generated for this frontend: `frontend/src/App.css`, `frontend/src/assets/react.svg`, `frontend/public/vite.svg`, and `frontend/eslint.config.js`.
- No existing backend routes, services, database schema, Python files, model files, or test fixtures were edited.

## 7. Runtime and dependencies

Verified runtime used for installation and checks:

- Node.js `v20.20.2`
- npm `10.8.2`

Pinned frontend dependencies installed in `frontend/node_modules`:

- React / React DOM `18.3.1`
- Vite `6.4.1`
- `@vitejs/plugin-react` `4.7.0`
- Tailwind CSS `3.4.17`
- PostCSS `8.5.6`
- Autoprefixer `10.4.21`

No Recharts or React Router dependency was required. The existing Python environment and backend dependencies were not changed.

## 8. Commands executed

From `ConflictRadar\frontend`:

```powershell
npm install --no-audit --no-fund
npm test
npm run build
npm run dev -- --host 127.0.0.1
```

The first install attempt encountered a transient Windows `EBUSY` lock on esbuild's native executable; retrying the same install completed successfully and produced `package-lock.json`.

The existing local PostgreSQL cluster and backend were started using the Chunk 2 instructions. Backend checks executed from `ConflictRadar\backend`:

```powershell
npm run build
npm test
npm start
```

To run the application again, start PostgreSQL if needed, then run `npm start` in `backend\` and `npm run dev -- --host 127.0.0.1` in `frontend\`. Install frontend dependencies reproducibly with `npm ci`.

## 9. Actual verification results

- Frontend production build: **passed** with Vite `6.4.1`.
- Frontend tests: **6 passed, 0 failed**.
- Installed frontend package tree: verified with `npm ls --depth=0`.
- Existing backend build check: **passed**.
- Existing backend integration tests against PostgreSQL and the real Python fixture: **8 passed, 0 failed**.
- Live health endpoint reported `healthy`, with database status `connected`.
- Live repository endpoint returned the configured `prediction-fixture`; its branch endpoint returned 3 branches with full commit SHAs.
- Browser UI loaded repository, branches, and saved history. A healthy page reload had no browser console or page errors.
- Same-branch selection was disabled, and the Analyze button stayed disabled until two distinct branches were selected.
- A real UI-submitted analysis for `source` and `target` completed through the existing backend/Python pipeline and was persisted. The displayed result was:

  - Uncalibrated model score: `0.3412` (API value rounded for display; actual output `0.3412210080284825`)
  - Threshold: `0.3269` (actual output `0.3268790762894316`)
  - Threshold decision: above threshold
  - Model status / operating point: `research_candidate` / `balanced`
  - Snapshot conflict: detected (`1`)
  - Shared files: `conflict.txt`
  - Generated features: **25**
  - The history refreshed after submission, and opening the saved record through `GET /api/analysis/:id` displayed the prediction details.

- Offline-state check: stopping only the launched Express process caused the dashboard to show “Backend unavailable” with actionable repository, branch, and history errors. Restarting the backend and refreshing restored the real data.
- The database contained 3 saved analysis rows when the final browser check completed (including the real UI submissions and backend test data).

## 10. Screenshot

A dashboard screenshot was captured in the integrated browser during verification. The screenshot was not saved as a file in the project workspace.

## 11. Limitations and remaining work

- The backend currently exposes only the configured local fixture; this dashboard does not discover arbitrary repositories.
- Pair visualization contains only saved analyses. The API does not provide scores for unanalysed branch pairs.
- The model is documented as a `research_candidate`; its scores are uncalibrated and should not be interpreted as probabilities or guaranteed conflict outcomes.
- The backend and PostgreSQL must be running for live repository, analysis, and history data. Development uses the Vite proxy; production hosting must provide a reachable `VITE_API_BASE_URL`.
- GitHub OAuth/App installation, webhooks, automatic push scoring, PR comments, analytics, merge-order suggestions, team features, Flutter, and model feedback/retraining remain out of scope.

## 12. Preservation and scope confirmation

Chunk 1 and Chunk 2 functionality was preserved. The model, schema, and extractor SHA-256 values match those recorded in the existing Chunk 1/2 reports:

- `model\conflictradar.joblib`: `9b2f6276b57749d9ecc9c54f2dc0308fd20d0b5bbbe050b9108732f7b4b54d5f`
- `model\schema.json`: `4a91a0ad80a81cfdfc2d2898d57407b5ef7296cc2b26ffa2e7c110d3f64614cd`
- `pipeline\engine.py`: `3cb3a2c1433904750f965173f7707554f977f1b633ca8d134c19eecd79c30021`

No changes were made to the Python environment, prediction pipeline, trained model, backend implementation, or PostgreSQL schema. The work is limited to the requested local React dashboard and its frontend configuration and tests; no Chunk 4 work was started.

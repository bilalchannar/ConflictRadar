# ConflictRadar

ConflictRadar is a local research demo that analyzes two diverged Git branches and displays an existing frozen machine-learning model's conflict-risk score in a React dashboard.

It is a research candidate, not an automatic merge blocker. Scores are **uncalibrated model scores, not probabilities**.

## What it does

1. Loads configured repositories from local bare Git mirrors.
2. Lists branch pairs that have compatible two-sided divergence from a shared base.
3. Extracts the frozen model's Git-history features (25 original, 105 added in v4) and runs the Python predictor.
4. Saves the prediction, commit references, threshold decision, and feature details to PostgreSQL.
5. Shows results in the Dashboard, Results & history, and Model & performance pages.

The model, feature extractor, Python version, and database schema are kept as supplied with this project. The predictor checks the frozen model and extractor version/hash before inference.

## Architecture

```text
React + Vite dashboard
          │ /api requests
          ▼
Node.js + Express API ───── PostgreSQL
          │
          ├── Local bare Git mirrors
          └── Python 3.13 predictor
                 └── Frozen scikit-learn model + feature extractor
```

The API and database run locally. The UI does not upload repositories to a hosted ConflictRadar service.

## Requirements

- Windows PowerShell (commands below use PowerShell)
- Node.js 20 or later
- Python 3.13
- PostgreSQL 15 or a compatible PostgreSQL server
- Git for Windows
- Enough disk space for the four full-history Git mirrors

## Install

Run these commands from the project root:

```powershell
$root = 'C:\path\to\ConflictRadar' # Replace with the folder where you extracted the project.
Set-Location $root

py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pipeline\requirements.txt

npm ci --prefix backend
npm ci --prefix frontend

Copy-Item backend\.env.example backend\.env
notepad backend\.env
```

Edit `backend\.env` and set `DATABASE_URL` to a database and PostgreSQL user that already exist on your machine. For example:

```text
DATABASE_URL=postgresql://conflictradar:YOUR_LOCAL_PASSWORD@127.0.0.1:5432/conflictradar
```

Use your PostgreSQL port, database, username, and password. `npm run db:setup` creates the ConflictRadar table inside the selected database; it does not create the PostgreSQL database or user.

Create or update the four configured local Git mirrors:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-github-repositories.ps1
```

Mirrors are stored in `repositories\github\` and are intentionally excluded from Git because they contain large upstream histories. The setup script only updates mirrors whose origin matches the expected public GitHub repository.

## Start the application

Make sure PostgreSQL is running and `backend\.env` points to it. Set up the table once:

```powershell
npm --prefix backend run db:setup
```

Then use separate PowerShell terminals:

```powershell
# Terminal 1 — API
$root = 'C:\path\to\ConflictRadar' # Replace with the extracted project folder.
Set-Location $root
npm --prefix backend start
```

```powershell
# Terminal 2 — dashboard
$root = 'C:\path\to\ConflictRadar' # Replace with the extracted project folder.
Set-Location $root
npm --prefix frontend run dev -- --host 127.0.0.1
```

Open the local URL printed by Vite, usually `http://127.0.0.1:5173`.

## Test the app

PostgreSQL must be running for backend and browser integration tests. Run each suite from its indicated folder.

```powershell
# Backend API and PostgreSQL integration tests
$root = 'C:\path\to\ConflictRadar' # Replace with the extracted project folder.
Set-Location "$root\backend"
npm test
```

```powershell
# Python model and feature-extractor tests
$root = 'C:\path\to\ConflictRadar' # Replace with the extracted project folder.
Set-Location "$root\pipeline"
..\.venv\Scripts\python.exe -m unittest test_automated_suite.py -v
```

```powershell
# Browser-based UI tests (Playwright)
$root = 'C:\path\to\ConflictRadar' # Replace with the extracted project folder.
Set-Location "$root\frontend"
npm test
```

Playwright starts or reuses the configured API and Vite development server. If Chromium is not installed yet, install it once with:

```powershell
npx playwright install chromium
```

## Use the dashboard

1. On **Dashboard**, select a configured repository.
2. Select Branch A and Branch B from the compatible-pair dropdowns.
3. Run the analysis. The saved prediction opens in a details dialog.
4. Review saved results on **Results & history**.
5. Review frozen model metadata and held-out evaluation on **Model & performance**.

The current configured mirrors are `pallets/flask`, `fastapi/fastapi`, `encode/httpx`, and `psf/requests`. To add a repository, create a full-history bare mirror under `repositories\github\` and add its metadata/path to `backend\src\config.js`; restart the API afterward. The new repository must have a compatible pair of diverged branches to run an analysis.

## Data storage

Saved analyses are stored in the PostgreSQL table `public.conflict_analyses`. Each row includes the repository ID, branch names and commit SHAs, score, threshold, decision, timestamp, and prediction details (`JSONB`). The table is created from `backend\database\schema.sql`.

Use DBeaver or another PostgreSQL client with the same host, port, database, username, and password from `DATABASE_URL` to inspect the rows. The `.env` file itself is local configuration and must not be committed.

## Model and evaluation notes

- Model: frozen v4 blend of four `HistGradientBoostingClassifier` models and a logistic regression, version `4.0.0`. It uses the original 25 features plus 105 history features.
- Default balanced threshold: approximately `0.312`. Precision operating-point threshold: approximately `0.641`.
- Thresholds change the score classification cutoff; they do not change the underlying model score.
- Held-out results: F1 `0.625` on the original benchmark (v3: `0.575`) and `0.710` on a new sealed set of 2,715 merges from 10 repositories (v3: `0.701`). Full results, uncertainty and limits are in `evaluation/BENCHMARK.md`.
- A v5 candidate was tested on 22 further unseen repositories in December 2026. It did not pass its pre-registered rule, so v4 stays active. The candidate and its results are in `training_v5/`.
- Treat it as an advisory warning, not an automatic merge blocker.
- Labels come from native Git merge replays, not independently verified developer outcomes.
- `snapshot_conflict` (the observed trial-merge result) is one of the model's input features. A live trial merge is therefore not independent evidence of model performance.
- Do not claim accuracy on a new repository without a labeled test set and confusion matrix.
- To go back to v3, copy the files in `model/v3/` over `model/` and those in `evaluation/v3/` over `evaluation/`, then undo the v4 edits to the backend and tests with Git.

## Repository contents and exclusions

The repository includes the application source, frozen model, evaluation artifacts, tests, and reports. It intentionally excludes:

- `backend\.env` and other local secrets
- `node_modules`, `.venv`, and generated build/test output
- Local PostgreSQL data
- `repositories\github\` full-history Git mirrors
- Temporary inference/replay files under `work\`

See [`.gitignore`](.gitignore) for the complete exclusion list.

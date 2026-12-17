# ConflictRadar — Chunk 2 Report

**Status: COMPLETE.** The local Express API, Python inference bridge, and PostgreSQL persistence were implemented and exercised against the real prediction fixture. No frontend or later-stage GitHub workflow was started.

## 1. Environment and project documents

The supplied ConflictRadar SRS and proposal were reviewed before implementation. They specify Node.js, Express 4, Octokit, PostgreSQL, and the existing Python model. The narrower Chunk 2 requirements were followed: this is a configured local-repository demo, not a GitHub App integration.

Versions detected and used:

| Component | Detected / verified |
|---|---|
| Default Node.js / npm | 26.13.1 / 11.20.0 |
| Node.js / npm used for backend checks | 20.20.2 / 10.8.2 |
| Express | 4.22.3 |
| PostgreSQL | 15.20, local loopback cluster |
| Python inference environment | Existing `.venv`, Python 3.13.17 |
| Git fixture | Existing `testdata\prediction-fixture.git` |

The PostgreSQL cluster was initialized under the current user’s `%LOCALAPPDATA%\ConflictRadar\PostgreSQL15\data`, bound only to `127.0.0.1:55432`. Database credentials are in the ignored local `backend\.env`; none are committed or printed in this report.

## 2. Dependencies

The backend uses these exact npm versions, locked in `backend\package-lock.json`:

| Package | Version | Purpose |
|---|---:|---|
| `express` | 4.22.3 | REST API |
| `pg` | 8.16.3 | PostgreSQL client |
| `dotenv` | 16.6.1 | Local environment configuration |
| `@octokit/rest` | 21.1.1 | Dependency reserved for future GitHub integration; not used to access GitHub in this chunk |
| `supertest` | 7.1.4 | API integration tests |

`npm ci`, `npm run build`, `npm test`, and `npm audit` completed successfully; the final audit reported **0 vulnerabilities**. Octokit 22 produced a transitive package engine warning under Node 20, so the compatible Octokit 21 release was selected. Express was updated within major version 4 to resolve the initial audit findings.

No Python dependencies were installed, removed, or upgraded during this Chunk 2 work. Earlier conversation context records that FastAPI packages had already been added to the existing `.venv` during a superseded backend attempt; those pre-existing packages were not changed here. The model and Python source were not modified.

## 3. Files created or modified

```text
ConflictRadar\
  .gitignore                         Added backend node_modules/ and backend/.env
  CHUNK_2_REPORT.md                  This report
  backend\
    .env.example                     Credential-free configuration template
    package.json                     Scripts and pinned dependencies
    package-lock.json                Reproducible npm dependency lock
    database\
      schema.sql                     Minimal analysis table and timestamp index
    src\
      app.js                         Express routes and centralized error handling
      config.js                      Fixed fixture, Python, model, and env configuration
      database.js                    PostgreSQL pool, schema setup, and health check
      errors.js                      Typed API errors
      server.js                      Schema initialization and HTTP server startup
      scripts\setup-db.js            Standalone schema setup command
      services\
        analysis.service.js          Branch resolution, inference, SQL persistence/retrieval
        git.service.js               Configured fixture validation and real branch SHAs
        prediction.service.js        Safe Python child process and output validation
    tests\
      api.test.js                    PostgreSQL-backed endpoint/inference tests
```

`.env` is intentionally local and ignored. `backend\node_modules\` is also ignored.

## 4. Backend request flow

1. The API accepts only the configured `prediction-fixture` identifier; it does not accept a filesystem path or search the computer.
2. The Git service validates the configured bare repository and enumerates its actual `refs/heads` branch names and full commit SHAs.
3. `POST /api/analysis` validates the request, resolves both branch names, rejects identical branches or identical commit tips, and generates a Unix-seconds observation time.
4. The prediction service writes the unchanged predictor request contract (`repository_path`, `branch_a`, `branch_b`, `observed_at`) to a temporary JSON file. It invokes the existing project `.venv` Python interpreter and `pipeline\predict.py` with argument arrays, `--operating-point balanced`, and a 60-second timeout. It reads the generated JSON output and removes temporary files.
5. Only the Python/Git child-process environment has inherited `GIT_CONFIG_*` variables removed; the user’s global Git configuration and parent environment are not changed.
6. The actual prediction fields are preserved in PostgreSQL JSONB and returned from the API. SQL statements use parameters.

## 5. PostgreSQL schema

`backend\database\schema.sql` creates one `conflict_analyses` table containing:

- UUID analysis ID and repository ID
- Both branch names and validated 40-character commit SHAs
- Risk score, selected threshold, and above-threshold boolean
- Operating point, model status, snapshot conflict label, and analysis timestamp
- Complete original prediction JSON, including features and shared files

The table has checks for commit-SHA format, score/threshold bounds, and the binary snapshot label, plus a descending timestamp index. No additional tables or database features were introduced.

The server initializes the schema at startup. `npm run db:setup` also initializes it independently.

## 6. API endpoints

| Method and path | Behavior |
|---|---|
| `GET /api/health` | Reports API status and PostgreSQL connectivity |
| `GET /api/repositories` | Returns the single configured local fixture |
| `GET /api/repositories/:repositoryId/branches` | Returns real branch names and full commit SHAs |
| `POST /api/analysis` | Runs the unchanged Python predictor and persists its actual result |
| `GET /api/analysis` | Returns saved analyses newest first |
| `GET /api/analysis/:id` | Returns one saved analysis and prediction details |

Unknown repositories/branches and analyses return not-found responses; invalid request fields and IDs return client errors. Prediction subprocess failures return gateway errors, and the API does not persist a failed prediction.

## 7. Tests and live endpoint verification

The automated suite ran against the local PostgreSQL 15 database and actual Git fixture:

```text
8 tests passed
0 failed
0 skipped
```

The tests cover database health, configured repository listing, real branch SHAs, invalid repository/branch and request handling, same-branch rejection, real Python inference, all 25 feature fields, output preservation, SQL persistence, history/detail retrieval, and Python-process failure handling. The expected negative subprocess case logged `ENOENT`, returned HTTP 502, and did not insert a row.

After the clean npm install, the Express server was started and live HTTP requests confirmed:

- Health: `healthy`, database: `connected`
- Repository listing: one configured repository
- Branch listing: `main`, `source`, and `target`, each with a full 40-character SHA
- Valid analysis: returned and saved an actual model result
- Analysis history: returned the new record first
- Single-analysis retrieval: returned the same score and prediction details
- Direct SQL lookup: stored row matched the API result
- Direct invocation of the unchanged Python predictor with the exact same SHAs and `observed_at`: JSON output matched the API prediction exactly

The valid request was:

```json
{
  "repositoryId": "prediction-fixture",
  "branchA": "target",
  "branchB": "source"
}
```

Resolved commits were `5072d31ccbe1665957dc31aacf0852f6ad3c73c8` (target) and `76c89134917dfc7b959b3b554257aba3c4be8709` (source). The predictor request used the fixture path and `observed_at: 1796910432`.

## 8. Actual prediction and API response

The live API analysis ID was `cee42f7a-fe4f-41aa-b4df-88b3822525a0`, created at `2026-12-10T13:47:14.714Z`. The direct Python comparison and database-row comparison both passed.

Actual prediction fields returned by the API:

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
    "divergence_hours": 0.9058333333333334,
    "last_commit_gap_hours": 0.016666666666666666,
    "snapshot_conflict": 1
  },
  "shared_files": ["conflict.txt"],
  "snapshot_conflict": 1,
  "observed_at": 1796910432,
  "feature_version": "1.0.0"
}
```

The API response also includes the analysis ID, repository ID, branch names and commit SHAs, and analysis timestamp. Prediction fields are available at the response top level and in the nested `prediction` object. The score is **uncalibrated**; it is not a calibrated probability or a guarantee that a merge will conflict.

## 9. Model and pipeline integrity

SHA-256 checks after the backend integration and prediction run matched the previously recorded Chunk 1 values:

| Existing file | SHA-256 |
|---|---|
| `model\conflictradar.joblib` | `9b2f6276b57749d9ecc9c54f2dc0308fd20d0b5bbbe050b9108732f7b4b54d5f` |
| `model\schema.json` | `4a91a0ad80a81cfdfc2d2898d57407b5ef7296cc2b26ffa2e7c110d3f64614cd` |
| `pipeline\engine.py` | `3cb3a2c1433904750f965173f7707554f977f1b633ca8d134c19eecd79c30021` |

The model, schema, extractor, predictor, fixture, and existing Python virtual environment were not changed by this implementation.

## 10. Setup and startup

From `ConflictRadar\backend`:

```powershell
# Configure a local database URL in the ignored .env file.
Copy-Item .env.example .env
# Create the PostgreSQL role/database once, then set DATABASE_URL in .env.

npm ci
npm run db:setup
npm run build
npm test
npm start
```

For the PostgreSQL cluster created during verification, start it first if it has been stopped:

```powershell
$pgRoot = Join-Path $env:LOCALAPPDATA 'ConflictRadar\PostgreSQL15\pgsql'
$data = Join-Path $env:LOCALAPPDATA 'ConflictRadar\PostgreSQL15\data'
$log = Join-Path $env:LOCALAPPDATA 'ConflictRadar\PostgreSQL15\logs\postgresql.log'
& (Join-Path $pgRoot 'bin\pg_ctl.exe') -D $data -l $log -o '-h 127.0.0.1 -p 55432' -w start
```

Use the PostgreSQL host, port, database, and app-role credentials in `backend\.env` (`DATABASE_URL`). The example file contains placeholders only. The API listens on `127.0.0.1:8000` by default.

## 11. Errors, limitations, and out-of-scope work

- The first Octokit choice produced a Node 20 engine warning through a transitive dependency. A Node-20-compatible Octokit 21 release was used instead. The initial Express 4.21.2 dependency audit findings were resolved by pinning Express 4.22.3; the final audit is clean.
- One test initially read Supertest response fields from the wrong object level. The assertion was corrected to read `response.body`; the final suite passes.
- An ad-hoc comparison helper initially resolved `pg` relative to the workspace root rather than the backend. It was corrected to use the backend dependency location; direct prediction and SQL comparisons then passed.
- The model remains a `research_candidate` and emits an uncalibrated score. Inference requires local Git history containing both commits and uses the existing model’s limits and validation rules.
- Only the configured local fixture workflow is implemented. Octokit is present as a dependency for future use, but no GitHub API calls, OAuth/App installation, webhooks, or PR comments were implemented.
- No React/Flutter frontend, analytics, merge-order suggestions, team features, feedback loop, or model training/replacement was implemented.

## 12. Chunk 2 completion status

**Complete.** Express runs on the detected Node 20 runtime; PostgreSQL 15 connectivity and persistence were verified; configured branches resolved to real full SHAs; the existing Python predictor ran through the API; its exact output was returned, compared with a direct run, saved, and retrieved. Automated tests passed, the final npm audit reported zero vulnerabilities, and the original model and Python pipeline remain unchanged. Work stops here at Chunk 2.

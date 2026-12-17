# ConflictRadar — Existing Automated Testing Setup Report

**Inspection date:** 2026-12-13  
**Project:** ConflictRadar  
**Inspection type:** Read-only testing setup audit  
**Tests executed:** No tests were executed  
**Project files modified during inspection:** None

---

## 1. Executive Summary

ConflictRadar has a partial automated testing setup.

The project currently uses:

- Node.js `node:test` for backend and frontend utility tests
- Supertest for backend HTTP and integration tests
- Python `unittest` for ML feature, replay and threshold-selection tests
- A live PostgreSQL database in the backend integration test suite
- A real Python predictor and local Git fixture in backend/ML tests

The project does not currently use:

- Selenium
- Java
- JUnit or TestNG
- Maven or Gradle
- Playwright
- Cypress
- React Testing Library
- Vitest
- Project-level CI/CD workflows

---

## 2. Current Testing Frameworks

| Area | Framework | Status |
|---|---|---|
| Backend API | Node.js `node:test` + Supertest | Configured |
| Backend/database integration | `node:test` + Supertest + PostgreSQL `pg` | Configured |
| Frontend utilities | Node.js `node:test` | Configured |
| React component testing | None | Missing |
| Python ML pipeline | Python `unittest` | Configured |
| Python model selection | Python `unittest` | Configured |
| Browser automation | None | Missing |
| Selenium WebDriver | None | Missing |
| Integration testing | Partial backend integration suite | Partially configured |
| CI/CD test automation | None | Missing |

---

## 3. Selenium and Java Inspection

### 3.1 Selenium

Selenium is not configured in ConflictRadar.

No Selenium dependency was found in:

- `backend/package.json`
- `frontend/package.json`
- `pipeline/requirements.txt`
- Project source directories
- Project test directories

No Selenium WebDriver setup or Selenium browser test class exists.

### 3.2 Java

Java and Java compiler executables are available on the host machine:

- `java`
- `javac`
- Apache Maven `mvn`

The following are not available as project wrappers:

- Maven wrapper
- Gradle
- Gradle wrapper

### 3.3 JUnit and TestNG

No JUnit dependency or JUnit test class exists.

No TestNG dependency or TestNG test suite exists.

### 3.4 Selenium + Java Conclusion

| Item | Project status |
|---|---|
| Selenium dependency | Not present |
| Java source code | Not present |
| Maven `pom.xml` | Not present |
| Gradle configuration | Not present |
| JUnit/TestNG | Not present |
| Selenium WebDriver setup | Not present |
| Selenium browser test class | Not present |

**Final result:** Selenium + Java is not installed or configured as part of ConflictRadar. Java and Maven are only available at machine level and are unrelated to the current project.

---

## 4. Existing Automated Test Files

### 4.1 Backend API Integration Tests

**File:** [backend/tests/api.test.js](</E:/Final Year Project/Implementation/ConflictRadar/backend/tests/api.test.js>)

**Framework:**

- Node.js `node:test`
- Supertest
- PostgreSQL `pg`

**Test count:** 9

| Test | Functionality verified |
|---|---|
| Health check | PostgreSQL connectivity and healthy/degraded response fields |
| Repository listing | Only the configured local repository is returned |
| Branch listing | Real branch names and full 40-character SHAs |
| Unknown repository/branch | 404 behavior for unknown repository and branch |
| Same branch/invalid request | Same-branch 422 and invalid-request 400 behavior |
| Real prediction | Python prediction, 25 features, SQL persistence and retrieval |
| Unknown analysis ID | 404 and malformed-ID 400 behavior |
| Python process failure | 502 gateway behavior and no database insertion |
| Undiverged branches | 422 divergence error and no database insertion |

**Executable:** Yes, with PostgreSQL, the `.env` database configuration, the local fixture and the project Python virtual environment.

**Duplication:** No direct duplicate tests. Several test functions include two closely related assertions.

### 4.2 Frontend API Tests

**File:** [frontend/tests/api.test.js](</E:/Final Year Project/Implementation/ConflictRadar/frontend/tests/api.test.js>)

**Framework:**

- Node.js `node:test`
- Native `fetch` mocking

**Test count:** 4

| Test | Functionality verified |
|---|---|
| Successful JSON response | API data parsing |
| JSON backend error | Non-2xx error-message handling |
| Invalid JSON | Invalid JSON response handling |
| Connection failure | Backend-unavailable error handling |

**Executable:** Yes.

**Duplication:** No.

### 4.3 Frontend Risk Utility Tests

**File:** [frontend/tests/risk.test.js](</E:/Final Year Project/Implementation/ConflictRadar/frontend/tests/risk.test.js>)

**Framework:** Node.js `node:test`

**Test count:** 2

| Test | Functionality verified |
|---|---|
| Risk bands | Above-threshold, near-threshold and below-threshold labels |
| Invalid display values | Invalid score and timestamp formatting |

**Executable:** Yes.

**Duplication:** No.

### 4.4 Python Feature and Replay Tests

**File:** [pipeline/test_pipeline.py](</E:/Final Year Project/Implementation/ConflictRadar/pipeline/test_pipeline.py>)

**Framework:**

- Python `unittest`
- `pygit2`
- Native Git merge replay

**Test count:** 6

| Test | Functionality verified |
|---|---|
| Batch replay | Clean, conflict and unknown replay states |
| Early snapshot | Snapshot reconstruction and 25-feature contract |
| Hunk overlap | Line-range overlap and future-commit rejection |
| Shared changes | Shared-file, overlap and author/churn features |
| Non-overlapping lines | Clean replay for shared file with separate changed lines |
| Fast-forward rejection | Fast-forward pair rejection |

**Executable:** Yes with the project `.venv` and native Git.

**Duplication:** No direct duplicates.

### 4.5 Python Threshold and Selection Tests

**File:** [pipeline/test_selection.py](</E:/Final Year Project/Implementation/ConflictRadar/pipeline/test_selection.py>)

**Framework:**

- Python `unittest`
- NumPy
- scikit-learn metrics

**Test count:** 3

| Test | Functionality verified |
|---|---|
| Exhaustive threshold search | Selected threshold reaches the maximum F-beta value |
| Repository-family folds | Validation folds are disjoint and cover every row |
| Precision objective | Precision threshold reduces false positives |

**Executable:** Yes with the project `.venv`.

**Duplication:** No.

---

## 5. Total Automated Test Case Count

| Framework | Test files | Test cases |
|---|---:|---:|
| Node.js backend | 1 | 9 |
| Node.js frontend API | 1 | 4 |
| Node.js frontend risk utilities | 1 | 2 |
| Python pipeline | 1 | 6 |
| Python threshold selection | 1 | 3 |
| Selenium | 0 | 0 |
| JUnit/TestNG | 0 | 0 |
| React component testing | 0 | 0 |
| Browser automation | 0 | 0 |
| **Project total** | **5** | **24** |

The count represents top-level test functions or test methods. Individual assertions inside each test are not included as separate test cases.

---

## 6. Package and Script Configuration

### 6.1 Backend

File: [backend/package.json](</E:/Final Year Project/Implementation/ConflictRadar/backend/package.json>)

```json
{
  "scripts": {
    "build": "node --check src/server.js",
    "start": "node src/server.js",
    "dev": "node --watch src/server.js",
    "test": "node --test tests/api.test.js",
    "db:setup": "node src/scripts/setup-db.js"
  },
  "devDependencies": {
    "supertest": "7.1.4"
  }
}
```

Backend testing dependencies:

- Supertest 7.1.4
- Express 4.22.3
- PostgreSQL `pg` 8.16.3

No separate backend test configuration file or test database setup script is present.

### 6.2 Frontend

File: [frontend/package.json](</E:/Final Year Project/Implementation/ConflictRadar/frontend/package.json>)

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "test": "node --test",
    "preview": "vite preview"
  }
}
```

Frontend testing dependencies:

- Node.js `node:test`

Missing frontend testing dependencies:

- Vitest
- React Testing Library
- Playwright or Cypress
- Browser binary/WebDriver setup
- Component coverage configuration

### 6.3 Python

File: [pipeline/requirements.txt](</E:/Final Year Project/Implementation/ConflictRadar/pipeline/requirements.txt>)

Python testing framework:

- Standard-library `unittest`

Pinned runtime dependencies:

- scikit-learn 1.8.0
- NumPy 2.4.2
- joblib 1.5.3
- matplotlib 3.11.2
- pygit2 1.20.1

No pytest or dedicated test requirements file is present.

### 6.4 Maven and Gradle

No project-level:

- `pom.xml`
- Maven wrapper
- `build.gradle`
- `build.gradle.kts`
- Gradle wrapper

---

## 7. Existing Test Execution Commands

### Backend

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\backend"
npm test
npm run build
```

Expected test runner:

```text
node --test tests/api.test.js
```

### Frontend

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar\frontend"
npm test
npm run build
npm run dev -- --host 127.0.0.1
```

Expected test runner:

```text
node --test
```

### Python Pipeline

```powershell
Set-Location "E:\Final Year Project\Implementation\ConflictRadar"
.\.venv\Scripts\python.exe pipeline\test_pipeline.py
.\.venv\Scripts\python.exe pipeline\test_selection.py
```

### Browser Testing

No browser test execution command exists.

No Selenium command exists.

No Playwright command exists.

No Cypress command exists.

---

## 8. CI/CD Testing Configuration

No project-level CI/CD configuration was found.

Missing:

- `.github/workflows/*.yml`
- Jenkinsfile
- Azure Pipelines configuration
- GitLab CI configuration
- Automated backend test workflow
- Automated frontend test workflow
- Automated Python test workflow
- Automated browser test workflow
- PostgreSQL CI service setup
- Test reporting artifacts

Package dependency directories contain third-party workflows inside `node_modules`, but these are package-maintainer files and are not ConflictRadar CI configuration.

---

## 9. Missing Dependencies and Configuration

### Selenium/Java setup

- Selenium Java dependency
- WebDriverManager or browser-driver installation
- Chrome/Firefox WebDriver binary setup
- Selenium test source folder
- JUnit or TestNG runner
- Maven/Gradle project configuration

### React setup

- Vitest or Jest
- React Testing Library
- Component test environment
- Mock API setup
- Component coverage configuration

### Browser setup

- Playwright or Cypress
- Browser binaries
- E2E test configuration
- Base URL configuration
- Trace/screenshot/video configuration

### Backend setup

- Isolated test PostgreSQL database
- Test setup/cleanup hooks
- Invalid JSON tests
- Database failure tests
- Python timeout tests
- Malformed prediction tests

### CI setup

- Project test workflow
- PostgreSQL service container
- Python 3.13 setup
- Node 20 setup
- Frontend build verification
- Backend build and test verification
- Python test verification
- Browser E2E verification

---

## 10. Recommended Framework

### Preferred recommendation

Keep the existing:

- Node.js `node:test`
- Supertest
- Python `unittest`

Add:

- Playwright for browser end-to-end testing
- Vitest or Jest with React Testing Library for React component testing
- A dedicated PostgreSQL test database
- GitHub Actions or another project-level CI workflow

### Why Selenium + Java is not recommended now

Selenium + Java would introduce a separate Java/Maven test architecture into a primarily JavaScript and Python project.

For ConflictRadar, Playwright is a better browser-testing fit because:

- The frontend is React/Vite/JavaScript.
- Playwright works directly with the browser and JavaScript ecosystem.
- It can test the complete dashboard workflow.
- It can inspect browser console and network behavior.
- It supports Chromium, Firefox and WebKit.
- It can run efficiently inside GitHub Actions.

Selenium + Java should only be selected if it is explicitly required by the university evaluation or project-specific instructions.

---

## 11. Final Inspection Result

ConflictRadar has a small but useful existing test setup:

- 24 existing automated test functions/methods
- 9 backend/API integration tests
- 6 frontend utility tests
- 9 Python ML tests
- No Selenium/JUnit/TestNG setup
- No Java/Maven project configuration
- No React component test setup
- No browser E2E test setup
- No CI/CD testing workflow

The existing tests provide a solid base for backend, utility and ML unit testing. Browser testing and React component testing are the main automation gaps.

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const request = require("supertest");
const { createApp } = require("../src/app");
const { createPool, initializeSchema } = require("../src/database");
const { settings } = require("../src/config");
const {
  findAncestorBranchPair,
  findDivergedBranchPair,
} = require("./helpers/repository-scenarios");

const pool = createPool();
const { app } = createApp({ pool });

test.before(async () => {
  await initializeSchema(pool, settings.schemaPath);
});

test.after(async () => {
  await pool.end();
});

// ATC-06: Backend health and database connectivity.
test("ATC-06 - health reports the live PostgreSQL connection", async () => {
  const response = await request(app).get("/api/health").expect(200);
  assert.deepEqual(response.body, {
    status: "healthy",
    service: "ConflictRadar API",
    database: "connected",
  });
});

// ATC-07: Configured repository and real branch references.
test("ATC-07 - all four configured repositories expose real branch SHAs", async () => {
  const repositoryResponse = await request(app)
    .get("/api/repositories")
    .expect(200);

  const repositories = repositoryResponse.body.repositories;
  assert.deepEqual(
    repositories.map(({ repository_id }) => repository_id).sort(),
    ["fastapi", "flask", "httpx", "requests"],
  );
  assert.equal(settings.defaultOperatingPoint, "balanced");
  assert.equal(settings.defaultThreshold, 0.3268790762894316);

  const expectedRepositories = {
    flask: ["pallets/flask", "https://github.com/pallets/flask"],
    fastapi: ["fastapi/fastapi", "https://github.com/fastapi/fastapi"],
    httpx: ["encode/httpx", "https://github.com/encode/httpx"],
    requests: ["psf/requests", "https://github.com/psf/requests"],
  };
  for (const repository of repositories) {
    const [fullName, githubUrl] = expectedRepositories[repository.repository_id];
    assert.equal(repository.full_name, fullName);
    assert.equal(repository.name, fullName);
    assert.equal(repository.github_url, githubUrl);
    assert.ok(repository.branch_count >= 2);
    assert.equal(repository.default_threshold, settings.defaultThreshold);
    const branchResponse = await request(app)
      .get(`/api/repositories/${repository.repository_id}/branches`)
      .expect(200);
    const branchRecords = branchResponse.body.branches;
    assert.equal(branchRecords.length, repository.branch_count);
    assert.ok(branchRecords.some((branch) => branch.name === settings.repositories[repository.repository_id].baseBranch));
    for (const branch of branchRecords) {
      assert.match(branch.commit_sha, /^[0-9a-f]{40}$/);
      assert.equal(
        branch.branch_url,
        `${githubUrl}/tree/${branch.name.split("/").map(encodeURIComponent).join("/")}`,
      );
      assert.equal(branch.commit_url, `${githubUrl}/commit/${branch.commit_sha}`);
    }
  }
});

// ATC-08: Input validation, same-branch and unknown branch checks.
test("ATC-08 - API rejects invalid analysis requests", async () => {
  const repository = settings.repositories.flask;
  const pair = await findDivergedBranchPair(repository);
  await request(app)
    .post("/api/analysis")
    .send({
      repositoryId: repository.repositoryId,
      branchA: pair.branchA.name,
      branchB: pair.branchA.name,
    })
    .expect(422);

  await request(app)
    .post("/api/analysis")
    .send({
      repositoryId: repository.repositoryId,
      branchA: "--help",
      branchB: pair.branchB.name,
    })
    .expect(400);

  await request(app)
    .post("/api/analysis")
    .send({
      repositoryId: repository.repositoryId,
      branchA: pair.branchA.name,
      branchB: "missing-branch",
    })
    .expect(404);

  for (const threshold of [-0.01, 1.01, "0.4", null, ""]) {
    await request(app)
      .post("/api/analysis")
      .send({
        repositoryId: repository.repositoryId,
        branchA: pair.branchA.name,
        branchB: pair.branchB.name,
        threshold,
      })
      .expect(400)
      .expect((response) => {
        assert.equal(response.body.error.code, "invalid_threshold");
      });
  }

  await request(app)
    .get("/api/repositories/not-configured/branches")
    .expect(404);
});

// ATC-09: Real API-to-Python prediction response.
test("ATC-09 - API runs the real predictor for all four repositories and honors a custom threshold", async () => {
  const createdIds = [];
  try {
    for (const repository of Object.values(settings.repositories)) {
      const pair = await findDivergedBranchPair(repository);
      const selectedThreshold =
        repository.repositoryId === "flask" ? 0.4 : undefined;
      const response = await request(app)
        .post("/api/analysis")
        .send({
          repositoryId: repository.repositoryId,
          branchA: pair.branchA.name,
          branchB: pair.branchB.name,
          ...(selectedThreshold === undefined
            ? {}
            : { threshold: selectedThreshold }),
        })
        .expect(201);

      const result = response.body;
      createdIds.push(result.analysis_id);
      assert.match(result.analysis_id, /^[0-9a-f-]{36}$/i);
      assert.equal(result.repository_id, repository.repositoryId);
      assert.equal(result.repository_name, repository.name);
      assert.equal(result.repository_url, repository.githubUrl);
      assert.equal(result.branch_a.name, pair.branchA.name);
      assert.equal(result.branch_b.name, pair.branchB.name);
      assert.match(result.branch_a.commit_sha, /^[0-9a-f]{40}$/);
      assert.match(result.branch_b.commit_sha, /^[0-9a-f]{40}$/);
      assert.equal(result.branch_a.commit_sha, pair.branchA.commit_sha);
      assert.equal(result.branch_b.commit_sha, pair.branchB.commit_sha);
      assert.equal(result.branch_a.branch_url, pair.branchA.branch_url);
      assert.equal(result.branch_b.branch_url, pair.branchB.branch_url);
      assert.equal(result.branch_a.commit_url, pair.branchA.commit_url);
      assert.equal(result.branch_b.commit_url, pair.branchB.commit_url);
      assert.equal(result.operating_point, "balanced");
      assert.equal(result.model_version, "1.0.0");
      assert.equal(
        result.threshold,
        selectedThreshold ?? settings.defaultThreshold,
      );
      assert.equal(
        result.threshold_source,
        selectedThreshold === undefined ? "model_default" : "custom",
      );
      assert.equal(result.risk_score_kind, "uncalibrated_model_score");
      assert.equal(result.model_status, "research_candidate");
      assert.equal(Object.keys(result.features).length, 25);
      assert.ok(Array.isArray(result.shared_files));
      assert.equal(result.snapshot_conflict, result.features.snapshot_conflict);
      assert.equal(result.above_threshold, result.risk_score >= result.threshold);
      assert.ok(result.prediction);
    }
  } finally {
    if (createdIds.length > 0) {
      await pool.query(
        "DELETE FROM conflict_analyses WHERE analysis_id = ANY($1::uuid[])",
        [createdIds],
      );
    }
  }
});

// ATC-10: Invalid analysis ID and undiverged-branch behavior.
test("ATC-10 - API rejects invalid IDs and undiverged branch pairs", async () => {
  await request(app)
    .get("/api/analysis/not-an-id")
    .expect(400);

  await request(app)
    .get("/api/analysis/00000000-0000-4000-8000-000000000000")
    .expect(404);

  const repository = settings.repositories.flask;
  const pair = await findAncestorBranchPair(repository);
  const before = await pool.query(
    `SELECT COUNT(*)::int AS count FROM conflict_analyses
     WHERE repository_id = $1 AND branch_a = $2 AND branch_b = $3`,
    [repository.repositoryId, pair.branchA.name, pair.branchB.name],
  );
  const response = await request(app)
    .post("/api/analysis")
    .send({
      repositoryId: repository.repositoryId,
      branchA: pair.branchA.name,
      branchB: pair.branchB.name,
    })
    .expect(422);

  assert.equal(response.body.error.code, "branches_not_diverged");
  const matching = await pool.query(
    `SELECT COUNT(*)::int AS count FROM conflict_analyses
     WHERE repository_id = $1 AND branch_a = $2 AND branch_b = $3`,
    [repository.repositoryId, pair.branchA.name, pair.branchB.name],
  );
  assert.equal(matching.rows[0].count, before.rows[0].count);
});

const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const { createApp } = require("../src/app");
const { createPool, initializeSchema } = require("../src/database");
const { settings } = require("../src/config");
const { findDivergedBranchPair } = require("./helpers/repository-scenarios");

const pool = createPool();
const { app } = createApp({ pool });
const createdAnalysisIds = [];

async function createFixtureAnalysis(
  repositoryId = "flask",
  threshold,
) {
  const repository = settings.repositories[repositoryId];
  const pair = await findDivergedBranchPair(repository);
  const response = await request(app)
    .post("/api/analysis")
    .send({
      repositoryId,
      branchA: pair.branchA.name,
      branchB: pair.branchB.name,
      ...(threshold === undefined ? {} : { threshold }),
    })
    .expect(201);
  createdAnalysisIds.push(response.body.analysis_id);
  return { ...response.body, pair };
}

test.before(async () => {
  await initializeSchema(pool, settings.schemaPath);
});

test.after(async () => {
  if (createdAnalysisIds.length > 0) {
    await pool.query(
      "DELETE FROM conflict_analyses WHERE analysis_id = ANY($1::uuid[])",
      [createdAnalysisIds],
    );
  }
  await pool.end();
});

// ATC-11: Direct SQL persistence of the complete prediction.
test("ATC-11 - PostgreSQL stores the complete prediction JSON", async () => {
  const result = await createFixtureAnalysis("flask", 0.4);
  const stored = await pool.query(
    "SELECT * FROM conflict_analyses WHERE analysis_id = $1",
    [result.analysis_id],
  );

  assert.equal(stored.rows.length, 1);
  assert.equal(stored.rows[0].repository_id, "flask");
  assert.equal(stored.rows[0].branch_a, result.pair.branchA.name);
  assert.equal(stored.rows[0].branch_b, result.pair.branchB.name);
  assert.match(stored.rows[0].commit_sha_a, /^[0-9a-f]{40}$/);
  assert.match(stored.rows[0].commit_sha_b, /^[0-9a-f]{40}$/);
  assert.equal(stored.rows[0].risk_score, result.risk_score);
  assert.equal(stored.rows[0].threshold, result.threshold);
  assert.equal(stored.rows[0].above_threshold, result.above_threshold);
  assert.equal(stored.rows[0].threshold, 0.4);
  assert.equal(result.threshold_source, "custom");
  assert.deepEqual(stored.rows[0].prediction_details, result.prediction);
});

// ATC-12: Saved analysis history retrieval.
test("ATC-12 - history is newest first and keeps each analysis threshold", async () => {
  const earlier = await createFixtureAnalysis("flask", 0.2);
  const later = await createFixtureAnalysis("flask", 0.8);
  const history = await request(app).get("/api/analysis").expect(200);

  assert.ok(history.body.count >= 2);
  const earlierIndex = history.body.results.findIndex(
    (analysis) => analysis.analysis_id === earlier.analysis_id,
  );
  const laterIndex = history.body.results.findIndex(
    (analysis) => analysis.analysis_id === later.analysis_id,
  );
  assert.ok(earlierIndex >= 0);
  assert.ok(laterIndex >= 0);
  assert.ok(laterIndex < earlierIndex);
  assert.equal(history.body.results[earlierIndex].threshold, 0.2);
  assert.equal(history.body.results[laterIndex].threshold, 0.8);
  assert.equal(history.body.results[earlierIndex].repository_name, "pallets/flask");
});

// ATC-13: Individual saved analysis detail retrieval.
test("ATC-13 - individual analysis retrieval preserves prediction details", async () => {
  const result = await createFixtureAnalysis("fastapi", 0.25);
  const detail = await request(app)
    .get(`/api/analysis/${result.analysis_id}`)
    .expect(200);

  assert.equal(detail.body.analysis_id, result.analysis_id);
  assert.equal(detail.body.repository_name, "fastapi/fastapi");
  assert.deepEqual(detail.body.prediction, result.prediction);
  assert.equal(detail.body.risk_score, result.risk_score);
  assert.equal(detail.body.threshold, result.threshold);
  assert.equal(detail.body.threshold_source, "custom");
  assert.equal(detail.body.model_version, "1.0.0");
  assert.match(detail.body.branch_a.commit_sha, /^[0-9a-f]{40}$/);
  assert.match(detail.body.branch_b.commit_sha, /^[0-9a-f]{40}$/);
  assert.deepEqual(detail.body.shared_files, result.shared_files);
  assert.equal(
    Object.keys(detail.body.features).length,
    25,
  );
});

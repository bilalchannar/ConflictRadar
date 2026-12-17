const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const request = require("supertest");
const { createApp } = require("../src/app");
const { createPool, initializeSchema } = require("../src/database");
const { settings } = require("../src/config");
const { findDivergedBranchPair } = require("./helpers/repository-scenarios");

const pool = createPool();

test.before(async () => {
  await initializeSchema(pool, settings.schemaPath);
});

test.after(async () => {
  await pool.end();
});

// ATC-18: Missing Python executable recovery and no-persistence behavior.
test("ATC-18 - missing Python process returns an error and does not persist", async () => {
  const repository = settings.repositories.flask;
  const pair = await findDivergedBranchPair(repository);
  const failureSettings = {
    ...settings,
    pythonExecutable: path.join(settings.projectRoot, "missing-python.exe"),
  };
  const failureApp = createApp({
    pool,
    settings: failureSettings,
  }).app;

  const before = await pool.query(
    `SELECT COUNT(*)::int AS count FROM conflict_analyses
     WHERE repository_id = $1 AND branch_a = $2 AND branch_b = $3 AND threshold = $4`,
    [repository.repositoryId, pair.branchA.name, pair.branchB.name, 0.1234567],
  );

  const response = await request(failureApp)
    .post("/api/analysis")
    .send({
      repositoryId: repository.repositoryId,
      branchA: pair.branchA.name,
      branchB: pair.branchB.name,
      threshold: 0.1234567,
    })
    .expect(502);

  assert.equal(response.body.error.code, "prediction_failed");
  assert.match(response.body.error.message, /failed to produce a result/i);

  const after = await pool.query(
    `SELECT COUNT(*)::int AS count FROM conflict_analyses
     WHERE repository_id = $1 AND branch_a = $2 AND branch_b = $3 AND threshold = $4`,
    [repository.repositoryId, pair.branchA.name, pair.branchB.name, 0.1234567],
  );
  assert.equal(after.rows[0].count, before.rows[0].count);
});

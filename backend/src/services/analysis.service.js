const { randomUUID } = require("node:crypto");
const { ApiError } = require("../errors");
const { getRepository, resolveBranch } = require("./git.service");

function toResponse(row, settings) {
  const prediction = row.prediction_details;
  const repository = settings?.repositories[row.repository_id];
  const branchUrl = (branch) => repository
    ? `${repository.githubUrl}/tree/${branch.split("/").map(encodeURIComponent).join("/")}`
    : undefined;
  const commitUrl = (sha) => repository
    ? `${repository.githubUrl}/commit/${sha.trim()}`
    : undefined;
  return {
    analysis_id: row.analysis_id,
    repository_id: row.repository_id,
    repository_name: repository?.fullName || repository?.name || row.repository_id,
    repository_url: repository?.githubUrl || prediction.repository_url,
    branch_a: {
      name: row.branch_a,
      commit_sha: row.commit_sha_a.trim(),
      branch_url: branchUrl(row.branch_a),
      commit_url: commitUrl(row.commit_sha_a),
    },
    branch_b: {
      name: row.branch_b,
      commit_sha: row.commit_sha_b.trim(),
      branch_url: branchUrl(row.branch_b),
      commit_url: commitUrl(row.commit_sha_b),
    },
    analysis_timestamp: row.analysis_timestamp,
    ...prediction,
    prediction,
  };
}

async function createAnalysis({ body, pool, settings, predictionService }) {
  const repository = await getRepository(body.repositoryId, settings);
  const branchA = await resolveBranch(repository, body.branchA);
  const branchB = await resolveBranch(repository, body.branchB);

  if (branchA.commit_sha === branchB.commit_sha) {
    throw new ApiError(
      422,
      "branches_not_diverged",
      "Select two branches that point to different commits.",
    );
  }

  const observedAt = Math.floor(Date.now() / 1000);
  const rawPrediction = await predictionService(
    {
      repositoryPath: repository.path,
      branchASha: branchA.commit_sha,
      branchBSha: branchB.commit_sha,
      observedAt,
      threshold: body.threshold,
    },
    settings,
  );
  const prediction = {
    ...rawPrediction,
    repository_url: repository.githubUrl,
  };
  const analysisId = randomUUID();
  const timestamp = new Date().toISOString();
  const { rows } = await pool.query(
    `INSERT INTO conflict_analyses (
       analysis_id, repository_id, branch_a, branch_b, commit_sha_a, commit_sha_b,
       risk_score, threshold, above_threshold, operating_point, model_status,
       snapshot_conflict, analysis_timestamp, prediction_details
     ) VALUES (
       $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14::jsonb
     )
     RETURNING *`,
    [
      analysisId,
      repository.repositoryId,
      branchA.name,
      branchB.name,
      branchA.commit_sha,
      branchB.commit_sha,
      prediction.risk_score,
      prediction.threshold,
      prediction.above_threshold,
      prediction.operating_point,
      prediction.model_status,
      prediction.snapshot_conflict,
      timestamp,
      JSON.stringify(prediction),
    ],
  );

  return toResponse(rows[0], settings);
}

async function listAnalyses(pool, settings) {
  const { rows } = await pool.query(
    "SELECT * FROM conflict_analyses ORDER BY analysis_timestamp DESC",
  );
  return rows.map((row) => toResponse(row, settings));
}

async function getAnalysis(pool, analysisId, settings) {
  const { rows } = await pool.query(
    "SELECT * FROM conflict_analyses WHERE analysis_id = $1",
    [analysisId],
  );
  if (rows.length === 0) {
    throw new ApiError(404, "analysis_not_found", "Analysis was not found.");
  }
  return toResponse(rows[0], settings);
}

module.exports = { createAnalysis, getAnalysis, listAnalyses };

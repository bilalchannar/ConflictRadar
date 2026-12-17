const express = require("express");
const { settings: defaultSettings } = require("./config");
const { checkDatabase, createPool } = require("./database");
const { ApiError } = require("./errors");
const { runPrediction } = require("./services/prediction.service");
const { getModelPerformance } = require("./services/model-performance.service");
const {
  createAnalysis,
  getAnalysis,
  listAnalyses,
} = require("./services/analysis.service");
const {
  getCompatibleBranchPairs,
  getRepository,
  listBranches,
  listRepositories,
} = require("./services/git.service");

const analysisIdPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function asyncRoute(handler) {
  return (req, res, next) => {
    Promise.resolve(handler(req, res, next)).catch(next);
  };
}

function validateAnalysisBody(body) {
  if (
    !body ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    typeof body.repositoryId !== "string" ||
    typeof body.branchA !== "string" ||
    typeof body.branchB !== "string"
  ) {
    throw new ApiError(
      400,
      "invalid_request",
      "Provide repositoryId, branchA, and branchB as strings.",
    );
  }
  if (body.branchA === body.branchB) {
    throw new ApiError(
      422,
      "branches_not_diverged",
      "Select two different branch names.",
    );
  }
  if (
    Object.prototype.hasOwnProperty.call(body, "threshold") &&
    (typeof body.threshold !== "number" ||
      !Number.isFinite(body.threshold) ||
      body.threshold < 0 ||
      body.threshold > 1)
  ) {
    throw new ApiError(
      400,
      "invalid_threshold",
      "Threshold must be a finite number between 0 and 1.",
    );
  }
}

function createApp(options = {}) {
  const settings = options.settings || defaultSettings;
  const pool = options.pool || createPool();
  const predictionService = options.predictionService || runPrediction;
  const app = express();

  app.disable("x-powered-by");
  app.use(express.json({ limit: "16kb", strict: true }));

  app.get(
    "/api/health",
    asyncRoute(async (_req, res) => {
      try {
        await checkDatabase(pool);
        res.status(200).json({
          status: "healthy",
          service: "ConflictRadar API",
          database: "connected",
        });
      } catch (error) {
        res.status(503).json({
          status: "degraded",
          service: "ConflictRadar API",
          database: "unavailable",
          error: "Database connection is unavailable.",
        });
      }
    }),
  );

  app.get(
    "/api/model/performance",
    asyncRoute(async (_req, res) => {
      res.json(await getModelPerformance(settings));
    }),
  );

  app.get(
    "/api/repositories",
    asyncRoute(async (_req, res) => {
      const repositories = await listRepositories(settings);
      res.json({ repositories });
    }),
  );

  app.get(
    "/api/repositories/:repositoryId/branches",
    asyncRoute(async (req, res) => {
      const repository = await getRepository(req.params.repositoryId, settings);
      const branches = await listBranches(repository);
      const compatibleBranchPairs = await getCompatibleBranchPairs(repository, branches);
      res.json({
        repository_id: repository.repositoryId,
        branches,
        compatible_branch_pairs: compatibleBranchPairs,
      });
    }),
  );

  app.post(
    "/api/analysis",
    asyncRoute(async (req, res) => {
      validateAnalysisBody(req.body);
      const result = await createAnalysis({
        body: req.body,
        pool,
        settings,
        predictionService,
      });
      res.status(201).json(result);
    }),
  );

  app.get(
    "/api/analysis",
    asyncRoute(async (_req, res) => {
      const results = await listAnalyses(pool, settings);
      res.json({ count: results.length, results });
    }),
  );

  app.get(
    "/api/analysis/:id",
    asyncRoute(async (req, res) => {
      if (!analysisIdPattern.test(req.params.id)) {
        throw new ApiError(400, "invalid_analysis_id", "Analysis ID is invalid.");
      }
      const result = await getAnalysis(pool, req.params.id, settings);
      res.json(result);
    }),
  );

  app.use((req, res, next) => {
    next(new ApiError(404, "route_not_found", "API route was not found."));
  });

  app.use((error, _req, res, _next) => {
    if (error instanceof ApiError) {
      res.status(error.status).json({
        error: { code: error.code, message: error.message },
      });
      return;
    }
    if (error.type === "entity.parse.failed") {
      res.status(400).json({
        error: {
          code: "invalid_json",
          message: "Request body must contain valid JSON.",
        },
      });
      return;
    }
    if (error.type === "entity.too.large") {
      res.status(413).json({
        error: { code: "request_too_large", message: "Request body is too large." },
      });
      return;
    }
    console.error("Unhandled ConflictRadar API error.", error);
    res.status(500).json({
      error: { code: "internal_error", message: "An internal server error occurred." },
    });
  });

  return { app, pool };
}

module.exports = { createApp };

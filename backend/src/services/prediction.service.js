const { execFile } = require("node:child_process");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const { promisify } = require("node:util");
const { ApiError } = require("../errors");

const execFileAsync = promisify(execFile);

function pythonEnvironment() {
  const env = { ...process.env };
  for (const key of Object.keys(env)) {
    if (/^GIT_CONFIG_/i.test(key)) {
      delete env[key];
    }
  }
  return env;
}

function validatePrediction(result, defaultOperatingPoint) {
  if (
    !result ||
    !Number.isFinite(result.risk_score) ||
    result.risk_score < 0 ||
    result.risk_score > 1 ||
    !Number.isFinite(result.threshold) ||
    result.threshold < 0 ||
    result.threshold > 1 ||
    typeof result.above_threshold !== "boolean" ||
    result.above_threshold !== (result.risk_score >= result.threshold) ||
    result.operating_point !== defaultOperatingPoint ||
    !["model_default", "custom"].includes(result.threshold_source) ||
    typeof result.model_version !== "string" ||
    result.risk_score_kind !== "uncalibrated_model_score" ||
    result.model_status !== "research_candidate" ||
    !result.features ||
    Object.keys(result.features).length !== 25 ||
    !Array.isArray(result.shared_files) ||
    !result.baselines ||
    ![0, 1].includes(result.baselines.same_files) ||
    ![0, 1].includes(result.baselines.same_lines) ||
    ![0, 1].includes(result.baselines.trial_merge)
  ) {
    throw new ApiError(
      502,
      "invalid_prediction_output",
      "The prediction pipeline returned an invalid response.",
    );
  }
  return result;
}

async function runPrediction(input, settings) {
  const tempDir = await fs.mkdtemp(path.join(os.tmpdir(), "conflictradar-"));
  const requestPath = path.join(tempDir, "request.json");
  const outputPath = path.join(tempDir, "prediction.json");
  const request = {
    repository_path: input.repositoryPath,
    branch_a: input.branchASha,
    branch_b: input.branchBSha,
    observed_at: input.observedAt,
  };
  const args = [
    settings.predictorPath,
    "--model",
    settings.modelPath,
    "--request",
    requestPath,
    "--output",
    outputPath,
    "--operating-point",
    settings.defaultOperatingPoint,
  ];
  if (input.threshold !== undefined) {
    args.push("--threshold", String(input.threshold));
  }

  try {
    await fs.writeFile(requestPath, JSON.stringify(request), {
      encoding: "utf8",
      flag: "wx",
    });
    await execFileAsync(
      settings.pythonExecutable,
      args,
      {
        cwd: settings.projectRoot,
        encoding: "utf8",
        env: pythonEnvironment(),
        timeout: settings.predictionTimeoutMs,
        windowsHide: true,
        maxBuffer: 1024 * 1024,
      },
    );

    const outputText = await fs.readFile(outputPath, "utf8");
    return validatePrediction(JSON.parse(outputText), settings.defaultOperatingPoint);
  } catch (error) {
    const timedOut = error.code === "ETIMEDOUT" || error.killed === true;
    const stderr = typeof error.stderr === "string" ? error.stderr.trim() : "";
    const branchesDoNotDiverge = stderr.includes("no_two_sided_divergence");
    console.error("ConflictRadar prediction process failed.", {
      code: error.code,
      timedOut,
      branchesDoNotDiverge,
      stderr,
    });
    throw new ApiError(
      timedOut ? 504 : branchesDoNotDiverge ? 422 : 502,
      timedOut
        ? "prediction_timeout"
        : branchesDoNotDiverge
          ? "branches_not_diverged"
          : "prediction_failed",
      timedOut
        ? "The prediction pipeline exceeded its execution timeout."
        : branchesDoNotDiverge
          ? "These branches do not both contain commits after their shared base. Choose two branches that diverged from a common ancestor."
          : "The prediction pipeline failed to produce a result.",
      error,
    );
  } finally {
    await fs.rm(tempDir, { recursive: true, force: true });
  }
}

module.exports = { runPrediction };

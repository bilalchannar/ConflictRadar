const path = require("node:path");
const dotenv = require("dotenv");
const modelSchema = require("../../model/schema.json");

const backendRoot = path.resolve(__dirname, "..");
const projectRoot = path.resolve(backendRoot, "..");

dotenv.config({ path: path.join(backendRoot, ".env") });

const repositoryDefinitions = [
  {
    repositoryId: "flask",
    fullName: "pallets/flask",
    description: "The Python micro framework for building web applications.",
    githubUrl: "https://github.com/pallets/flask",
    relativePath: "repositories/github/pallets-flask.git",
    baseBranch: "main",
  },
  {
    repositoryId: "fastapi",
    fullName: "fastapi/fastapi",
    description:
      "FastAPI framework, high performance, easy to learn, fast to code, ready for production",
    githubUrl: "https://github.com/fastapi/fastapi",
    relativePath: "repositories/github/fastapi-fastapi.git",
    baseBranch: "master",
  },
  {
    repositoryId: "httpx",
    fullName: "encode/httpx",
    description: "A next generation HTTP client for Python.",
    githubUrl: "https://github.com/encode/httpx",
    relativePath: "repositories/github/encode-httpx.git",
    baseBranch: "master",
  },
  {
    repositoryId: "requests",
    fullName: "psf/requests",
    description: "A simple, yet elegant, HTTP library.",
    githubUrl: "https://github.com/psf/requests",
    relativePath: "repositories/github/psf-requests.git",
    baseBranch: "main",
  },
];

const repositories = Object.freeze(
  Object.fromEntries(
    repositoryDefinitions.map((repository) => [
      repository.repositoryId,
      Object.freeze({
        ...repository,
        name: repository.fullName,
        path: path.join(projectRoot, repository.relativePath),
      }),
    ]),
  ),
);
const defaultOperatingPoint = modelSchema.default_operating_point;
const defaultThreshold = modelSchema.thresholds[defaultOperatingPoint];
if (!Number.isFinite(defaultThreshold) || defaultThreshold < 0 || defaultThreshold > 1) {
  throw new Error("The model schema's default threshold is invalid.");
}

const settings = Object.freeze({
  backendRoot,
  projectRoot,
  host: process.env.HOST || "127.0.0.1",
  port: Number.parseInt(process.env.PORT || "8000", 10),
  predictionTimeoutMs: Number.parseInt(
    process.env.PREDICTION_TIMEOUT_MS || "60000",
    10,
  ),
  defaultOperatingPoint,
  defaultThreshold,
  pythonExecutable:
    process.env.PYTHON_EXECUTABLE ||
    path.join(projectRoot, ".venv", "Scripts", "python.exe"),
  predictorPath: path.join(projectRoot, "pipeline", "predict.py"),
  modelPath: path.join(projectRoot, "model", "conflictradar.joblib"),
  schemaPath: path.join(projectRoot, "backend", "database", "schema.sql"),
  repositories,
});

module.exports = { settings };

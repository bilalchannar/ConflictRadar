const { execFile } = require("node:child_process");
const { promisify } = require("node:util");
const { ApiError } = require("../errors");

const execFileAsync = promisify(execFile);
const branchPattern = /^(?!-)(?!\.)(?!.*\/\.)(?!.*\/\/)(?!.*\.lock$)[A-Za-z0-9._/-]+$/;
const branchPairCache = new Map();

function cleanGitEnvironment() {
  const env = { ...process.env };
  for (const key of Object.keys(env)) {
    if (/^GIT_CONFIG_/i.test(key)) {
      delete env[key];
    }
  }
  return env;
}

async function runGit(args, timeout = 10000) {
  try {
    const { stdout } = await execFileAsync("git", args, {
      encoding: "utf8",
      env: cleanGitEnvironment(),
      timeout,
      windowsHide: true,
      maxBuffer: 1024 * 1024,
    });
    return stdout.trim();
  } catch (error) {
    throw new ApiError(
      503,
      "repository_unavailable",
      "The configured local Git repository is unavailable.",
      error,
    );
  }
}

function getConfiguredRepository(repositoryId, settings) {
  if (typeof repositoryId !== "string" || repositoryId.length === 0) {
    throw new ApiError(400, "invalid_repository_id", "A repository ID is required.");
  }
  const repository = settings.repositories[repositoryId];
  if (!repository) {
    throw new ApiError(404, "repository_not_found", "Repository was not found.");
  }
  return repository;
}

async function validateRepository(repository) {
  const result = await runGit([
    "--git-dir",
    repository.path,
    "rev-parse",
    "--is-bare-repository",
  ]);
  if (result !== "true") {
    throw new ApiError(
      503,
      "repository_unavailable",
      "The configured local Git repository is not a usable bare repository.",
    );
  }
}

async function getRepository(repositoryId, settings) {
  const repository = getConfiguredRepository(repositoryId, settings);
  await validateRepository(repository);
  return repository;
}

async function listRepositories(settings) {
  const result = [];
  for (const repository of Object.values(settings.repositories)) {
    await validateRepository(repository);
    const branches = await listBranches(repository);
    result.push({
      repository_id: repository.repositoryId,
      name: repository.fullName,
      full_name: repository.fullName,
      description: repository.description,
      github_url: repository.githubUrl,
      branch_count: branches.length,
      base_branch: repository.baseBranch,
      default_threshold: settings.defaultThreshold,
    });
  }
  return result;
}

async function listBranches(repository) {
  const output = await runGit([
    "--git-dir",
    repository.path,
    "for-each-ref",
    "--format=%(refname:short)%09%(objectname)",
    "refs/heads",
  ]);
  if (!output) {
    return [];
  }

  return output.split(/\r?\n/).map((line) => {
    const separator = line.lastIndexOf("\t");
    const name = line.slice(0, separator);
    const commitSha = line.slice(separator + 1);
    if (separator <= 0 || !/^[0-9a-f]{40}$/.test(commitSha)) {
      throw new ApiError(
        503,
        "invalid_repository_refs",
        "The configured repository returned an invalid branch reference.",
      );
    }
    const branchPath = name.split("/").map(encodeURIComponent).join("/");
    return {
      name,
      commit_sha: commitSha,
      branch_url: `${repository.githubUrl}/tree/${branchPath}`,
      commit_url: `${repository.githubUrl}/commit/${commitSha}`,
    };
  });
}

async function getCompatibleBranchPairs(repository, branches) {
  const cacheKey = branches
    .map((branch) => `${branch.name}\0${branch.commit_sha}`)
    .join("\n");
  const cached = branchPairCache.get(repository.repositoryId);
  if (cached?.key === cacheKey) return cached.pairs;

  const candidates = [];
  for (let first = 0; first < branches.length; first += 1) {
    for (let second = first + 1; second < branches.length; second += 1) {
      candidates.push([branches[first], branches[second]]);
    }
  }

  const pairs = [];
  const concurrency = 8;
  for (let index = 0; index < candidates.length; index += concurrency) {
    const batch = await Promise.all(
      candidates.slice(index, index + concurrency).map(async ([branchA, branchB]) => {
        try {
          const result = await execFileAsync(
            "git",
            ["--git-dir", repository.path, "merge-base", branchA.commit_sha, branchB.commit_sha],
            {
              encoding: "utf8",
              env: cleanGitEnvironment(),
              timeout: 10000,
              windowsHide: true,
              maxBuffer: 1024 * 1024,
            },
          );
          const mergeBase = result.stdout.trim();
          // If the base is either tip, that branch has no unique work.
          return mergeBase && mergeBase !== branchA.commit_sha && mergeBase !== branchB.commit_sha
            ? [branchA.name, branchB.name]
            : null;
        } catch (error) {
          if (error.code === 1) return null;
          throw new ApiError(
            503,
            "repository_unavailable",
            "Could not inspect branch ancestry in the configured Git repository.",
            error,
          );
        }
      }),
    );
    pairs.push(...batch.filter(Boolean));
  }

  branchPairCache.set(repository.repositoryId, { key: cacheKey, pairs });
  return pairs;
}

async function resolveBranch(repository, branchName) {
  if (
    typeof branchName !== "string" ||
    branchName.length > 255 ||
    !branchPattern.test(branchName)
  ) {
    throw new ApiError(400, "invalid_branch", "Branch name is invalid.");
  }
  const branches = await listBranches(repository);
  const branch = branches.find((item) => item.name === branchName);
  if (!branch) {
    throw new ApiError(404, "branch_not_found", "Branch was not found.");
  }
  return branch;
}

module.exports = {
  getConfiguredRepository,
  getRepository,
  getCompatibleBranchPairs,
  listBranches,
  listRepositories,
  resolveBranch,
};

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

async function runGit(args, timeout = 10000, maxBuffer = 1024 * 1024) {
  try {
    const { stdout } = await execFileAsync("git", args, {
      encoding: "utf8",
      env: cleanGitEnvironment(),
      timeout,
      windowsHide: true,
      maxBuffer,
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

// Reads the whole commit graph once. Starting a merge-base process per pair took
// longer than the dashboard's request timeout on repositories with many branches.
async function findDivergedPairs(repository, branches) {
  const output = await runGit(
    ["--git-dir", repository.path, "rev-list", "--topo-order", "--parents", "--branches"],
    10000,
    256 * 1024 * 1024,
  );

  // For each commit, a bit set of the branches that contain it. Children are listed
  // before their parents, so a commit's set is complete by the time it is read.
  const containedIn = new Map();
  const add = (sha, bits) => containedIn.set(sha, (containedIn.get(sha) || 0n) | bits);
  branches.forEach((branch, index) => add(branch.commit_sha, 1n << BigInt(index)));
  const roots = [];
  for (const line of output.split(/\r?\n/)) {
    const [sha, ...parents] = line.split(" ");
    const bits = containedIn.get(sha) || 0n;
    for (const parent of parents) add(parent, bits);
    if (parents.length === 0) roots.push(bits);
  }

  const pairs = [];
  for (let first = 0; first < branches.length; first += 1) {
    for (let second = first + 1; second < branches.length; second += 1) {
      const bitA = 1n << BigInt(first);
      const bitB = 1n << BigInt(second);
      // If one branch contains the other's tip, that other branch has no unique work.
      const oneContainsOther =
        (containedIn.get(branches[first].commit_sha) & bitB) !== 0n ||
        (containedIn.get(branches[second].commit_sha) & bitA) !== 0n;
      const shareHistory = roots.some((bits) => (bits & bitA) !== 0n && (bits & bitB) !== 0n);
      if (!oneContainsOther && shareHistory) {
        pairs.push([branches[first].name, branches[second].name]);
      }
    }
  }
  return pairs;
}

async function getCompatibleBranchPairs(repository, branches) {
  const cacheKey = branches
    .map((branch) => `${branch.name}\0${branch.commit_sha}`)
    .join("\n");
  const cached = branchPairCache.get(repository.repositoryId);
  if (cached?.key === cacheKey) return cached.pairs;

  const pairs = await findDivergedPairs(repository, branches);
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

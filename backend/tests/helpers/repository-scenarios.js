const { execFileSync } = require("node:child_process");
const { listBranches } = require("../../src/services/git.service");

const divergedPairCache = new Map();
const ancestorPairCache = new Map();

function git(repository, args) {
  const env = { ...process.env };
  for (const key of Object.keys(env)) {
    if (/^GIT_CONFIG_/i.test(key)) delete env[key];
  }
  return execFileSync("git", [`--git-dir=${repository.path}`, ...args], {
    encoding: "utf8",
    env,
    stdio: ["ignore", "pipe", "ignore"],
  }).trim();
}

async function findDivergedBranchPair(repository) {
  if (divergedPairCache.has(repository.repositoryId)) {
    return divergedPairCache.get(repository.repositoryId);
  }
  const branches = await listBranches(repository);
  const candidates = [];

  for (let index = 0; index < branches.length; index += 1) {
    for (let nextIndex = index + 1; nextIndex < branches.length; nextIndex += 1) {
      const branchA = branches[index];
      const branchB = branches[nextIndex];
      try {
        const mergeBase = git(repository, [
          "merge-base",
          branchA.commit_sha,
          branchB.commit_sha,
        ]);
        if (mergeBase === branchA.commit_sha || mergeBase === branchB.commit_sha) {
          continue;
        }

        const commitsA = Number(git(repository, [
          "rev-list",
          "--count",
          `${mergeBase}..${branchA.commit_sha}`,
        ]));
        const commitsB = Number(git(repository, [
          "rev-list",
          "--count",
          `${mergeBase}..${branchB.commit_sha}`,
        ]));
        if (commitsA > 0 && commitsB > 0 && commitsA <= 2000 && commitsB <= 2000) {
          candidates.push({
            branchA,
            branchB,
            mergeBase,
            commitsA,
            commitsB,
          });
        }
      } catch {
        continue;
      }
    }
  }

  candidates.sort(
    (left, right) =>
      left.commitsA + left.commitsB - (right.commitsA + right.commitsB),
  );
  if (candidates.length === 0) {
    throw new Error(`No two-sided, extractor-compatible branch pair found for ${repository.repositoryId}.`);
  }
  const pair = candidates[0];
  divergedPairCache.set(repository.repositoryId, pair);
  return pair;
}

async function findAncestorBranchPair(repository) {
  if (ancestorPairCache.has(repository.repositoryId)) {
    return ancestorPairCache.get(repository.repositoryId);
  }
  const branches = await listBranches(repository);
  for (let index = 0; index < branches.length; index += 1) {
    for (let nextIndex = index + 1; nextIndex < branches.length; nextIndex += 1) {
      const branchA = branches[index];
      const branchB = branches[nextIndex];
      if (branchA.commit_sha === branchB.commit_sha) continue;
      try {
        const mergeBase = git(repository, [
          "merge-base",
          branchA.commit_sha,
          branchB.commit_sha,
        ]);
        if (mergeBase === branchA.commit_sha || mergeBase === branchB.commit_sha) {
          const pair = { branchA, branchB, mergeBase };
          ancestorPairCache.set(repository.repositoryId, pair);
          return pair;
        }
      } catch {
        continue;
      }
    }
  }
  throw new Error(`No ancestor branch pair found for ${repository.repositoryId}.`);
}

module.exports = { findAncestorBranchPair, findDivergedBranchPair };

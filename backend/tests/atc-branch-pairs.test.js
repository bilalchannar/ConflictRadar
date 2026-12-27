const test = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { getCompatibleBranchPairs, listBranches } = require("../src/services/git.service");

// ATC-21: Only branches with their own commits after a shared base are offered as pairs.
test("ATC-21 - compatible pairs need unique commits on both sides of a shared base", async () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "atc-pairs-"));
  const repositoryPath = path.join(folder, "pairs.git");
  const env = { ...process.env };
  for (const key of Object.keys(env)) {
    if (/^GIT_CONFIG_/i.test(key)) delete env[key];
  }
  for (const role of ["AUTHOR", "COMMITTER"]) {
    env[`GIT_${role}_NAME`] = "fixture";
    env[`GIT_${role}_EMAIL`] = "fixture@test.invalid";
  }
  const git = (args, input = "") =>
    execFileSync("git", ["--git-dir", repositoryPath, ...args], { encoding: "utf8", env, input }).trim();

  try {
    git(["init", "--quiet", "--bare"]);
    const tree = git(["mktree"]);
    const commit = (message, ...parents) =>
      git(["commit-tree", tree, "-m", message, ...parents.flatMap((parent) => ["-p", parent])]);
    const base = commit("base");
    const left = commit("left", base);
    const right = commit("right", base);
    const tips = {
      base,
      left,
      "left-copy": left,
      merged: commit("merged", left, right),
      right,
      unrelated: commit("unrelated"),
      "upstream-merge": commit("upstream-merge", commit("other", base), right),
    };
    for (const [name, sha] of Object.entries(tips)) git(["update-ref", `refs/heads/${name}`, sha]);

    const repository = { repositoryId: "atc-pairs", path: repositoryPath, githubUrl: "https://example.invalid" };
    const pairs = await getCompatibleBranchPairs(repository, await listBranches(repository));
    assert.deepEqual(pairs, [
      ["left", "right"],
      ["left", "upstream-merge"],
      ["left-copy", "right"],
      ["left-copy", "upstream-merge"],
      ["merged", "upstream-merge"],
    ]);
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });
  }
});

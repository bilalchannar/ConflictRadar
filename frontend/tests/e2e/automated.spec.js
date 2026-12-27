import { test, expect } from "@playwright/test";
import { createRequire } from "node:module";
import { getRiskBand } from "../../src/utils/risk.js";

const require = createRequire(import.meta.url);
const { settings } = require("../../../backend/src/config.js");
const { findDivergedBranchPair } = require("../../../backend/tests/helpers/repository-scenarios.js");

async function selectBranch(page, pickerIndex, branchName) {
  const picker = page.locator(".branch-picker-wrap").nth(pickerIndex);
  await picker.locator("button").click();
  await page
    .locator(".branch-menu")
    .getByRole("option")
    .filter({ hasText: branchName })
    .first()
    .click();
}

test("ATC-14 - four public repositories and real GitHub refs load", async ({ page }, testInfo) => {
  await page.goto("/");
  const cards = page.getByTestId("repository-card");
  await expect(cards).toHaveCount(4);
  for (const [index, repository] of [
    ["pallets/flask", "https://github.com/pallets/flask"],
    ["fastapi/fastapi", "https://github.com/fastapi/fastapi"],
    ["encode/httpx", "https://github.com/encode/httpx"],
    ["psf/requests", "https://github.com/psf/requests"],
  ].entries()) {
    await expect(cards.nth(index).getByRole("heading", { name: repository[0] })).toBeVisible();
    await expect(cards.nth(index).getByRole("link", { name: `Open ${repository[0]} on GitHub` }))
      .toHaveAttribute("href", repository[1]);
  }
  const comparisonRows = page.getByTestId("repository-comparison-row");
  await expect(comparisonRows).toHaveCount(4);

  const repositoriesResponse = await page.request.get("http://127.0.0.1:8000/api/repositories");
  expect(repositoriesResponse.ok()).toBeTruthy();
  const { repositories } = await repositoriesResponse.json();
  const firstRepository = repositories[0];
  const branchResponse = await page.request.get(
    `http://127.0.0.1:8000/api/repositories/${firstRepository.repository_id}/branches`,
  );
  expect(branchResponse.ok()).toBeTruthy();
  const { branches } = await branchResponse.json();
  await expect(page.locator("#branches .branch-count")).toHaveText(`${branches.length} branches`);
  const shaRows = page.locator(".branch-table tbody tr");
  await expect(shaRows).toHaveCount(branches.length);
  for (let index = 0; index < branches.length; index += 1) {
    const row = shaRows.nth(index);
    await expect(row.locator("code")).toHaveText(branches[index].commit_sha);
    await expect(row.locator("td").nth(0).getByRole("link")).toHaveAttribute(
      "href",
      branches[index].branch_url,
    );
    await expect(row.locator("td").nth(1).getByRole("link")).toHaveAttribute(
      "href",
      branches[index].commit_url,
    );
  }

  await page.screenshot({
    path: testInfo.outputPath("four-github-repositories.png"),
    fullPage: true,
  });
});

test("ATC-15 - branch selection prevents duplicates and validates thresholds", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".branch-picker-wrap")).toHaveCount(2, { timeout: 30000 });
  const response = await page.request.get("http://127.0.0.1:8000/api/repositories/flask/branches");
  const { compatible_branch_pairs: compatiblePairs } = await response.json();
  expect(compatiblePairs.length).toBeGreaterThan(0);
  const [branchA, branchB] = compatiblePairs[0];
  const pickers = page.locator(".branch-picker-wrap");
  await selectBranch(page, 0, branchA);

  await pickers.nth(1).locator("button").click();
  const branchOptions = page
    .locator(".branch-menu")
    .getByRole("option");
  await expect(branchOptions.filter({ hasText: branchA })).toHaveCount(0);
  await page
    .locator(".branch-menu")
    .getByRole("option")
    .filter({ hasText: branchB })
    .first()
    .click();
  await expect(page.getByRole("button", { name: "Run analysis" })).toBeEnabled();

  const threshold = page.getByLabel("Risk threshold");
  await expect(threshold).toHaveValue("0.312272859834526");
  await threshold.fill("-0.1");
  await expect(page.getByRole("alert").filter({ hasText: /valid number from 0 to 1/i })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run analysis" })).toBeDisabled();
  await threshold.fill("1.1");
  await expect(page.getByRole("alert").filter({ hasText: /valid number from 0 to 1/i })).toBeVisible();
  await threshold.fill("");
  await expect(page.getByRole("alert").filter({ hasText: /enter a threshold/i })).toBeVisible();
  await threshold.fill("0.4");
  await expect(threshold).toHaveAttribute("aria-invalid", "false");
  await page.getByRole("button", { name: "Reset to default" }).click();
  await expect(threshold).toHaveValue("0.312272859834526");
});

test("ATC-16 - actual branch prediction details retain score, threshold and links", async ({ page }, testInfo) => {
  // Finding a branch pair and running the real predictor can together exceed the default limit.
  test.setTimeout(180000);
  await page.goto("/");
  const repositoryId = "httpx";
  const repository = settings.repositories[repositoryId];
  const pair = await findDivergedBranchPair(repository);

  await page.locator(".repository-trigger").click();
  await page
    .locator("#repository-options")
    .getByRole("option")
    .filter({ hasText: repository.fullName })
    .click();
  await expect(page.locator("#branches .repo-name")).toHaveText(repository.fullName);
  await expect(page.locator(".branch-picker-wrap")).toHaveCount(2, { timeout: 30000 });

  await selectBranch(page, 0, pair.branchA.name);
  await selectBranch(page, 1, pair.branchB.name);
  await page.getByLabel("Risk threshold").fill("0.4");
  await page.getByRole("button", { name: "Run analysis" }).click();

  const dialog = page.locator(".detail-dialog[open]");
  // The API allows a prediction 60 seconds (PREDICTION_TIMEOUT_MS).
  await expect(dialog).toBeVisible({ timeout: 60000 });
  await expect(dialog.getByText("Uncalibrated model score", { exact: true })).toBeVisible();
  await expect(dialog.getByText(repository.fullName, { exact: true })).toBeVisible();
  await expect(dialog.getByText("0.4000", { exact: false }).first()).toBeVisible();
  await expect(dialog.getByText("4.0.0", { exact: false }).first()).toBeVisible();
  await expect(dialog.getByText("Calibrated conflict probability", { exact: true })).toBeVisible();
  await expect(dialog.locator(".feature-item")).toHaveCount(130);
  const historyGroup = dialog.locator("details.analysis-feature-group").filter({ hasText: "Merge history" });
  await expect(historyGroup.locator(".feature-item").first()).toBeHidden();
  await historyGroup.locator("summary").click();
  await expect(historyGroup.locator(".feature-item").first()).toBeVisible();
  await expect(dialog.getByText(/Shared files \(changed on both branches\)/)).toBeVisible();

  const browserScore = (await dialog.locator(".detail-score strong").innerText()).trim();
  expect(browserScore).toMatch(/^\d\.\d{4}$/);
  const historyResponse = await page.request.get("http://127.0.0.1:8000/api/analysis");
  expect(historyResponse.ok()).toBeTruthy();
  const { results } = await historyResponse.json();
  const stored = results.find(
    (item) =>
      item.repository_id === repositoryId &&
      item.branch_a.name === pair.branchA.name &&
      item.branch_b.name === pair.branchB.name
  );
  expect(stored).toBeTruthy();
  const detailResponse = await page.request.get(
    `http://127.0.0.1:8000/api/analysis/${stored.analysis_id}`,
  );
  expect(detailResponse.ok()).toBeTruthy();
  const detail = await detailResponse.json();
  expect(detail.threshold).toBe(0.4);
  expect(detail.repository_url).toBe(repository.githubUrl);

  const commitItems = dialog.locator(".detail-meta-item").filter({ hasText: "commit" });
  const commitShas = commitItems.locator("code");
  await expect(commitShas).toHaveCount(2);
  for (let index = 0; index < 2; index += 1) {
    expect(await commitShas.nth(index).innerText()).toMatch(/^[0-9a-f]{40}$/);
    await expect(commitItems.nth(index).locator("a.detail-meta-value")).toHaveAttribute(
      "href",
      new RegExp(`github\\.com/encode/httpx/commit/`),
    );
  }

  expect(stored.branch_a.name).toBe(pair.branchA.name);
  expect(stored.branch_b.name).toBe(pair.branchB.name);
  expect(stored.risk_score).toBeGreaterThanOrEqual(0);
  expect(stored.risk_score).toBeLessThanOrEqual(1);
  expect(stored.threshold).toBe(0.4);
  expect(stored.above_threshold).toBe(stored.risk_score >= 0.4);
  expect(getRiskBand(stored).label).toBeTruthy();

  await page.getByRole("button", { name: "Close prediction details" }).click();
  await page.getByRole("link", { name: "Results & history" }).click();
  await expect(
    page.locator(".history-row").filter({ hasText: repository.fullName })
      .filter({ hasText: pair.branchA.name }).filter({ hasText: pair.branchB.name }).first(),
  ).toBeVisible();
  await page.screenshot({
    path: testInfo.outputPath("github-analysis-details.png"),
    fullPage: true,
  });
});

test("ATC-19 - branch menu stays above cards and tracks scroll and resize", async ({ page }, testInfo) => {
  await page.goto("/");
  await page.locator("#analysis").scrollIntoViewIfNeeded();
  const trigger = page.locator(".branch-picker-wrap").first().locator("button");
  await trigger.click();
  const menu = page.locator(".branch-menu");
  await expect(menu).toBeVisible();

  async function checkPosition() {
    return page.evaluate(() => {
      const menuElement = document.querySelector(".branch-menu");
      const triggerElement = document.querySelector(".branch-picker-wrap button");
      const menuRect = menuElement.getBoundingClientRect();
      const triggerRect = triggerElement.getBoundingClientRect();
      const style = window.getComputedStyle(menuElement);
      return {
        menuTop: menuRect.top,
        menuBottom: menuRect.bottom,
        menuLeft: menuRect.left,
        menuRight: menuRect.right,
        triggerTop: triggerRect.top,
        triggerBottom: triggerRect.bottom,
        viewportWidth: document.documentElement.clientWidth,
        viewportHeight: document.documentElement.clientHeight,
        position: style.position,
        zIndex: style.zIndex,
      };
    });
  }

  let geometry = await checkPosition();
  expect(geometry.position).toBe("fixed");
  expect(Number(geometry.zIndex)).toBeGreaterThanOrEqual(1000);
  expect(geometry.menuTop).toBeGreaterThanOrEqual(0);
  expect(geometry.menuBottom).toBeLessThanOrEqual(geometry.viewportHeight);
  expect(geometry.menuLeft).toBeGreaterThanOrEqual(0);
  expect(geometry.menuRight).toBeLessThanOrEqual(geometry.viewportWidth);

  await page.evaluate(() => window.scrollBy(0, 100));
  await page.waitForTimeout(100);
  geometry = await checkPosition();
  expect(
    Math.min(
      Math.abs(geometry.menuTop - geometry.triggerBottom - 6),
      Math.abs(geometry.triggerTop - geometry.menuBottom - 6),
    ),
  ).toBeLessThan(5);

  await page.setViewportSize({ width: 900, height: 650 });
  await page.waitForTimeout(100);
  geometry = await checkPosition();
  expect(geometry.menuRight).toBeLessThanOrEqual(geometry.viewportWidth);
  expect(geometry.menuBottom).toBeLessThanOrEqual(geometry.viewportHeight);
  await page.screenshot({ path: testInfo.outputPath("branch-dropdown-overlay.png") });

  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(menu).toBeVisible();
  await page.locator("#analysis-title").click();
  await expect(menu).toBeHidden();
});

test("ATC-17 - backend failure shows recovery actions and recovers", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort("failed"));
  await page.goto("/");

  await expect(page.getByText("Backend health check failed", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Retry backend check" })).toBeVisible();

  await page.unroute("**/api/**");
  await page.getByRole("button", { name: "Retry backend check" }).click();
  await expect(page.locator("#overview").getByText("Backend reachable", { exact: true })).toBeVisible();
});

import { memo } from "react";
import { Icon } from "./Icon.jsx";
import { BranchSelect } from "./BranchSelect.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

export const AnalysisForm = memo(function AnalysisForm({
  branches,
  compatibleBranchPairs,
  branchesLoading,
  branchesError,
  branchA,
  branchB,
  threshold,
  thresholdError,
  onThresholdChange,
  onResetThreshold,
  onBranchAChange,
  onBranchBChange,
  onSubmit,
  submitting,
  error,
  onRetryBranches,
}) {
  const isCompatiblePair = (first, second) => compatibleBranchPairs.some(
    ([branchA, branchB]) =>
      (branchA === first && branchB === second) ||
      (branchA === second && branchB === first),
  );
  const pairableBranches = branches.filter((branch) =>
    compatibleBranchPairs.some((pair) => pair.includes(branch.name)),
  );
  const branchAOptions = branchB
    ? pairableBranches.filter((branch) => isCompatiblePair(branch.name, branchB))
    : pairableBranches;
  const branchBOptions = branchA
    ? pairableBranches.filter((branch) => isCompatiblePair(branchA, branch.name))
    : pairableBranches;
  const canSubmit =
    !submitting &&
    branchA !== "" &&
    branchB !== "" &&
    branchA !== branchB &&
    !thresholdError;

  return (
    <section aria-labelledby="analysis-title" className="panel section-anchor" id="analysis">
      <div className="panel-heading">
        <div>
          <h2 id="analysis-title">Analyze a branch pair</h2>
          <p>Select two different real branches to run the existing model.</p>
        </div>
        <span className="panel-kicker">Balanced model default</span>
      </div>

      {branchesError ? (
        <StatusMessage
          actionLabel="Retry branch loading"
          kind="error"
          message={`${branchesError} Restore the configured Git fixture or retry the API request.`}
          onAction={onRetryBranches}
          title="Branch choices unavailable"
        />
      ) : branchesLoading ? (
        <StatusMessage kind="loading" message="Getting branch choices from Git…" />
      ) : branches.length < 2 ? (
        <EmptyState
          message="At least two branches must be available before an analysis can run."
          title="Not enough branches"
        />
      ) : compatibleBranchPairs.length === 0 ? (
        <EmptyState
          message="This repository has no branch pair with commits on both sides of a shared base. Refresh the repository or choose another one."
          title="No analyzable branch pairs"
        />
      ) : (
        <form
          className="analysis-form"
          onSubmit={(event) => {
            event.preventDefault();
            if (canSubmit) onSubmit();
          }}
        >
          <div className="branch-select-grid">
            <BranchSelect
              branches={branchAOptions}
              disabledValue={branchB}
              label="Branch A"
              onChange={onBranchAChange}
              placeholder="Choose branch A"
              value={branchA}
            />
            <BranchSelect
              branches={branchBOptions}
              disabledValue={branchA}
              label="Branch B"
              onChange={onBranchBChange}
              placeholder="Choose branch B"
              value={branchB}
            />
          </div>

          <div className="threshold-field">
            <div className="threshold-label-row">
              <label className="field-label" htmlFor="risk-threshold">
                Risk threshold (0 to 1)
              </label>
              <button
                className="text-button threshold-reset"
                onClick={onResetThreshold}
                type="button"
              >
                <Icon name="refresh" size={13} />
                <span>Reset to default</span>
              </button>
            </div>
            <input
              aria-describedby="threshold-help"
              aria-invalid={Boolean(thresholdError)}
              aria-label="Risk threshold"
              className="select-control threshold-input"
              id="risk-threshold"
              max="1"
              min="0"
              onChange={(event) => onThresholdChange(event.target.value)}
              required
              step="any"
              type="number"
              value={threshold}
            />
            <p className="form-hint" id="threshold-help">
              Current threshold: <strong>{threshold || "Enter a value"}</strong>. It changes the
              above/below-threshold decision, not the underlying uncalibrated model score.
            </p>
            {thresholdError ? (
              <p className="inline-error" role="alert">{thresholdError}</p>
            ) : null}
          </div>

          <p className="form-hint">
            Branch choices only include pairs with commits on both sides of a
            shared base. Run analysis to see whether the result is below or above
            the selected threshold.
          </p>

          {error ? <p className="inline-error" role="alert">{error}</p> : null}

          <div className="form-actions">
            <div className="analysis-note">
              <Icon name="info" size={15} />
              <span>
                The model score is uncalibrated, not a probability. The threshold
                only controls its classification decision.
              </span>
            </div>
            <button className="primary-button" disabled={!canSubmit} type="submit">
              {submitting ? <span className="spinner" /> : <Icon name="analyze" size={16} />}
              {submitting ? "Analyzing…" : "Run analysis"}
            </button>
          </div>
        </form>
      )}
    </section>
  );
});

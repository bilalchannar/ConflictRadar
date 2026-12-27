import { useEffect, useRef, useState } from "react";
import { formatScore, formatTimestamp } from "../utils/risk.js";
import { Icon } from "./Icon.jsx";
import { RiskTag, ThresholdScoreBar } from "./RiskTag.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

function formatFeature(value) {
  if (typeof value !== "number") return String(value);
  return Number.isInteger(value)
    ? String(value)
    : value.toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
}

function getBaselines(analysis) {
  const saved = analysis.baselines || {};
  const features = analysis.features || {};
  const sharedFiles = Array.isArray(analysis.shared_files) ? analysis.shared_files : [];
  let sameLines = saved.same_lines;
  if (!Number.isFinite(sameLines)) {
    if ((features.line_overlap_files || 0) > 0 || (features.overlap_hunk_pairs || 0) > 0) {
      sameLines = 1;
    } else if ((features.binary_files || 0) === 0) {
      sameLines = 0;
    }
  }
  return {
    sameFiles: Number.isFinite(saved.same_files) ? saved.same_files : Number(sharedFiles.length > 0),
    sameLines,
    trialMerge: Number.isFinite(saved.trial_merge) ? saved.trial_merge : analysis.snapshot_conflict,
  };
}

function EvidenceComparison({ analysis }) {
  const baselines = getBaselines(analysis);
  const lineValue = baselines.sameLines === 1
    ? "Overlap found"
    : baselines.sameLines === 0
      ? "No overlap"
      : "Unavailable on this saved result";
  return (
    <section aria-label="Model and baseline comparison" className="pair-evidence-comparison">
      <div className="model-section-heading">
        <h3>Same pair · model and simple checks</h3>
        <span>Signals for these saved commits</span>
      </div>
      <div className="pair-evidence-grid">
        <div className="pair-evidence-card model-evidence-card">
          <span>Model</span>
          <strong>{formatScore(analysis.risk_score)}</strong>
          <small>{analysis.above_threshold ? "At or above" : "Below"} selected threshold {formatScore(analysis.threshold)}</small>
        </div>
        <div className={`pair-evidence-card ${baselines.sameFiles ? "signal-present" : "signal-absent"}`}>
          <span>Same-files rule</span>
          <strong>{baselines.sameFiles ? "Shared files" : "No shared files"}</strong>
          <small>{baselines.sameFiles ? `${analysis.shared_files?.length || 0} changed path(s) on both sides` : "No paths changed on both sides"}</small>
        </div>
        <div className={`pair-evidence-card ${baselines.sameLines === 1 ? "signal-present" : "signal-absent"}`}>
          <span>Same-lines rule</span>
          <strong>{lineValue}</strong>
          <small>Overlapping edits; shared binary files also count in the fresh-set rule.</small>
        </div>
        <div className={`pair-evidence-card ${baselines.trialMerge === 1 ? "signal-present" : "signal-absent"}`}>
          <span>Git trial merge</span>
          <strong>{baselines.trialMerge === 1 ? "Conflict" : baselines.trialMerge === 0 ? "Clean" : "Unavailable"}</strong>
          <small>Observed snapshot replay for these commits</small>
        </div>
      </div>
      <p className="pair-evidence-note">
        The model also receives the trial-merge conflict signal as an input, so that comparison is not independent.
      </p>
    </section>
  );
}

function FeatureRows({ features, values }) {
  return (
    <div className="feature-list">
      {features.map((feature) => (
        <div className="feature-item" key={feature.name}>
          <span className="feature-copy">
            <span className="feature-name">{feature.label}</span>
            <small title={feature.description}>{feature.description}</small>
          </span>
          <span className="feature-value">{formatFeature(values[feature.name])}</span>
        </div>
      ))}
    </div>
  );
}

function FeatureValues({ analysis, featureGroups }) {
  const original = analysis.features || {};
  // Results saved before v4 have no extended_features, so their v4 groups are left out.
  const values = { ...analysis.extended_features, ...original };
  const groups = featureGroups
    .map((group) => ({
      ...group,
      features: group.features.filter((feature) => Object.hasOwn(values, feature.name)),
    }))
    .filter((group) => group.features.length > 0);

  return (
    <>
      <span className="detail-meta-label">Extracted features · {Object.keys(values).length}</span>
      {groups.length ? (
        <div aria-label="Prediction feature values" className="analysis-feature-groups">
          {groups.map((group) =>
            Object.hasOwn(original, group.features[0].name) ? (
              <div className="analysis-feature-group" key={group.id}>
                <h4>{group.label}</h4>
                <FeatureRows features={group.features} values={values} />
              </div>
            ) : (
              <details className="model-feature-group analysis-feature-group" key={group.id}>
                <summary>
                  <span>{group.label}</span>
                  <small>{group.features.length} features</small>
                </summary>
                <FeatureRows features={group.features} values={values} />
              </details>
            ),
          )}
        </div>
      ) : (
        <div aria-label="Prediction feature values" className="feature-list" style={{ marginTop: 9 }}>
          {Object.entries(values).map(([name, value]) => (
            <div className="feature-item" key={name}>
              <span className="feature-name" title={name}>{name.replaceAll("_", " ")}</span>
              <span className="feature-value">{formatFeature(value)}</span>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

export function AnalysisDetails({ state, onRetry, onClose, thresholds, featureGroups = [] }) {
  const dialogRef = useRef(null);
  const closeTimerRef = useRef(null);
  const [isClosing, setIsClosing] = useState(false);

  const requestClose = () => {
    if (isClosing) return;
    setIsClosing(true);
    closeTimerRef.current = window.setTimeout(onClose, 320);
  };

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => {
      window.clearTimeout(closeTimerRef.current);
      if (dialog?.open) dialog.close();
    };
  }, []);

  return (
    <dialog
      aria-describedby="detail-description"
      aria-labelledby="detail-title"
      className="detail-dialog"
      data-closing={isClosing ? "true" : undefined}
      onCancel={(event) => {
        event.preventDefault();
        requestClose();
      }}
      onClick={(event) => {
        if (event.target === dialogRef.current) requestClose();
      }}
      ref={dialogRef}
    >
      <section className="panel detail-modal">
      <div className="panel-heading detail-modal-heading">
        <div>
          <h2 id="detail-title">Prediction details</h2>
          <p id="detail-description">Actual model output, selected threshold, commits, and extracted features.</p>
        </div>
        <div className="detail-modal-actions">
          {state.data ? <RiskTag analysis={state.data} /> : null}
          <button aria-label="Close prediction details" autoFocus className="detail-modal-close" onClick={requestClose} type="button">
            <Icon name="close" size={18} />
          </button>
        </div>
      </div>

      {state.error ? (
        <StatusMessage
          actionLabel="Retry details"
          kind="error"
          message={`${state.error} Select the record again after the backend is available.`}
          onAction={onRetry}
          title="Could not load analysis details"
        />
      ) : state.loading ? (
        <StatusMessage kind="loading" message="Loading the selected analysis…" />
      ) : !state.data ? (
        <EmptyState
          message="Choose a saved analysis from the risk-pair list or history to inspect its complete output."
          title="Select an analysis"
        />
      ) : (
        <div className="analysis-detail-grid">
          <div>
            <div className={`detail-score ${state.data.above_threshold ? "is-high" : "is-low"}`}>
              <div>
                <span className="detail-meta-label">Uncalibrated model score</span>
                <strong>{formatScore(state.data.risk_score)}</strong>
                <small>Score output · not a probability</small>
              </div>
              <div className="detail-result-status">
                <RiskTag analysis={state.data} />
                <span>Threshold {formatScore(state.data.threshold)}</span>
              </div>
            </div>

            <div className="detail-threshold-bar">
              <span className="detail-meta-label">Score position versus both model thresholds</span>
              <ThresholdScoreBar analysis={state.data} thresholds={thresholds} showLegend />
            </div>

            <EvidenceComparison analysis={state.data} />

            <div className="detail-meta">
              <div className="detail-meta-item">
                <span className="detail-meta-label">Repository</span>
                <span className="detail-meta-value">
                  {state.data.repository_url ? (
                    <a href={state.data.repository_url} rel="noreferrer" target="_blank">
                      {state.data.repository_name || state.data.repository_id}
                      <Icon name="externalLink" size={13} />
                    </a>
                  ) : (
                    state.data.repository_name || state.data.repository_id
                  )}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Branch A</span>
                <span className="detail-meta-value">
                  {state.data.branch_a.branch_url ? (
                    <a href={state.data.branch_a.branch_url} rel="noreferrer" target="_blank">
                      {state.data.branch_a.name}
                      <Icon name="externalLink" size={13} />
                    </a>
                  ) : state.data.branch_a.name}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Branch A commit</span>
                {state.data.branch_a.commit_url ? (
                  <a
                    className="detail-meta-value detail-commit-link"
                    href={state.data.branch_a.commit_url}
                    rel="noreferrer"
                    target="_blank"
                  >
                    <code>{state.data.branch_a.commit_sha}</code>
                    <Icon name="externalLink" size={13} />
                  </a>
                ) : (
                  <code className="detail-meta-value">{state.data.branch_a.commit_sha}</code>
                )}
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Branch B</span>
                <span className="detail-meta-value">
                  {state.data.branch_b.branch_url ? (
                    <a href={state.data.branch_b.branch_url} rel="noreferrer" target="_blank">
                      {state.data.branch_b.name}
                      <Icon name="externalLink" size={13} />
                    </a>
                  ) : state.data.branch_b.name}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Branch B commit</span>
                {state.data.branch_b.commit_url ? (
                  <a
                    className="detail-meta-value detail-commit-link"
                    href={state.data.branch_b.commit_url}
                    rel="noreferrer"
                    target="_blank"
                  >
                    <code>{state.data.branch_b.commit_sha}</code>
                    <Icon name="externalLink" size={13} />
                  </a>
                ) : (
                  <code className="detail-meta-value">{state.data.branch_b.commit_sha}</code>
                )}
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Threshold / decision</span>
                <span className="detail-meta-value">
                  {formatScore(state.data.threshold)} ·{" "}
                  {state.data.above_threshold ? "ABOVE THRESHOLD" : "BELOW THRESHOLD"}
                  {" · "}
                  {state.data.threshold_source === "custom" ? "Custom" : "Model default"}
                </span>
              </div>
              {Number.isFinite(state.data.calibrated_probability) ? (
                <div className="detail-meta-item">
                  <span className="detail-meta-label">Calibrated conflict probability</span>
                  <span className="detail-meta-value">
                    {(state.data.calibrated_probability * 100).toFixed(1)}% · not used for the decision
                  </span>
                </div>
              ) : null}
              <div className="detail-meta-item">
                <span className="detail-meta-label">Model version / operating point</span>
                <span className="detail-meta-value">
                  {state.data.model_version || state.data.feature_version || "Unavailable"} ·{" "}
                  {state.data.operating_point} · {state.data.model_status}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Risk classification</span>
                <span className="detail-meta-value">
                  <RiskTag analysis={state.data} />
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Native Git snapshot replay</span>
                <span className="detail-meta-value">
                  {state.data.snapshot_conflict === 1
                    ? "Merge conflict reproduced"
                    : "Replay completed without a merge conflict"}
                </span>
              </div>
              <div className="detail-meta-item">
                <span className="detail-meta-label">Analysis timestamp</span>
                <span className="detail-meta-value">
                  {formatTimestamp(state.data.analysis_timestamp)}
                </span>
              </div>
            </div>

            <div style={{ marginTop: 16 }}>
              <span className="detail-meta-label">Shared files (changed on both branches)</span>
              {state.data.shared_files?.length ? (
                <ul className="file-list">
                  {state.data.shared_files.map((file) => (
                    <li key={file}>{file}</li>
                  ))}
                </ul>
              ) : (
                <p className="message-copy" style={{ marginTop: 8 }}>
                  No paths were changed by both branch snapshots.
                </p>
              )}
              <p className="message-copy detail-evidence-note">
                Shared paths, the native Git replay result, and the model's score-versus-threshold
                classification are separate signals. A replay result is not proof of a historical
                public pull request conflict.
              </p>
            </div>
          </div>

          <div>
            <FeatureValues analysis={state.data} featureGroups={featureGroups} />
          </div>
        </div>
      )}
      </section>
    </dialog>
  );
}

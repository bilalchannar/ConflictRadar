import { memo } from "react";
import { formatTimestamp } from "../utils/risk.js";
import { RiskTag, ScoreMeter } from "./RiskTag.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

export const RiskPairList = memo(function RiskPairList({ analyses, loading, error, onRetry, onInspect, selectedAnalysisId, thresholds }) {
  return (
    <section aria-labelledby="pairs-title" className="panel section-anchor" id="pairs">
      <div className="panel-heading">
        <div>
          <h2 id="pairs-title">Analyzed branch pairs</h2>
          <p>Only saved analyses are shown; unscored pairs are not inferred.</p>
        </div>
        <span className="panel-kicker">{analyses.length} saved comparisons</span>
      </div>

      <div aria-label="Risk score colors" className="risk-legend">
        <span className="legend-item">
          <span className="legend-swatch low" /> Below cutoff
        </span>
        <span className="legend-item">
          <span className="legend-swatch near" /> Within 0.05 of cutoff
        </span>
        <span className="legend-item">
          <span className="legend-swatch high" /> At or above cutoff
        </span>
      </div>

      {error ? (
        <StatusMessage
          actionLabel="Retry history loading"
          kind="error"
          message={`${error} Check the backend connection, then retry.`}
          onAction={onRetry}
          title="Could not load saved pairs"
        />
      ) : loading ? (
        <StatusMessage kind="loading" message="Loading saved branch-pair analyses…" />
      ) : analyses.length === 0 ? (
        <EmptyState
          message="Run an analysis to create the first real branch-pair score. No sample scores are displayed."
          title="No saved risk pairs yet"
        />
      ) : (
        <div className="pair-list">
          {analyses.map((analysis) => (
            <article className={`pair-card ${selectedAnalysisId === analysis.analysis_id ? "selected" : ""}`} key={analysis.analysis_id}>
              <div>
                <div className="pair-branches">
                  <span>{analysis.branch_a.name}</span>
                  <span className="pair-separator">↔</span>
                  <span>{analysis.branch_b.name}</span>
                  <RiskTag analysis={analysis} />
                </div>
                <p className="pair-caption">
                  {analysis.repository_name || analysis.repository_id} ·{" "}
                  {formatTimestamp(analysis.analysis_timestamp)} ·{" "}
                  {analysis.operating_point} · {analysis.model_status}
                </p>
                <button
                  className="text-button inspect-details-button"
                  onClick={() => onInspect(analysis.analysis_id)}
                  type="button"
                >
                  Inspect details
                </button>
              </div>
              <ScoreMeter analysis={analysis} thresholds={thresholds} />
            </article>
          ))}
        </div>
      )}
    </section>
  );
});

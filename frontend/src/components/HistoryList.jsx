import { memo } from "react";
import { Icon } from "./Icon.jsx";
import { formatScore, formatTimestamp } from "../utils/risk.js";
import { RiskTag } from "./RiskTag.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

export const HistoryList = memo(function HistoryList({ analyses, loading, error, onRetry, onInspect, selectedAnalysisId }) {
  return (
    <section aria-labelledby="history-title" className="panel section-anchor" id="history">
      <div className="panel-heading">
        <div>
          <h2 id="history-title">Analysis history</h2>
          <p>Configured repository results, newest first. Any legacy demo rows are excluded from this view.</p>
        </div>
        <span className="panel-kicker">{analyses.length} records</span>
      </div>

      {error ? (
        <StatusMessage
          actionLabel="Retry history loading"
          kind="error"
          message={`${error} Check PostgreSQL and the backend, then retry.`}
          onAction={onRetry}
          title="History is unavailable"
        />
      ) : loading ? (
        <StatusMessage kind="loading" message="Loading saved analysis history…" />
      ) : analyses.length === 0 ? (
        <EmptyState
          message="Completed analyses will appear here after the backend saves them."
          title="History is empty"
        />
      ) : (
        <div className="history-list">
          {analyses.map((analysis) => (
            <article className={`history-row ${selectedAnalysisId === analysis.analysis_id ? "selected" : ""}`} key={analysis.analysis_id}>
              <div className="history-main">
                <div className="history-title">
                  <span>{analysis.branch_a.name}</span>
                  <span className="pair-separator">↔</span>
                  <span>{analysis.branch_b.name}</span>
                  <RiskTag analysis={analysis} />
                </div>
                <p className="history-meta">
                  {formatTimestamp(analysis.analysis_timestamp)} ·{" "}
                  {analysis.repository_name || analysis.repository_id} · threshold{" "}
                  {formatScore(analysis.threshold)}
                </p>
              </div>
              <span className="history-score" title="Uncalibrated model score">
                {formatScore(analysis.risk_score)}
              </span>
              <button
                aria-label={`Open analysis ${analysis.branch_a.name} versus ${analysis.branch_b.name}`}
                className="history-open"
                onClick={() => onInspect(analysis.analysis_id)}
                type="button"
              >
                Details <Icon name="arrow" size={13} />
              </button>
            </article>
          ))}
        </div>
      )}
    </section>
  );
});

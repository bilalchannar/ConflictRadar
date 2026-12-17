import { memo } from "react";
import { formatScore, formatTimestamp } from "../utils/risk.js";
import { Icon } from "./Icon.jsx";
import { RiskTag } from "./RiskTag.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

function ScoreComparison({ analysis, threshold }) {
  const score = analysis?.risk_score;
  const selectedThreshold = analysis?.threshold ?? threshold;
  const width = Number.isFinite(score) ? Math.min(100, Math.max(0, score * 100)) : 0;
  const marker = Number.isFinite(selectedThreshold)
    ? Math.min(100, Math.max(0, selectedThreshold * 100))
    : 0;

  return (
    <div
      aria-label={
        analysis
          ? `Score ${formatScore(score)} compared with threshold ${formatScore(selectedThreshold)}`
          : `No score yet; default threshold ${formatScore(selectedThreshold)}`
      }
      className="comparison-track"
      role="img"
    >
      <span
        className={`comparison-fill${analysis ? ` ${analysis.above_threshold ? "high" : "low"}` : ""}`}
        style={{ width: `${width}%` }}
      />
      <span aria-hidden="true" className="comparison-threshold" style={{ left: `${marker}%` }} />
    </div>
  );
}

export const RepositoryOverview = memo(function RepositoryOverview({
  repositories,
  analyses,
  loading,
  error,
  onRetry,
  onSelectRepository,
  onInspectAnalysis,
}) {
  const latestByRepository = new Map();
  analyses.forEach((analysis) => {
    if (!latestByRepository.has(analysis.repository_id)) {
      latestByRepository.set(analysis.repository_id, analysis);
    }
  });

  return (
    <section aria-labelledby="repository-overview-title" className="panel repository-overview section-anchor" id="repository-overview">
      <div className="panel-heading">
        <div>
          <h2 id="repository-overview-title">Four-repository demo</h2>
          <p>Public GitHub repositories with saved outputs from the existing local model.</p>
        </div>
        <span className="panel-kicker">{repositories.length} configured repositories</span>
      </div>

      {error ? (
        <StatusMessage
          actionLabel="Retry repository loading"
          kind="error"
          message={error}
          onAction={onRetry}
          title="Repository overview unavailable"
        />
      ) : loading ? (
        <StatusMessage kind="loading" message="Loading the configured Git repositories…" />
      ) : repositories.length === 0 ? (
        <EmptyState
          message="Configure the four public GitHub mirrors to compare actual model scores."
          title="No repositories configured"
        />
      ) : (
        <>
          <div className="repository-card-grid">
            {repositories.map((repository) => {
              const analysis = latestByRepository.get(repository.repository_id);
              const threshold = analysis?.threshold ?? repository.default_threshold;
              return (
                <article
                  className="repository-card"
                  data-testid="repository-card"
                  key={repository.repository_id}
                >
                  <div className="repository-card-heading">
                    <div className="repository-card-identity">
                      <span className="repo-avatar" aria-hidden="true">
                        <Icon name="repository" size={18} />
                      </span>
                      <div className="repository-card-title">
                        <h3>{repository.full_name}</h3>
                        <span>{repository.branch_count} branches</span>
                      </div>
                    </div>
                    <a
                      aria-label={`Open ${repository.full_name} on GitHub`}
                      className="repository-open-link"
                      href={repository.github_url}
                      rel="noreferrer"
                      target="_blank"
                    >
                      <Icon name="github" size={16} />
                    </a>
                  </div>
                  {analysis ? (
                    <div className="repository-card-status">
                      <RiskTag analysis={analysis} />
                    </div>
                  ) : null}

                  {analysis ? (
                    <p className="repository-card-branches">
                      {analysis.branch_a.branch_url ? (
                        <a href={analysis.branch_a.branch_url} rel="noreferrer" target="_blank">
                          {analysis.branch_a.name}
                        </a>
                      ) : analysis.branch_a.name}
                      {" ↔ "}
                      {analysis.branch_b.branch_url ? (
                        <a href={analysis.branch_b.branch_url} rel="noreferrer" target="_blank">
                          {analysis.branch_b.name}
                        </a>
                      ) : analysis.branch_b.name}
                    </p>
                  ) : null}

                  <dl className="repository-card-metrics">
                    <div>
                      <dt>Latest score</dt>
                      <dd>{analysis ? formatScore(analysis.risk_score) : "—"}</dd>
                    </div>
                    <div>
                      <dt>Selected threshold</dt>
                      <dd>{formatScore(threshold)}</dd>
                    </div>
                    <div>
                      <dt>Threshold decision</dt>
                      <dd>{analysis ? (analysis.above_threshold ? "Above threshold" : "Below threshold") : "—"}</dd>
                    </div>
                    <div>
                      <dt>Last analysis</dt>
                      <dd>{analysis ? formatTimestamp(analysis.analysis_timestamp) : "Not analyzed yet"}</dd>
                    </div>
                  </dl>

                  <ScoreComparison analysis={analysis} threshold={threshold} />
                  <button
                    className="text-button repository-card-action"
                    onClick={() => (
                      analysis
                        ? onInspectAnalysis(analysis.analysis_id)
                        : onSelectRepository(repository.repository_id)
                    )}
                    type="button"
                  >
                    {analysis ? "View details" : "Analyze repository"}
                    <Icon name="arrow" size={13} />
                  </button>
                </article>
              );
            })}
          </div>

          <div aria-label="Repository score comparison" className="repository-comparison">
            <div className="repository-comparison-heading">
              <h3>Score versus selected threshold</h3>
              <span>Bars are model scores; markers are thresholds</span>
            </div>
            {repositories.map((repository) => {
              const analysis = latestByRepository.get(repository.repository_id);
              const threshold = analysis?.threshold ?? repository.default_threshold;
              return (
                <div className="comparison-row" data-testid="repository-comparison-row" key={repository.repository_id}>
                  <span className="comparison-name">{repository.full_name}</span>
                  <ScoreComparison analysis={analysis} threshold={threshold} />
                  <span className="comparison-value">
                    {analysis ? formatScore(analysis.risk_score) : "—"}
                  </span>
                  {analysis ? <RiskTag analysis={analysis} /> : <span className="risk-pill neutral">Not analyzed</span>}
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
});

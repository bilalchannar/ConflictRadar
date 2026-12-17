import { Icon } from "./Icon.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

function formatNumber(value, digits = 3) {
  return Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function formatPercent(value) {
  return Number.isFinite(value) ? `${(value * 100).toFixed(1)}%` : "—";
}

function Matrix({ row }) {
  const matrix = row.confusion_matrix;
  return (
    <div className="confusion-matrix-card">
      <div className="confusion-matrix-heading">
        <h4>{row.label}</h4>
        <span>threshold {formatNumber(row.threshold)}</span>
      </div>
      <table className="confusion-matrix">
        <thead>
          <tr><th>Actual ↓ / Predicted →</th><th>Clean</th><th>Conflict</th></tr>
        </thead>
        <tbody>
          <tr><th>Clean</th><td>{matrix.true_clean}</td><td className="matrix-error">{matrix.false_conflict}</td></tr>
          <tr><th>Conflict</th><td className="matrix-error">{matrix.missed_conflict}</td><td>{matrix.true_conflict}</td></tr>
        </tbody>
      </table>
      <p className="matrix-key">Diagonal cells are correct classifications; red cells are errors.</p>
    </div>
  );
}

function MetricRows({ rows }) {
  return rows.map((row) => (
    <tr className={row.kind === "model" ? "model-metric-row" : "baseline-metric-row"} key={row.key}>
      <th scope="row">{row.label}</th>
      <td>{formatNumber(row.threshold)}</td>
      <td>{formatPercent(row.conflict_precision)}</td>
      <td>{formatPercent(row.conflict_recall)}</td>
      <td>{formatPercent(row.conflict_f1)}</td>
      <td>{formatPercent(row.conflict_roc_auc)}</td>
      <td>{row.confusion_matrix.false_conflict}</td>
      <td>{row.confusion_matrix.missed_conflict}</td>
    </tr>
  ));
}

export function ModelPerformance({ state, onRetry }) {
  const data = state.data;
  const evaluation = data?.fresh_evaluation;
  const model = data?.model;
  const metrics = evaluation ? [...evaluation.model_rows, ...evaluation.baseline_rows] : [];

  return (
    <section aria-labelledby="model-performance-title" className="panel section-anchor model-performance-panel" id="model-performance">
      <div className="panel-heading">
        <div>
          <h2 id="model-performance-title">Model and performance</h2>
          <p>Frozen model details and results from the saved fresh-set evaluation.</p>
        </div>
        {model ? <span className="panel-kicker">Research candidate · not promoted</span> : null}
      </div>

      {state.error ? (
        <StatusMessage
          actionLabel="Retry model data"
          kind="error"
          message={state.error}
          onAction={onRetry}
          title="Model evaluation unavailable"
        />
      ) : state.loading ? (
        <StatusMessage kind="loading" message="Loading frozen model metadata and evaluation files…" />
      ) : !model || !evaluation ? (
        <EmptyState message="Saved model metadata is unavailable." title="No model data" />
      ) : (
        <>
          <div className="model-summary-grid">
            <div className="model-summary-card">
              <span className="detail-meta-label">Model type</span>
              <strong>{model.type}</strong>
              <span>{model.library} · version {model.version}</span>
              {model.parameters ? (
                <small>max leaf nodes {model.parameters.max_leaf_nodes} · class weighting {model.parameters.class_weight || "none"}</small>
              ) : null}
            </div>
            <div className="model-summary-card evaluation-summary-card">
              <span className="detail-meta-label">Fresh held-out replay set</span>
              <strong>{evaluation.cases.toLocaleString()} cases</strong>
              <span>{evaluation.conflicts.toLocaleString()} conflict labels · {evaluation.clean_cases.toLocaleString()} clean labels</span>
              <small>{evaluation.repository_families} repository families · frozen-model hash {evaluation.model_hash_verified ? "verified" : "not verified"}</small>
            </div>
          </div>

          <div className="model-thresholds">
            <span className="model-subheading">Decision thresholds</span>
            {Object.entries(model.thresholds).map(([name, value]) => (
              <span className={`model-threshold-chip ${name}`} key={name}>
                <span className="threshold-chip-marker" />
                {name === "balanced" ? "Balanced" : "Precision"} <strong>{formatNumber(value)}</strong>
              </span>
            ))}
          </div>

          <div className="model-feature-groups">
            <div className="model-section-heading">
              <h3>{model.feature_count} extracted features</h3>
              <span>Grouped by the kind of signal they describe</span>
            </div>
            <div className="feature-group-grid">
              {model.feature_groups.map((group) => (
                <details className="model-feature-group" key={group.id}>
                  <summary>
                    <span>{group.label}</span>
                    <small>{group.features.length} features</small>
                  </summary>
                  <ul>
                    {group.features.map((feature) => (
                      <li key={feature.name} title={feature.description}>
                        <span>{feature.label}</span>
                        <code>{feature.description}</code>
                      </li>
                    ))}
                  </ul>
                </details>
              ))}
            </div>
          </div>

          <div className="fresh-metrics-section">
            <div className="model-section-heading">
              <h3>Fresh-set comparison</h3>
              <span>Conflict-class metrics · n={evaluation.cases.toLocaleString()}</span>
            </div>
            <div className="performance-table-wrap">
              <table className="performance-table">
                <thead>
                  <tr>
                    <th>Method</th><th>Threshold</th><th>Precision</th><th>Recall</th>
                    <th>F1</th><th>ROC AUC</th><th>False alarms</th><th>Missed conflicts</th>
                  </tr>
                </thead>
                <tbody><MetricRows rows={metrics} /></tbody>
              </table>
            </div>
            <div className="confusion-matrix-grid">
              {evaluation.model_rows.map((row) => <Matrix key={row.key} row={row} />)}
            </div>
            <p className="evaluation-note">
              <Icon name="info" size={15} />
              <span>
                Confusion-matrix rows are actual clean/conflict labels; columns are predicted clean/conflict.
                The fresh set is a convenience sample, not representative of all GitHub repositories.
              </span>
            </p>
            <p className="evaluation-caveat">
              The model uses <code>snapshot_conflict</code>—the observed trial-merge result—as one of its 25 inputs.
              Its live comparison with a trial merge is therefore not independent evidence of predictive value.
            </p>
          </div>

          <div className="model-feature-groups model-limitations">
            <div className="model-section-heading">
              <h3>Evaluation limits</h3>
              <span>{evaluation.protocol}</span>
            </div>
            <ul>
              {evaluation.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
            </ul>
          </div>
        </>
      )}
    </section>
  );
}

import { formatScore, getRiskBand } from "../utils/risk.js";

export function RiskTag({ analysis }) {
  const risk = getRiskBand(analysis);
  return <span className={`risk-pill ${risk.tone}`}>{risk.label}</span>;
}

export function ThresholdScoreBar({ analysis, thresholds = {}, showLegend = false, fillTone = "" }) {
  const available = analysis?.operating_points || {};
  const score = Number.isFinite(analysis?.risk_score)
    ? Math.min(1, Math.max(0, analysis.risk_score))
    : 0;
  const balanced = thresholds.balanced ?? available.balanced?.threshold;
  const precision = thresholds.precision ?? available.precision?.threshold;
  const appliedTone = fillTone || getRiskBand(analysis).tone;
  const thresholdLabel = (name, value) => `${name} threshold ${formatScore(value)}`;

  return (
    <div className={`threshold-score-bar${showLegend ? " has-legend" : ""}`}>
      <div
        aria-label={`Uncalibrated model score ${formatScore(score)}; balanced threshold ${formatScore(balanced)}; precision threshold ${formatScore(precision)}`}
        className="score-track threshold-score-track"
        role="img"
      >
        <div className={`score-fill ${appliedTone}`} style={{ width: `${score * 100}%` }} />
        {Number.isFinite(balanced) ? (
          <span
            className="score-threshold-marker balanced"
            style={{ left: `${balanced * 100}%` }}
            title={thresholdLabel("Balanced", balanced)}
          />
        ) : null}
        {Number.isFinite(precision) ? (
          <span
            className="score-threshold-marker precision"
            style={{ left: `${precision * 100}%` }}
            title={thresholdLabel("Precision", precision)}
          />
        ) : null}
      </div>
      {showLegend ? (
        <div className="threshold-score-legend">
          {Number.isFinite(balanced) ? <span><i className="balanced" />Balanced {formatScore(balanced)}</span> : null}
          {Number.isFinite(precision) ? <span><i className="precision" />Precision {formatScore(precision)}</span> : null}
        </div>
      ) : null}
    </div>
  );
}

export function ScoreMeter({ analysis, thresholds }) {
  const risk = getRiskBand(analysis);

  return (
    <div
      aria-label={`Uncalibrated model score ${formatScore(analysis.risk_score)}`}
      className="pair-score-area"
    >
      <span className="score-number">{formatScore(analysis.risk_score)}</span>
      <ThresholdScoreBar analysis={analysis} thresholds={thresholds} fillTone={risk.tone} />
    </div>
  );
}

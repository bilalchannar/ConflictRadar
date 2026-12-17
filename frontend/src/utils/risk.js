export function getRiskBand(analysis) {
  const score = analysis?.risk_score;
  const threshold = analysis?.threshold;

  if (!Number.isFinite(score) || !Number.isFinite(threshold)) {
    return { label: "Unknown", tone: "neutral" };
  }

  if (analysis.above_threshold) {
    return { label: "HIGH RISK", tone: "high" };
  }

  if (score >= threshold - 0.05) {
    return { label: "NEAR THRESHOLD", tone: "near" };
  }

  return { label: "SAFE", tone: "low" };
}

export function formatScore(score) {
  return Number.isFinite(score) ? score.toFixed(4) : "—";
}

export function formatTimestamp(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Timestamp unavailable";
  }

  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

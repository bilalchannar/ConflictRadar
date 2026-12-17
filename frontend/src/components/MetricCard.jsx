import { memo, useEffect, useState } from "react";
import { Icon } from "./Icon.jsx";

export const MetricCard = memo(function MetricCard({ label, value, note, icon, tone = "" }) {
  const [displayValue, setDisplayValue] = useState(value);

  useEffect(() => {
    if (typeof value !== "number") {
      setDisplayValue(value);
      return undefined;
    }

    const from = typeof displayValue === "number" ? displayValue : 0;
    const startedAt = performance.now();
    const duration = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches
      ? 0
      : 420;
    let frame;
    const animate = (now) => {
      const progress = duration === 0 ? 1 : Math.min(1, (now - startedAt) / duration);
      const eased = 1 - (1 - progress) ** 3;
      setDisplayValue(Math.round(from + (value - from) * eased));
      if (progress < 1) frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
    // Keep the previous displayed value as the next animation's starting point.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <article className={`stat-card ${tone ? `accent-${tone}` : ""}`}>
      <div className="stat-topline">
        <span className="stat-label">{label}</span>
        <span className="stat-icon">
          <Icon name={icon} size={16} />
        </span>
      </div>
      <p aria-live="polite" className="stat-value">{displayValue}</p>
      <p className="stat-footnote">{note}</p>
    </article>
  );
});

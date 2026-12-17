import { Icon } from "./Icon.jsx";

export function StatusMessage({
  title,
  message,
  kind = "info",
  actionLabel,
  onAction,
}) {
  if (kind === "loading") {
    return (
      <div aria-live="polite" className="loading-state" role="status">
        <div className="loading-line">
          <span className="spinner" />
          <span>{message}</span>
        </div>
        <div aria-hidden="true" className="skeleton-lines">
          <span /><span /><span />
        </div>
      </div>
    );
  }

  const icon = kind === "error" ? "alert" : kind === "warning" ? "alert" : "info";

  return (
    <div className={`message ${kind}`} role={kind === "error" ? "alert" : "status"}>
      <Icon className="message-icon" name={icon} size={17} />
      <div>
        <p className="message-title">{title}</p>
        <p className="message-copy">{message}</p>
        {actionLabel && onAction ? (
          <button className="text-button message-action" onClick={onAction} type="button">
            {actionLabel}
          </button>
        ) : null}
      </div>
    </div>
  );
}

export function EmptyState({ title, message }) {
  return (
    <div className="empty-state">
      <strong>{title}</strong>
      <p>{message}</p>
    </div>
  );
}

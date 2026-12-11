import { useEffect, useRef } from "react";
import { AlertTriangle, Inbox, Loader2, RefreshCw } from "lucide-react";

// Every status the API can return, mapped to a colour tone and a friendly label.
const STATUS_STYLES = {
  PROVIDER_PENDING: { tone: "warn", label: "Pending" },
  LEDGER_POSTED: { tone: "good", label: "Posted" },
  FAILED: { tone: "bad", label: "Failed" },
  PENDING_SETTLEMENT: { tone: "info", label: "Awaiting settlement" },
  SETTLEMENT_SIMULATED_ONLY: { tone: "purple", label: "Settled (simulated)" },
  NOT_ELIGIBLE: { tone: "neutral", label: "Not eligible" },
  BALANCED: { tone: "good", label: "Balanced" },
  UNBALANCED: { tone: "bad", label: "Unbalanced" },
  MATCHED: { tone: "good", label: "Matched" },
  SIMULATED_ONLY: { tone: "purple", label: "Simulated only" },
  RECONCILED: { tone: "good", label: "Reconciled" },
  MISMATCH: { tone: "bad", label: "Mismatch" },
  ONLINE: { tone: "good", label: "Online" },
  OFFLINE: { tone: "bad", label: "Offline" },
  ACTIVE: { tone: "good", label: "Active" },
};

export function Badge({ status, raw = false }) {
  const style = STATUS_STYLES[status] ?? { tone: "neutral", label: status };
  return (
    <span className={`badge ${style.tone}`} title={status}>
      <span className="badge-dot" />
      {raw ? status : style.label}
    </span>
  );
}

export function Stat({ label, value, hint, icon: Icon, tone = "slate" }) {
  return (
    <div className="stat">
      <div className="stat-top">
        <span className="stat-label">{label}</span>
        {Icon && (
          <span className={`stat-icon tone-${tone}`}>
            <Icon size={18} strokeWidth={2} />
          </span>
        )}
      </div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

export function Spinner({ label = "Loading…" }) {
  return (
    <div className="loading">
      <Loader2 className="spin" size={18} />
      {label}
    </div>
  );
}

export function Empty({ title = "Nothing here yet", icon: Icon = Inbox, children }) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={22} />
      </div>
      <div className="empty-title">{title}</div>
      {children && <p className="muted">{children}</p>}
    </div>
  );
}

export function ErrorBox({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="alert error" role="alert">
      <AlertTriangle size={16} />
      <span>{error}</span>
      {onRetry && (
        <button className="link" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <header className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {children && <div className="page-actions">{children}</div>}
    </header>
  );
}

export function Card({ title, action, flush = false, children }) {
  return (
    <section className={`card ${flush ? "flush" : ""}`}>
      {(title || action) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function Confirm({
  open,
  title,
  children,
  confirmLabel = "Confirm",
  tone = "primary",
  busy,
  onConfirm,
  onCancel,
}) {
  const confirmBtn = useRef(null);

  useEffect(() => {
    if (!open) return;
    confirmBtn.current?.focus();
    const closeOnEscape = (e) => e.key === "Escape" && !busy && onCancel();
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open, busy, onCancel]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && !busy && onCancel()}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <h2 id="modal-title">{title}</h2>
        <div className="modal-body">{children}</div>
        <div className="modal-actions">
          <button className="btn ghost" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button ref={confirmBtn} className={`btn ${tone}`} onClick={onConfirm} disabled={busy}>
            {busy ? (
              <>
                <Loader2 className="spin" size={16} /> Working…
              </>
            ) : (
              confirmLabel
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

export function LiveDot({ seconds }) {
  return (
    <span className="live" title={`Refreshes every ${seconds} seconds`}>
      <RefreshCw size={13} />
      Live
    </span>
  );
}

export function Avatar({ name, size = 32 }) {
  const initials = name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  // Pick a stable colour per name so the same person always looks the same.
  const hue = [...name].reduce((sum, ch) => sum + ch.charCodeAt(0), 0) % 360;
  return (
    <span
      className="avatar"
      style={{ width: size, height: size, background: `hsl(${hue} 70% 94%)`, color: `hsl(${hue} 55% 35%)` }}
      aria-hidden
    >
      {initials}
    </span>
  );
}

/**
 * Simple horizontal bar chart. Each chart shows a single measure, and the value
 * is always printed next to its bar, so nothing relies on colour alone.
 */
export function BarList({ rows, format = (v) => v }) {
  if (!rows.length) return <Empty title="No data yet" />;
  const max = Math.max(1, ...rows.map((r) => r.value));

  return (
    <div className="barlist">
      {rows.map((row) => (
        <div className="bar-row" key={row.label} title={`${row.label}: ${format(row.value)}`}>
          <div className="bar-meta">
            <span className="bar-label">{row.label}</span>
            <span className="bar-value">{format(row.value)}</span>
          </div>
          <div className="bar-track">
            <div className={`bar-fill ${row.tone ?? ""}`} style={{ width: `${(row.value / max) * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

/**
 * Donut chart for a part-to-whole split (e.g. transactions by status).
 * Slices are separated by a small gap, and the legend repeats every value.
 */
export function Donut({ slices, centerLabel }) {
  const total = slices.reduce((sum, s) => sum + s.value, 0);
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const gap = total > 0 && slices.filter((s) => s.value > 0).length > 1 ? 3 : 0;
  let offset = 0;

  return (
    <div className="donut">
      <svg viewBox="0 0 140 140" role="img" aria-label={centerLabel}>
        <circle cx="70" cy="70" r={radius} className="donut-track" />
        {total > 0 &&
          slices.map((slice) => {
            const length = (slice.value / total) * circumference;
            const dash = Math.max(length - gap, 0);
            const el = (
              <circle
                key={slice.label}
                cx="70"
                cy="70"
                r={radius}
                className={`donut-slice ${slice.tone}`}
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={-offset}
              >
                <title>{`${slice.label}: ${slice.value}`}</title>
              </circle>
            );
            offset += length;
            return el;
          })}
        <text x="70" y="66" className="donut-total">
          {total}
        </text>
        <text x="70" y="86" className="donut-caption">
          {centerLabel}
        </text>
      </svg>
      <ul className="legend">
        {slices.map((slice) => (
          <li key={slice.label}>
            <span className={`legend-swatch ${slice.tone}`} />
            <span className="legend-label">{slice.label}</span>
            <span className="legend-value">{slice.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

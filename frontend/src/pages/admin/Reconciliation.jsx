import { useState } from "react";
import { AlertTriangle, CheckCircle2, ListChecks, Loader2, Play } from "lucide-react";
import { api, formatDate, formatMoney } from "../../api";
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useApi } from "../../hooks";

function RunResult({ run }) {
  const ok = run.overall_status === "RECONCILED";
  const Icon = ok ? CheckCircle2 : AlertTriangle;

  const figures = [
    ["Successful payments", `${run.posted_txn_count} · ${formatMoney(run.posted_txn_total)}`],
    ["Matched with ledger", `${run.details.matched_transactions} of ${run.posted_txn_count}`],
    ["Payment ledger lines", run.details.ledger_entries_for_payments],
    ["Total debits", formatMoney(run.ledger_debit_total)],
    ["Total credits", formatMoney(run.ledger_credit_total)],
    ["Settled (simulated)", formatMoney(run.settled_total)],
    ["Posted, not settled", formatMoney(run.details.unsettled_posted_total)],
    ["Pending / failed", `${run.details.pending_transactions} / ${run.details.failed_transactions}`],
  ];

  return (
    <section className={`rec ${ok ? "ok" : "bad"}`}>
      <div className="rec-head">
        <span className="rec-icon">
          <Icon size={22} />
        </span>
        <div>
          <div className="rec-title">{ok ? "Everything lines up" : "Something doesn't match"}</div>
          <div className="muted small">
            <span className="ref">{run.reference}</span> · {formatDate(run.created_at)}
          </div>
        </div>
        <Badge status={run.overall_status} />
      </div>

      <div className="rec-checks">
        <div>
          <span className="muted small">Payments vs ledger</span>
          <Badge status={run.transaction_status} raw />
        </div>
        <div>
          <span className="muted small">Debits vs credits</span>
          <Badge status={run.ledger_status} raw />
        </div>
        <div>
          <span className="muted small">Settlement batches</span>
          <Badge status={run.settlement_status} raw />
        </div>
      </div>

      <dl className="kv cols">
        {figures.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>

      {run.issues.length > 0 && (
        <div className="issues">
          <h3>
            {run.issues.length} issue{run.issues.length === 1 ? "" : "s"} found
          </h3>
          <table className="table mini">
            <thead>
              <tr>
                <th>Area</th>
                <th>Reference</th>
                <th>Problem</th>
              </tr>
            </thead>
            <tbody>
              {run.issues.map((issue, i) => (
                <tr key={i}>
                  <td>{issue.area}</td>
                  <td className="ref">{issue.reference}</td>
                  <td>{issue.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function Reconciliation() {
  const showToast = useToast();
  const history = useApi("/admin/reconciliation");
  const [running, setRunning] = useState(false);

  async function runReconciliation() {
    setRunning(true);
    try {
      const run = await api("/admin/reconciliation", { method: "POST" });
      const ok = run.overall_status === "RECONCILED";
      showToast(
        ok ? "Reconciled: no issues found" : "Mismatch found. Check the issues below.",
        ok ? "success" : "error",
      );
      history.reload();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setRunning(false);
    }
  }

  const [latest, ...previous] = history.data ?? [];

  return (
    <>
      <PageHeader
        title="Reconciliation"
        subtitle="Checks payments against the ledger, debits against credits, balances against postings, and batches against their items."
      >
        <button className="btn primary" onClick={runReconciliation} disabled={running}>
          {running ? <Loader2 className="spin" size={16} /> : <Play size={16} />}
          {running ? "Running…" : "Run reconciliation"}
        </button>
      </PageHeader>

      <ErrorBox error={history.error} onRetry={history.reload} />

      {history.loading && !history.data ? (
        <Spinner />
      ) : !latest ? (
        <Card>
          <Empty title="No runs yet" icon={ListChecks}>
            Run a reconciliation to check that everything is consistent.
          </Empty>
        </Card>
      ) : (
        <>
          <RunResult run={latest} />

          {previous.length > 0 && (
            <Card flush title="Earlier runs">
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Run</th>
                      <th>Result</th>
                      <th>Payments</th>
                      <th>Ledger</th>
                      <th>Settlement</th>
                      <th className="num">Issues</th>
                    </tr>
                  </thead>
                  <tbody>
                    {previous.map((run) => (
                      <tr key={run.reference}>
                        <td data-label="Run">
                          <div className="ref">{run.reference}</div>
                          <div className="muted small">{formatDate(run.created_at)}</div>
                        </td>
                        <td data-label="Result">
                          <Badge status={run.overall_status} />
                        </td>
                        <td data-label="Payments">
                          <Badge status={run.transaction_status} />
                        </td>
                        <td data-label="Ledger">
                          <Badge status={run.ledger_status} />
                        </td>
                        <td data-label="Settlement">
                          <Badge status={run.settlement_status} />
                        </td>
                        <td data-label="Issues" className="num">
                          {run.issues.length}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </>
  );
}

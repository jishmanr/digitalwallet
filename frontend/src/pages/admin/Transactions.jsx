import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, X } from "lucide-react";
import { api, formatMoney } from "../../api";
import { Card, Confirm, ErrorBox, LiveDot, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useApi, useDebounced } from "../../hooks";
import TxnTable, { Filters } from "../TxnTable";

export default function AdminTransactions() {
  const showToast = useToast();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState("");
  const [status, setStatus] = useState(searchParams.get("status") ?? "");
  const [category, setCategory] = useState("");
  const [merchant, setMerchant] = useState("");
  const query = useDebounced(search);

  const merchants = useApi("/admin/merchants");
  const { data, error, loading, reload } = useApi("/admin/transactions", {
    params: { q: query, status, category, merchant },
    poll: 5000,
  });

  // The payment the admin is about to process, plus the chosen outcome.
  const [action, setAction] = useState(null);
  const [reason, setReason] = useState("");
  const [processing, setProcessing] = useState(false);

  function closeDialog() {
    setAction(null);
    setReason("");
  }

  async function processPayment() {
    setProcessing(true);
    try {
      const txn = await api(`/admin/transactions/${action.txn.id}/process`, {
        method: "POST",
        body: { outcome: action.outcome, reason: action.outcome === "FAILED" ? reason || null : null },
      });
      const failed = txn.status === "FAILED";
      showToast(
        `${txn.reference} ${failed ? "marked as failed" : "posted to the ledger"}`,
        failed ? "error" : "success",
      );
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setProcessing(false);
      closeDialog();
      reload();
    }
  }

  const isSuccess = action?.outcome === "SUCCESS";

  return (
    <>
      <PageHeader
        title="Transactions"
        subtitle="Every customer payment. Confirm or fail the ones still pending."
      >
        <LiveDot seconds={5} />
      </PageHeader>

      <Filters
        search={search}
        onSearch={setSearch}
        status={status}
        onStatus={setStatus}
        category={category}
        onCategory={setCategory}
        placeholder="Search reference, customer, mobile or merchant"
      >
        <select
          value={merchant}
          onChange={(e) => setMerchant(e.target.value)}
          aria-label="Filter by merchant"
        >
          <option value="">All merchants</option>
          {merchants.data?.map((m) => (
            <option key={m.code} value={m.code}>
              {m.name}
            </option>
          ))}
        </select>
      </Filters>

      <ErrorBox error={error} onRetry={reload} />

      <Card flush>
        {loading && !data ? (
          <Spinner />
        ) : (
          <TxnTable
            rows={data}
            show={["customer", "merchant"]}
            settlement
            actions={(txn) =>
              txn.status === "PROVIDER_PENDING" ? (
                <div className="row gap-sm">
                  <button
                    className="btn sm square success"
                    title="Mark as successful"
                    aria-label={`Mark ${txn.reference} as successful`}
                    onClick={() => setAction({ txn, outcome: "SUCCESS" })}
                  >
                    <Check size={16} />
                  </button>
                  <button
                    className="btn sm square danger-soft"
                    title="Mark as failed"
                    aria-label={`Mark ${txn.reference} as failed`}
                    onClick={() => setAction({ txn, outcome: "FAILED" })}
                  >
                    <X size={16} />
                  </button>
                </div>
              ) : (
                <span className="muted small">Done</span>
              )
            }
          />
        )}
      </Card>

      <Confirm
        open={Boolean(action)}
        busy={processing}
        onCancel={closeDialog}
        onConfirm={processPayment}
        tone={isSuccess ? "success" : "danger"}
        title={isSuccess ? "Mark this payment as successful?" : "Mark this payment as failed?"}
        confirmLabel={isSuccess ? "Post to ledger" : "Mark as failed"}
      >
        {action && (
          <>
            <div className="confirm-amount">{formatMoney(action.txn.amount)}</div>
            <dl className="kv">
              <div>
                <dt>Reference</dt>
                <dd className="ref">{action.txn.reference}</dd>
              </div>
              <div>
                <dt>From</dt>
                <dd>{action.txn.customer.name}</dd>
              </div>
              <div>
                <dt>To</dt>
                <dd>{action.txn.merchant.name}</dd>
              </div>
            </dl>

            {isSuccess ? (
              <ul className="effects">
                <li>Status changes to LEDGER_POSTED</li>
                <li>Customer wallet is debited {formatMoney(action.txn.amount)}</li>
                <li>Merchant payable goes up by the same amount</li>
                <li>A balanced debit and credit are written to the ledger</li>
              </ul>
            ) : (
              <>
                <ul className="effects">
                  <li>Status changes to FAILED. No money moves and nothing is posted.</li>
                </ul>
                <label className="field">
                  <span>Reason (optional)</span>
                  <input
                    value={reason}
                    maxLength={200}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="e.g. Declined by provider"
                  />
                </label>
              </>
            )}
          </>
        )}
      </Confirm>
    </>
  );
}

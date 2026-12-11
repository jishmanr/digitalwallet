import { useState } from "react";
import { ArrowLeftRight, Banknote, ListChecks } from "lucide-react";
import { api, formatMoney } from "../../api";
import { Card, Confirm, Empty, ErrorBox, PageHeader, Spinner, Stat } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useApi } from "../../hooks";
import { BatchCard } from "../merchant/Settlements";
import TxnTable from "../TxnTable";

export default function AdminSettlements() {
  const showToast = useToast();
  const [merchant, setMerchant] = useState("");
  const merchants = useApi("/admin/merchants");
  const eligible = useApi("/admin/settlements/eligible", { params: { merchant }, poll: 10000 });
  const batches = useApi("/admin/settlements");

  const [confirming, setConfirming] = useState(false);
  const [creating, setCreating] = useState(false);

  async function createBatch() {
    setCreating(true);
    try {
      const created = await api("/admin/settlements", {
        method: "POST",
        body: { merchant_code: merchant || null },
      });
      const refs = created.map((b) => b.batch_reference).join(", ");
      showToast(`Created ${created.length === 1 ? "batch" : `${created.length} batches`}: ${refs}`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setCreating(false);
      setConfirming(false);
      eligible.reload();
      batches.reload();
    }
  }

  const preview = eligible.data;

  return (
    <>
      <PageHeader
        title="Settlements"
        subtitle="Batch posted payments that haven't been settled yet. Simulation only, no bank transfer."
      />

      <Card
        title="Ready to settle"
        action={
          <div className="row gap">
            <select value={merchant} onChange={(e) => setMerchant(e.target.value)} aria-label="Merchant">
              <option value="">All merchants</option>
              {merchants.data?.map((m) => (
                <option key={m.code} value={m.code}>
                  {m.name}
                </option>
              ))}
            </select>
            <button className="btn primary" disabled={!preview?.count} onClick={() => setConfirming(true)}>
              <ArrowLeftRight size={16} /> Create batch
            </button>
          </div>
        }
      >
        <ErrorBox error={eligible.error} />
        {!preview ? (
          <Spinner />
        ) : (
          <>
            <div className="stats compact">
              <Stat label="Eligible payments" value={preview.count} icon={ListChecks} tone="blue" />
              <Stat
                label="Settlement total"
                value={formatMoney(preview.total)}
                icon={Banknote}
                tone="indigo"
              />
            </div>
            <TxnTable
              rows={preview.transactions}
              show={["customer", "merchant"]}
              settlement
              emptyText="Everything posted has already been batched. Pending and failed payments are never included."
            />
          </>
        )}
      </Card>

      <Card title="Batch history">
        {batches.loading && !batches.data ? (
          <Spinner />
        ) : batches.data?.length ? (
          batches.data.map((b) => <BatchCard key={b.id} batch={b} showMerchant />)
        ) : (
          <Empty title="No batches yet" icon={ArrowLeftRight} />
        )}
      </Card>

      <Confirm
        open={confirming}
        busy={creating}
        onCancel={() => setConfirming(false)}
        onConfirm={createBatch}
        title="Create settlement batch?"
        confirmLabel="Create batch"
      >
        <div className="confirm-amount">{formatMoney(preview?.total ?? 0)}</div>
        <p className="muted">
          {preview?.count} payment{preview?.count === 1 ? "" : "s"} will be grouped into one batch per
          merchant and marked SETTLEMENT_SIMULATED_ONLY.
        </p>
      </Confirm>
    </>
  );
}

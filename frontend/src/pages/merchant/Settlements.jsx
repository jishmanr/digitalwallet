import { useState } from "react";
import { ArrowLeftRight, ChevronDown, Hourglass, Landmark } from "lucide-react";
import { formatDate, formatMoney } from "../../api";
import { Badge, Card, Empty, ErrorBox, LiveDot, PageHeader, Spinner, Stat } from "../../components/ui";
import { useApi } from "../../hooks";

export function BatchCard({ batch, showMerchant = false }) {
  const [open, setOpen] = useState(false);
  const count = batch.transaction_count;

  return (
    <div className={`batch ${open ? "open" : ""}`}>
      <button className="batch-head" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <span className="batch-icon">
          <ArrowLeftRight size={16} />
        </span>
        <div className="batch-title">
          <div className="ref strong">{batch.batch_reference}</div>
          <div className="muted small">
            {formatDate(batch.created_at)}
            {showMerchant && ` · ${batch.merchant.name}`}
          </div>
        </div>
        <div className="batch-right">
          <span className="muted small">
            {count} payment{count === 1 ? "" : "s"}
          </span>
          <strong>{formatMoney(batch.total_amount, batch.currency)}</strong>
          <Badge status={batch.status} />
          <ChevronDown size={18} className="chevron" />
        </div>
      </button>

      {open && (
        <table className="table mini">
          <thead>
            <tr>
              <th>Transaction</th>
              <th>Category</th>
              <th>Date</th>
              <th className="num">Amount</th>
            </tr>
          </thead>
          <tbody>
            {batch.transactions.map((t) => (
              <tr key={t.reference}>
                <td className="ref">{t.reference}</td>
                <td>{t.category}</td>
                <td>{formatDate(t.created_at)}</td>
                <td className="num">{formatMoney(t.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export default function MerchantSettlements() {
  const { data, error, loading, reload } = useApi("/merchant/settlements", { poll: 10000 });

  if (loading && !data) return <Spinner />;
  if (!data) return <ErrorBox error={error} onRetry={reload} />;

  const batchedTotal = data.batches.reduce((sum, b) => sum + Number(b.total_amount), 0);

  return (
    <>
      <PageHeader title="Settlements" subtitle="Simulated payouts. No bank transfer is made.">
        <LiveDot seconds={10} />
      </PageHeader>

      <div className="stats">
        <Stat label="Payable balance" value={formatMoney(data.total_payable)} icon={Landmark} tone="teal" />
        <Stat
          label="Awaiting settlement"
          value={formatMoney(data.awaiting_settlement)}
          hint="Posted but not batched yet"
          icon={Hourglass}
          tone="amber"
        />
        <Stat
          label="In batches"
          value={formatMoney(batchedTotal)}
          hint={`${data.batches.length} batch${data.batches.length === 1 ? "" : "es"}`}
          icon={ArrowLeftRight}
          tone="purple"
        />
      </div>

      <Card title="Settlement history">
        {data.batches.length ? (
          data.batches.map((b) => <BatchCard key={b.id} batch={b} />)
        ) : (
          <Empty title="No settlements yet" icon={ArrowLeftRight}>
            Operations batches your posted payments for settlement.
          </Empty>
        )}
      </Card>
    </>
  );
}

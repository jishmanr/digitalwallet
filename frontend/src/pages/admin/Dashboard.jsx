import { Link } from "react-router-dom";
import { Banknote, CheckCircle2, Clock, Landmark, ReceiptText, Store, Users, XCircle } from "lucide-react";
import { formatDate, formatMoney } from "../../api";
import {
  Badge,
  BarList,
  Card,
  Donut,
  ErrorBox,
  LiveDot,
  PageHeader,
  Spinner,
  Stat,
} from "../../components/ui";
import { useApi } from "../../hooks";

function postedVolumeFor(byCategory, category) {
  return byCategory
    .filter((row) => row.category === category && row.status === "LEDGER_POSTED")
    .reduce((sum, row) => sum + row.amount, 0);
}

export default function AdminDashboard() {
  const { data, error, loading, reload } = useApi("/admin/dashboard", { poll: 10000 });

  if (loading && !data) return <Spinner />;
  if (!data) return <ErrorBox error={error} onRetry={reload} />;

  const { totals, settlement, ledger, last_reconciliation: lastRun } = data;
  const money = (v) => formatMoney(v);

  return (
    <>
      <PageHeader title="Operations overview" subtitle="Payments, ledger and settlements at a glance.">
        <LiveDot seconds={10} />
        <Link className="btn primary" to="/admin/transactions?status=PROVIDER_PENDING">
          <Clock size={16} /> Review pending ({totals.pending})
        </Link>
      </PageHeader>

      <ErrorBox error={error} />

      <div className="stats">
        <Stat
          label="Payment volume"
          value={money(totals.payment_volume)}
          hint="Posted payments"
          icon={Banknote}
          tone="indigo"
        />
        <Stat
          label="Merchant payable"
          value={money(totals.merchant_payable)}
          hint={`Wallet float ${money(totals.wallet_float)}`}
          icon={Landmark}
          tone="teal"
        />
        <Stat label="Customers" value={totals.customers} icon={Users} tone="blue" />
        <Stat label="Merchants" value={totals.merchants} icon={Store} tone="purple" />
        <Stat label="Transactions" value={totals.transactions} icon={ReceiptText} tone="slate" />
        <Stat label="Successful" value={totals.successful} icon={CheckCircle2} tone="green" />
        <Stat
          label="Pending"
          value={totals.pending}
          hint={money(totals.pending_volume)}
          icon={Clock}
          tone="amber"
        />
        <Stat label="Failed" value={totals.failed} icon={XCircle} tone="red" />
      </div>

      <div className="grid-3">
        <Card title="Transactions by status">
          <Donut
            centerLabel="payments"
            slices={[
              { label: "Posted", value: totals.successful, tone: "good" },
              { label: "Pending", value: totals.pending, tone: "warn" },
              { label: "Failed", value: totals.failed, tone: "bad" },
            ]}
          />
        </Card>
        <Card title="Posted volume by category">
          <BarList
            rows={["Food", "Water"].map((c) => ({ label: c, value: postedVolumeFor(data.by_category, c) }))}
            format={money}
          />
        </Card>
        <Card title="Payable by merchant">
          <BarList
            rows={data.merchant_payables.map((m) => ({ label: m.name, value: m.payable }))}
            format={money}
          />
        </Card>
      </div>

      <div className="grid-2">
        <Card
          title="Settlement"
          action={
            <Link className="link" to="/admin/settlements">
              Manage
            </Link>
          }
        >
          <dl className="kv">
            <div>
              <dt>Batches created</dt>
              <dd>{settlement.batches}</dd>
            </div>
            <div>
              <dt>Settled (simulated)</dt>
              <dd className="strong">{money(settlement.settled_amount)}</dd>
            </div>
            <div>
              <dt>Waiting to be batched</dt>
              <dd>
                {money(settlement.awaiting_settlement)}{" "}
                <span className="muted">· {settlement.awaiting_count} payments</span>
              </dd>
            </div>
          </dl>
        </Card>

        <Card
          title="Ledger health"
          action={
            <Link className="link" to="/admin/reconciliation">
              Reconcile
            </Link>
          }
        >
          <dl className="kv">
            <div>
              <dt>Ledger</dt>
              <dd>
                <Badge status={ledger.status} />
              </dd>
            </div>
            <div>
              <dt>Debits / credits</dt>
              <dd>
                {money(ledger.total_debit)} / {money(ledger.total_credit)}
              </dd>
            </div>
            <div>
              <dt>Last reconciliation</dt>
              <dd>
                {lastRun ? (
                  <>
                    <Badge status={lastRun.status} />{" "}
                    <span className="muted small">{formatDate(lastRun.at)}</span>
                  </>
                ) : (
                  <span className="muted">Not run yet</span>
                )}
              </dd>
            </div>
          </dl>
        </Card>
      </div>

      {data.daily_volume.length > 0 && (
        <Card title="Daily posted volume">
          <BarList rows={data.daily_volume.map((d) => ({ label: d.date, value: d.amount }))} format={money} />
        </Card>
      )}
    </>
  );
}

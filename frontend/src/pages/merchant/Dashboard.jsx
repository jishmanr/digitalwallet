import { Link } from "react-router-dom";
import { ArrowDownLeft, CheckCircle2, Clock, Hourglass, Landmark, XCircle } from "lucide-react";
import { formatMoney } from "../../api";
import { Badge, BarList, Card, ErrorBox, LiveDot, PageHeader, Spinner, Stat } from "../../components/ui";
import { useApi } from "../../hooks";
import TxnTable from "../TxnTable";

export default function MerchantDashboard() {
  const { data, error, loading, reload } = useApi("/merchant/dashboard", { poll: 5000 });

  if (loading && !data) return <Spinner />;
  if (!data) return <ErrorBox error={error} onRetry={reload} />;

  const { merchant, stats } = data;

  return (
    <>
      <PageHeader title={merchant.name} subtitle={`${merchant.code} · ${merchant.location ?? ""}`}>
        <LiveDot seconds={5} />
        <span className="pos">
          POS <Badge status={merchant.pos_status} />
        </span>
      </PageHeader>

      <ErrorBox error={error} />

      <div className="stats">
        <Stat
          label="Payable balance"
          value={formatMoney(stats.total_payable)}
          hint="Only counts posted payments"
          icon={Landmark}
          tone="teal"
        />
        <Stat
          label="Awaiting settlement"
          value={formatMoney(stats.awaiting_settlement)}
          hint={`${formatMoney(stats.settled_simulated)} already batched`}
          icon={Hourglass}
          tone="purple"
        />
        <Stat label="Incoming payments" value={stats.total_incoming} icon={ArrowDownLeft} tone="blue" />
        <Stat label="Successful" value={stats.successful} icon={CheckCircle2} tone="green" />
        <Stat
          label="Pending"
          value={stats.pending}
          hint={`${formatMoney(stats.pending_amount)} not payable yet`}
          icon={Clock}
          tone="amber"
        />
        <Stat label="Failed" value={stats.failed} icon={XCircle} tone="red" />
      </div>

      <div className="grid-2">
        <Card title="Posted sales by category">
          <BarList
            rows={data.categories.map((c) => ({
              label: `${c.category} · ${c.count}`,
              value: Number(c.amount),
            }))}
            format={(v) => formatMoney(v)}
          />
        </Card>

        <Card title="How your balance moves">
          <ul className="explain">
            <li>
              <Badge status="PROVIDER_PENDING" />
              <span>Doesn't change your payable balance yet.</span>
            </li>
            <li>
              <Badge status="LEDGER_POSTED" />
              <span>Added to your payable balance.</span>
            </li>
            <li>
              <Badge status="FAILED" />
              <span>Never added.</span>
            </li>
            <li>
              <Badge status="SETTLEMENT_SIMULATED_ONLY" />
              <span>Included in a settlement batch.</span>
            </li>
          </ul>
        </Card>
      </div>

      <Card
        flush
        title="Recent payments"
        action={
          <Link className="link" to="/merchant/payments">
            See all
          </Link>
        }
      >
        <TxnTable
          rows={data.recent_transactions}
          show={["customer"]}
          settlement
          emptyText="Payments from customers will show up here."
        />
      </Card>
    </>
  );
}

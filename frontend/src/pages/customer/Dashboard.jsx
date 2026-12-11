import { Link } from "react-router-dom";
import { CheckCircle2, Clock, ReceiptText, Send, Wallet, XCircle } from "lucide-react";
import { formatDate, formatMoney } from "../../api";
import { Card, ErrorBox, LiveDot, PageHeader, Spinner, Stat } from "../../components/ui";
import { useApi } from "../../hooks";
import TxnTable from "../TxnTable";

export default function CustomerDashboard() {
  const { data, error, loading, reload } = useApi("/customer/dashboard", { poll: 5000 });

  if (loading && !data) return <Spinner />;
  if (!data) return <ErrorBox error={error} onRetry={reload} />;

  const { customer, wallet, stats } = data;
  const firstName = customer.name.split(" ")[0];

  return (
    <>
      <PageHeader
        title={`Good to see you, ${firstName}`}
        subtitle="Here's what's happening with your wallet."
      >
        <LiveDot seconds={5} />
        <Link className="btn primary" to="/customer/pay">
          <Send size={16} /> Send payment
        </Link>
      </PageHeader>

      <ErrorBox error={error} />

      <div className="wallet-card">
        <div className="wallet-main">
          <div className="wallet-label">
            <Wallet size={16} /> Available balance
          </div>
          <div className="wallet-balance">{formatMoney(wallet.available_balance, wallet.currency)}</div>
          <div className="wallet-sub">
            Ledger balance {formatMoney(wallet.balance)}
            {Number(wallet.pending_hold) > 0 && <> · {formatMoney(wallet.pending_hold)} on hold</>}
          </div>
        </div>
        <dl className="wallet-meta">
          <div>
            <dt>Wallet ID</dt>
            <dd>{wallet.wallet_number}</dd>
          </div>
          <div>
            <dt>Mobile</dt>
            <dd>{customer.mobile}</dd>
          </div>
          <div>
            <dt>Account holder</dt>
            <dd>{customer.name}</dd>
          </div>
          <div>
            <dt>Member since</dt>
            <dd>{formatDate(customer.member_since)}</dd>
          </div>
        </dl>
      </div>

      <div className="stats">
        <Stat label="Transactions" value={stats.total_transactions} icon={ReceiptText} tone="blue" />
        <Stat
          label="Successful"
          value={stats.successful}
          hint={`${formatMoney(stats.total_spent)} spent`}
          icon={CheckCircle2}
          tone="green"
        />
        <Stat
          label="Pending"
          value={stats.pending}
          hint="Waiting on the provider"
          icon={Clock}
          tone="amber"
        />
        <Stat label="Failed" value={stats.failed} icon={XCircle} tone="red" />
      </div>

      <Card
        flush
        title="Recent activity"
        action={
          <Link to="/customer/transactions" className="link">
            See all
          </Link>
        }
      >
        <TxnTable
          rows={data.recent_transactions}
          show={["merchant"]}
          emptyText="Your payments will show up here."
        />
      </Card>
    </>
  );
}

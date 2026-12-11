import { formatDate, formatMoney } from "../../api";
import { Avatar, Badge, Card, ErrorBox, PageHeader, Spinner } from "../../components/ui";
import { useApi } from "../../hooks";

function Person({ name, detail }) {
  return (
    <div className="party">
      <Avatar name={name} size={32} />
      <div>
        <div className="party-name">{name}</div>
        <div className="muted small">{detail}</div>
      </div>
    </div>
  );
}

function CustomersTable({ customers }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Customer</th>
            <th>Wallet</th>
            <th className="num">Balance</th>
            <th className="num">On hold</th>
            <th className="num">Payments</th>
            <th className="num">Spent</th>
            <th>Last login</th>
          </tr>
        </thead>
        <tbody>
          {customers.map((c) => (
            <tr key={c.mobile}>
              <td data-label="Customer">
                <Person name={c.name} detail={c.mobile} />
              </td>
              <td data-label="Wallet">
                <div className="ref">{c.wallet_number}</div>
                <Badge status={c.status} />
              </td>
              <td data-label="Balance" className="num amount">
                {formatMoney(c.balance)}
              </td>
              <td data-label="On hold" className="num">
                {formatMoney(c.pending_hold)}
              </td>
              <td data-label="Payments" className="num">
                {c.successful_payments}
              </td>
              <td data-label="Spent" className="num">
                {formatMoney(c.total_spent)}
              </td>
              <td data-label="Last login" className="small">
                {formatDate(c.last_login_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MerchantsTable({ merchants }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Merchant</th>
            <th>POS</th>
            <th className="num">Payable</th>
            <th className="num">Awaiting settlement</th>
            <th className="num">Payments</th>
            <th>Last login</th>
          </tr>
        </thead>
        <tbody>
          {merchants.map((m) => (
            <tr key={m.code}>
              <td data-label="Merchant">
                <Person name={m.name} detail={`${m.code} · ${m.location}`} />
              </td>
              <td data-label="POS">
                <Badge status={m.pos_status} />
              </td>
              <td data-label="Payable" className="num amount">
                {formatMoney(m.payable_balance)}
              </td>
              <td data-label="Awaiting settlement" className="num">
                {formatMoney(m.awaiting_settlement)}
              </td>
              <td data-label="Payments" className="num">
                {m.successful_payments}
              </td>
              <td data-label="Last login" className="small">
                {formatDate(m.last_login_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Users() {
  const customers = useApi("/admin/customers", { poll: 15000 });
  const merchants = useApi("/admin/merchants", { poll: 15000 });

  return (
    <>
      <PageHeader title="Customers & merchants" subtitle="Wallet balances and merchant payables." />

      <Card flush title="Customers">
        <ErrorBox error={customers.error} />
        {customers.data ? <CustomersTable customers={customers.data} /> : <Spinner />}
      </Card>

      <Card flush title="Merchants">
        <ErrorBox error={merchants.error} />
        {merchants.data ? <MerchantsTable merchants={merchants.data} /> : <Spinner />}
      </Card>
    </>
  );
}

import { useState } from "react";
import { ArrowDownRight, ArrowUpRight, BookOpen, Scale, Search } from "lucide-react";
import { formatDate, formatMoney } from "../../api";
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, Stat } from "../../components/ui";
import { useApi, useDebounced } from "../../hooks";

const ACCOUNT_LABELS = {
  CUSTOMER_WALLET: "Customer wallet",
  MERCHANT_PAYABLE: "Merchant payable",
  SYSTEM: "System",
};

export default function Ledger() {
  const [search, setSearch] = useState("");
  const [accountType, setAccountType] = useState("");
  const query = useDebounced(search);

  const { data, error, loading, reload } = useApi("/admin/ledger", {
    params: { q: query, account_type: accountType },
    poll: 10000,
  });

  const balanced = data?.status === "BALANCED";

  return (
    <>
      <PageHeader title="Ledger" subtitle="Double-entry: every posting has a matching debit and credit." />

      <ErrorBox error={error} onRetry={reload} />

      {data && (
        <div className="stats">
          <Stat
            label="Status"
            value={<Badge status={data.status} />}
            icon={Scale}
            tone={balanced ? "green" : "red"}
          />
          <Stat label="Total debits" value={formatMoney(data.total_debit)} icon={ArrowUpRight} tone="blue" />
          <Stat
            label="Total credits"
            value={formatMoney(data.total_credit)}
            icon={ArrowDownRight}
            tone="teal"
          />
          <Stat
            label="Difference"
            value={formatMoney(data.difference)}
            hint={`${data.entry_count} entries`}
            icon={BookOpen}
            tone="slate"
          />
        </div>
      )}

      {data?.unbalanced_journals.length > 0 && (
        <div className="alert error">
          Unbalanced journals:{" "}
          {data.unbalanced_journals
            .map((j) => `${j.journal_ref} (DR ${j.debit} / CR ${j.credit})`)
            .join(", ")}
        </div>
      )}

      <div className="filters">
        <label className="search">
          <Search size={16} />
          <input
            type="search"
            placeholder="Search entry, reference, account or description"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <select
          value={accountType}
          onChange={(e) => setAccountType(e.target.value)}
          aria-label="Account type"
        >
          <option value="">All accounts</option>
          <option value="CUSTOMER_WALLET">Customer wallets</option>
          <option value="MERCHANT_PAYABLE">Merchant payables</option>
          <option value="SYSTEM">System</option>
        </select>
      </div>

      <Card flush>
        {loading && !data ? (
          <Spinner />
        ) : !data?.entries.length ? (
          <Empty title="No ledger entries" icon={BookOpen} />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Entry</th>
                  <th>Reference</th>
                  <th>Account</th>
                  <th className="num">Debit</th>
                  <th className="num">Credit</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {data.entries.map((entry) => (
                  <tr key={entry.id}>
                    <td data-label="Entry">
                      <div className="ref">{entry.entry_ref}</div>
                      <div className="muted small">{formatDate(entry.created_at)}</div>
                    </td>
                    <td data-label="Reference" className="ref">
                      {entry.transaction_reference}
                    </td>
                    <td data-label="Account">
                      <div className="strong small">
                        {ACCOUNT_LABELS[entry.account_type] ?? entry.account_type}
                      </div>
                      <div className="ref muted">{entry.account_code.split(":")[1]}</div>
                    </td>
                    <td data-label="Debit" className="num">
                      {entry.debit_minor ? <span className="debit">{formatMoney(entry.debit)}</span> : "—"}
                    </td>
                    <td data-label="Credit" className="num">
                      {entry.credit_minor ? <span className="credit">{formatMoney(entry.credit)}</span> : "—"}
                    </td>
                    <td data-label="Description" className="small muted">
                      {entry.description}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}

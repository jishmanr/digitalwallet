import { Search } from "lucide-react";
import { formatDate, formatMoney } from "../api";
import CategoryChip from "../components/CategoryChip";
import { Avatar, Badge, Empty } from "../components/ui";

const STATUS_TABS = [
  { value: "", label: "All" },
  { value: "PROVIDER_PENDING", label: "Pending" },
  { value: "LEDGER_POSTED", label: "Posted" },
  { value: "FAILED", label: "Failed" },
];

function Party({ name, detail }) {
  return (
    <div className="party">
      <Avatar name={name} size={30} />
      <div>
        <div className="party-name">{name}</div>
        <div className="muted small">{detail}</div>
      </div>
    </div>
  );
}

/**
 * Transaction table shared by all three portals.
 * `show` picks the counterparty columns, `actions` renders an extra cell per row.
 */
export default function TxnTable({ rows, show = [], settlement = false, actions, emptyText }) {
  if (!rows?.length) {
    return <Empty title="No transactions found">{emptyText}</Empty>;
  }

  return (
    <div className="table-wrap">
      <table className={`table ${show.length > 1 ? "dense" : ""}`}>
        <thead>
          <tr>
            <th>Transaction</th>
            {show.includes("customer") && <th>Customer</th>}
            {show.includes("merchant") && <th>Merchant</th>}
            <th>Category</th>
            <th className="num">Amount</th>
            <th>Status</th>
            {settlement && <th>Settlement</th>}
            {actions && <th className="actions-col">Actions</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((txn) => (
            <tr key={txn.id}>
              <td data-label="Transaction">
                <div className="ref">{txn.reference}</div>
                <div className="muted small">{formatDate(txn.created_at)}</div>
              </td>
              {show.includes("customer") && (
                <td data-label="Customer">
                  <Party name={txn.customer.name} detail={txn.customer.mobile} />
                </td>
              )}
              {show.includes("merchant") && (
                <td data-label="Merchant">
                  <Party name={txn.merchant.name} detail={txn.merchant.code} />
                </td>
              )}
              <td data-label="Category">
                <CategoryChip code={txn.category_code} name={txn.category} />
              </td>
              <td data-label="Amount" className="num amount">
                {formatMoney(txn.amount, txn.currency)}
              </td>
              <td data-label="Status">
                <Badge status={txn.status} />
                {txn.failure_reason && <div className="muted small reason">{txn.failure_reason}</div>}
              </td>
              {settlement && (
                <td data-label="Settlement">
                  <Badge status={txn.settlement_status} />
                  {txn.settlement_batch && <div className="ref small">{txn.settlement_batch}</div>}
                </td>
              )}
              {actions && (
                <td data-label="Actions" className="actions-col">
                  {actions(txn)}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Filters({
  search,
  onSearch,
  status,
  onStatus,
  category,
  onCategory,
  placeholder = "Search",
  children,
}) {
  return (
    <div className="filters">
      <label className="search">
        <Search size={16} />
        <input
          type="search"
          placeholder={placeholder}
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          aria-label="Search"
        />
      </label>

      {onStatus && (
        <div className="segmented" role="tablist" aria-label="Filter by status">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab.value}
              type="button"
              className={status === tab.value ? "on" : ""}
              onClick={() => onStatus(tab.value)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      )}

      {onCategory && (
        <select value={category} onChange={(e) => onCategory(e.target.value)} aria-label="Filter by category">
          <option value="">All categories</option>
          <option value="FOOD">Food</option>
          <option value="WATER">Water</option>
        </select>
      )}

      {children}
    </div>
  );
}

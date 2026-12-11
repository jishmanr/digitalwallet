import { useState } from "react";
import { Card, ErrorBox, LiveDot, PageHeader, Spinner } from "../../components/ui";
import { useApi, useDebounced } from "../../hooks";
import TxnTable, { Filters } from "../TxnTable";

export default function MerchantPayments() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [settlement, setSettlement] = useState("");
  const query = useDebounced(search);

  const { data, error, loading, reload } = useApi("/merchant/payments", {
    params: { q: query, status, category, settlement },
    poll: 5000,
  });

  return (
    <>
      <PageHeader title="Incoming payments" subtitle="Payments customers have made to you.">
        <LiveDot seconds={5} />
      </PageHeader>

      <Filters
        search={search}
        onSearch={setSearch}
        status={status}
        onStatus={setStatus}
        category={category}
        onCategory={setCategory}
        placeholder="Search by reference or customer"
      >
        <select
          value={settlement}
          onChange={(e) => setSettlement(e.target.value)}
          aria-label="Filter by settlement"
        >
          <option value="">Any settlement state</option>
          <option value="PENDING_SETTLEMENT">Awaiting settlement</option>
          <option value="SETTLEMENT_SIMULATED_ONLY">In a batch</option>
        </select>
      </Filters>

      <ErrorBox error={error} onRetry={reload} />

      <Card flush>
        {loading && !data ? <Spinner /> : <TxnTable rows={data} show={["customer"]} settlement />}
      </Card>
    </>
  );
}

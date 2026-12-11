import { useState } from "react";
import { Card, ErrorBox, LiveDot, PageHeader, Spinner } from "../../components/ui";
import { useApi, useDebounced } from "../../hooks";
import TxnTable, { Filters } from "../TxnTable";

export default function CustomerTransactions() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const query = useDebounced(search);

  const { data, error, loading, reload } = useApi("/customer/transactions", {
    params: { q: query, status, category },
    poll: 5000,
  });

  return (
    <>
      <PageHeader title="Transactions" subtitle="Every payment you've made and where it stands.">
        <LiveDot seconds={5} />
      </PageHeader>

      <Filters
        search={search}
        onSearch={setSearch}
        status={status}
        onStatus={setStatus}
        category={category}
        onCategory={setCategory}
        placeholder="Search by reference or merchant"
      />

      <ErrorBox error={error} onRetry={reload} />

      <Card flush>{loading && !data ? <Spinner /> : <TxnTable rows={data} show={["merchant"]} />}</Card>
    </>
  );
}

import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Clock, Droplets, Send, UtensilsCrossed } from "lucide-react";
import { api, formatMoney } from "../../api";
import { Badge, Confirm, ErrorBox, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useApi } from "../../hooks";

const MAX_AMOUNT = 1_000_000;
const CATEGORY_ICONS = { FOOD: UtensilsCrossed, WATER: Droplets };
const EMPTY_FORM = { merchant_code: "", category_code: "", amount: "", note: "" };

// A fresh key per payment attempt, so a double click or a retry never charges twice.
const newIdempotencyKey = () =>
  crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;

function checkAmount(input, available) {
  const value = input.trim();
  if (!value) return "Enter an amount.";

  const number = Number(value);
  if (!Number.isNaN(number) && number <= 0) return "Amount must be greater than zero.";
  if (!/^\d+(\.\d{1,2})?$/.test(value)) return "Use a number with up to 2 decimals, like 100 or 25.50.";
  if (number > MAX_AMOUNT) return "The most you can send in one payment is 1,000,000.00 LRD.";
  if (available != null && number > Number(available)) {
    return `That's more than your available balance (${formatMoney(available)}).`;
  }
  return "";
}

export default function Pay() {
  const showToast = useToast();
  const merchants = useApi("/customer/merchants");
  const categories = useApi("/customer/categories");
  const dashboard = useApi("/customer/dashboard");

  const [form, setForm] = useState(EMPTY_FORM);
  const [submitted, setSubmitted] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [sending, setSending] = useState(false);
  const [serverError, setServerError] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey);

  const available = dashboard.data?.wallet.available_balance;
  const merchant = merchants.data?.find((m) => m.code === form.merchant_code);
  const category = categories.data?.find((c) => c.code === form.category_code);

  const errors = useMemo(
    () => ({
      merchant_code: form.merchant_code ? "" : "Choose who you're paying.",
      category_code: form.category_code ? "" : "Pick Food or Water.",
      amount: checkAmount(form.amount, available),
    }),
    [form, available],
  );
  const isValid = Object.values(errors).every((msg) => !msg);

  const update = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));
  const fieldError = (field) =>
    submitted && errors[field] ? <div className="field-error">{errors[field]}</div> : null;

  function openReview(e) {
    e.preventDefault();
    setSubmitted(true);
    setServerError("");
    if (isValid) setReviewing(true);
  }

  async function sendPayment() {
    setSending(true);
    try {
      const res = await api("/customer/payments", {
        method: "POST",
        body: { ...form, amount: form.amount.trim() },
        headers: { "Idempotency-Key": idempotencyKey },
      });
      setReceipt(res.transaction);
      showToast(res.duplicate ? "Already sent. Showing your original payment." : "Payment sent");
      dashboard.reload();
    } catch (err) {
      setServerError(err.message);
    } finally {
      setSending(false);
      setReviewing(false);
    }
  }

  function startOver() {
    setForm(EMPTY_FORM);
    setSubmitted(false);
    setReceipt(null);
    setIdempotencyKey(newIdempotencyKey());
  }

  if (merchants.loading || categories.loading) return <Spinner />;

  if (receipt) {
    return (
      <div className="narrow">
        <div className="card receipt">
          <div className="receipt-icon">
            <Clock size={28} />
          </div>
          <h1>Payment on its way</h1>
          <p className="muted">
            We've sent it to the provider. It counts as paid once Operations confirms the result.
          </p>
          <div className="receipt-amount">{formatMoney(receipt.amount)}</div>
          <dl className="kv">
            <div>
              <dt>To</dt>
              <dd>{receipt.merchant.name}</dd>
            </div>
            <div>
              <dt>Category</dt>
              <dd>{receipt.category}</dd>
            </div>
            <div>
              <dt>Reference</dt>
              <dd className="ref">{receipt.reference}</dd>
            </div>
            <div>
              <dt>Method</dt>
              <dd>{receipt.payment_method}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>
                <Badge status={receipt.status} raw />
              </dd>
            </div>
          </dl>
          <div className="row gap center">
            <button className="btn primary" onClick={startOver}>
              Send another
            </button>
            <Link className="btn ghost" to="/customer/transactions">
              Track it
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="narrow">
      <PageHeader
        title="Send a payment"
        subtitle={available != null ? `You have ${formatMoney(available)} available.` : null}
      />

      <ErrorBox error={merchants.error || categories.error} />

      <form className="card form" onSubmit={openReview} noValidate>
        <label className="field">
          <span>Merchant</span>
          <select
            value={form.merchant_code}
            onChange={update("merchant_code")}
            aria-invalid={Boolean(submitted && errors.merchant_code)}
          >
            <option value="">Choose a merchant</option>
            {merchants.data?.map((m) => (
              <option key={m.code} value={m.code} disabled={m.pos_status !== "ONLINE"}>
                {m.name} · {m.code}
                {m.pos_status !== "ONLINE" ? " (offline)" : ""}
              </option>
            ))}
          </select>
          {fieldError("merchant_code")}
        </label>

        <fieldset className="field">
          <legend>What's it for?</legend>
          <div className="choice-row">
            {categories.data?.map((c) => {
              const Icon = CATEGORY_ICONS[c.code] ?? UtensilsCrossed;
              return (
                <label
                  key={c.code}
                  className={`choice ${c.code.toLowerCase()} ${form.category_code === c.code ? "on" : ""}`}
                >
                  <input
                    type="radio"
                    name="category"
                    value={c.code}
                    checked={form.category_code === c.code}
                    onChange={update("category_code")}
                  />
                  <span className="choice-icon">
                    <Icon size={20} />
                  </span>
                  {c.name}
                </label>
              );
            })}
          </div>
          {fieldError("category_code")}
        </fieldset>

        <label className="field">
          <span>Amount</span>
          <div className="amount-input">
            <input
              inputMode="decimal"
              placeholder="0.00"
              value={form.amount}
              onChange={update("amount")}
              aria-invalid={Boolean(submitted && errors.amount)}
            />
            <span>LRD</span>
          </div>
          {fieldError("amount")}
        </label>

        <label className="field">
          <span>
            Note <em className="muted">(optional)</em>
          </span>
          <input
            maxLength={200}
            value={form.note}
            onChange={update("note")}
            placeholder="e.g. Rice and vegetables"
          />
        </label>

        {serverError && (
          <div className="alert error" role="alert">
            {serverError}
          </div>
        )}

        <button className="btn primary block lg">
          <Send size={18} /> Review payment
        </button>
        <p className="muted small center">Paid with a simulated payment method.</p>
      </form>

      <Confirm
        open={reviewing}
        title="Confirm payment"
        confirmLabel={`Pay ${formatMoney(form.amount || 0)}`}
        busy={sending}
        onConfirm={sendPayment}
        onCancel={() => setReviewing(false)}
      >
        <div className="confirm-amount">{formatMoney(form.amount || 0)}</div>
        <dl className="kv">
          <div>
            <dt>To</dt>
            <dd>{merchant?.name}</dd>
          </div>
          <div>
            <dt>Category</dt>
            <dd>{category?.name}</dd>
          </div>
          <div>
            <dt>Method</dt>
            <dd>Simulated payment</dd>
          </div>
        </dl>
        <p className="muted small">
          Your wallet is only debited once the provider confirms. Until then the payment shows as pending.
        </p>
      </Confirm>
    </div>
  );
}

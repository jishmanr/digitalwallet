import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Loader2, ShieldCheck, Store, User, Wallet } from "lucide-react";
import { useAuth } from "../auth";

const PORTALS = {
  customer: {
    label: "Customer",
    icon: User,
    idLabel: "Mobile number",
    idPlaceholder: "+231 77 000 0001",
    secretLabel: "PIN",
    demo: ["+231770000001", "1234"],
  },
  merchant: {
    label: "Merchant",
    icon: Store,
    idLabel: "Merchant ID",
    idPlaceholder: "mer_demo_001",
    secretLabel: "PIN",
    demo: ["mer_demo_001", "1234"],
  },
  admin: {
    label: "Operations",
    icon: ShieldCheck,
    idLabel: "Username",
    idPlaceholder: "admin",
    secretLabel: "Password",
    demo: ["admin", "admin123"],
  },
};

const STEPS = [
  "Customer pays a merchant for food or water",
  "Payment waits as provider pending",
  "Operations confirms success or failure",
  "Posted payments are batched for settlement",
  "Ledger and settlements are reconciled",
];

export default function Login() {
  const { login, expired } = useAuth();
  const navigate = useNavigate();

  const [role, setRole] = useState("customer");
  const [identifier, setIdentifier] = useState("");
  const [secret, setSecret] = useState("");
  const [error, setError] = useState(expired ? "Your session expired. Please sign in again." : "");
  const [submitting, setSubmitting] = useState(false);

  const portal = PORTALS[role];

  function switchPortal(next) {
    setRole(next);
    setIdentifier("");
    setSecret("");
    setError("");
  }

  function fillDemoAccount() {
    setIdentifier(portal.demo[0]);
    setSecret(portal.demo[1]);
    setError("");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!identifier.trim() || !secret) {
      setError(`Please enter your ${portal.idLabel.toLowerCase()} and ${portal.secretLabel}.`);
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const user = await login(role, identifier.trim(), secret);
      navigate(user.landing, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="login-brand">
          <span className="logo">
            <Wallet size={20} />
          </span>
          WalletSim
        </div>

        <div className="hero-copy">
          <h1>Payments, ledger and settlement in one place.</h1>
          <p>
            A sandbox that follows a payment from the customer's wallet through the ledger to merchant
            settlement. Nothing here touches real money.
          </p>
        </div>

        <ol className="steps">
          {STEPS.map((step, i) => (
            <li key={step}>
              <span>{i + 1}</span>
              {step}
            </li>
          ))}
        </ol>

        <div className="hero-card" aria-hidden>
          <div className="hero-card-top">
            <span>Wallet balance</span>
            <Wallet size={18} />
          </div>
          <div className="hero-card-amount">50,000.00 LRD</div>
          <div className="hero-card-foot">
            <span>WAL-231770000001</span>
            <span>Demo Customer</span>
          </div>
        </div>
      </section>

      <section className="login-panel">
        <form className="login-card" onSubmit={handleSubmit} noValidate>
          <h2>Welcome back</h2>
          <p className="muted">Choose your portal and sign in.</p>

          <div className="portal-picker" role="tablist" aria-label="Portal">
            {Object.entries(PORTALS).map(([key, { label, icon: Icon }]) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={role === key}
                className={role === key ? "on" : ""}
                onClick={() => switchPortal(key)}
              >
                <Icon size={18} />
                {label}
              </button>
            ))}
          </div>

          <label className="field">
            <span>{portal.idLabel}</span>
            <input
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              placeholder={portal.idPlaceholder}
              autoComplete="username"
              autoFocus
            />
          </label>

          <label className="field">
            <span>{portal.secretLabel}</span>
            <input
              type="password"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
              placeholder="••••"
              autoComplete="current-password"
              inputMode={role === "admin" ? undefined : "numeric"}
            />
          </label>

          {error && (
            <div className="alert error" role="alert">
              {error}
            </div>
          )}

          <button className="btn primary block lg" disabled={submitting}>
            {submitting ? (
              <>
                <Loader2 className="spin" size={18} /> Signing in…
              </>
            ) : (
              <>
                Sign in <ArrowRight size={18} />
              </>
            )}
          </button>

          <div className="demo-hint">
            <span>
              Demo account: <code>{portal.demo[0]}</code> / <code>{portal.demo[1]}</code>
            </span>
            <button type="button" className="link" onClick={fillDemoAccount}>
              Fill in
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

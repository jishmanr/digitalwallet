# Digital Wallet & Settlement Simulator

A role-based, multi-portal full-stack app that simulates how **customers** pay **merchants** from a digital wallet, and how an **operations admin** processes provider results, posts a **double-entry ledger**, creates **settlement batches** and runs **reconciliation**.

> Demonstration only: no real money, banks or payment gateways are involved. Every payment and settlement is simulated.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19 + Vite, React Router 7, lucide-react icons, Inter font, hand-written CSS (responsive) |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic 2 |
| Database | PostgreSQL (psycopg 3) |
| API | REST (JSON); OpenAPI docs at `/api/docs` |
| Auth | Role-based JWT (HS256), bcrypt-hashed PINs/passwords |
| Hosting | Vercel (static React build + FastAPI as a Python serverless function) + managed Postgres (e.g. Neon) |

## Demo login credentials

| Role | Identifier | PIN / Password | Landing page |
|---|---|---|---|
| Customer | `+231770000001` | `1234` | `/customer/dashboard` |
| Merchant | `mer_demo_001` (Market Stall) | `1234` | `/merchant/dashboard` |
| Admin | `admin` | `admin123` | `/admin/dashboard` |

Extra seed accounts: customer `+231770000002` / `1234`, merchant `mer_demo_002` (Clean Water Depot) / `1234`.
Each demo customer starts with an opening wallet balance (50,000.00 LRD and 25,000.00 LRD), posted through the ledger as a simulated top-up.

## Project structure

```
api/index.py              Vercel serverless entrypoint (imports the FastAPI app)
backend/
  app/main.py             FastAPI app, error handlers, lazy DB init
  app/models.py           SQLAlchemy models (PostgreSQL schema)
  app/services.py         Business logic: payments, callback simulation, ledger, settlement, reconciliation
  app/routers/            auth, customer, merchant, admin REST endpoints
  app/security.py         bcrypt hashing, JWT, role guards
  app/seed.py             Creates tables + demo data (idempotent)
  db/schema.sql           Plain-SQL schema (generated from the models)
  tests/                  pytest end-to-end API tests (the 17 assignment scenarios + edge cases)
frontend/
  src/pages/              Login, customer/*, merchant/*, admin/*
  src/components/         Layout/sidebar, badges, stat cards, dialogs, toasts, bar charts
vercel.json               Build + routing config for a single Vercel project
```

## Local setup

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 14+

### 1. Database
```bash
createdb wallet_sim
```
(or `psql -c "CREATE DATABASE wallet_sim;"`)

### 2. Environment configuration
Copy `.env.example` and export the variables (or set them in your shell):

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Postgres URL (`postgres://`, `postgresql://` or `postgresql+psycopg://`) | `postgresql+psycopg://postgres:postgres@localhost:5432/wallet_sim` |
| `JWT_SECRET` | Secret used to sign session tokens. **Set a long random value in production.** | dev value |
| `JWT_EXPIRE_MINUTES` | Session lifetime | `480` |
| `CORS_ORIGINS` | Comma-separated allowed origins (only if frontend is on another domain) | `http://localhost:5173` |
| `AUTO_SEED` | Create tables and demo users on first request | `true` |
| `VITE_API_URL` | Frontend → API base URL. Leave empty when served from the same domain | empty |

### 3. Backend
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/wallet_sim
python -m app.seed                 # create tables + demo users (also happens automatically on first request)
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/api/docs

Alternatively create the schema from plain SQL: `psql wallet_sim -f backend/db/schema.sql`, then `python -m app.seed` to insert the demo data.

### 4. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Vite proxies `/api` to `http://localhost:8000`.

### 5. Tests
```bash
createdb wallet_test
cd backend
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/wallet_test python -m pytest -q
```

## Deploying to Vercel (frontend + FastAPI + Postgres)

One Vercel project serves both the React build and the FastAPI API (`/api/*` is routed to `api/index.py`), so there is no CORS configuration.

1. **Create a Postgres database**: Vercel dashboard → *Storage* → *Create* → **Neon (Postgres)**, or create one at neon.tech. Copy the connection string.
2. **Import the GitHub repo** in Vercel (*Add New → Project*). Keep the root directory as the repo root; `vercel.json` provides the build settings.
3. **Environment variables** (Project → Settings → Environment Variables):
   - `DATABASE_URL` = your Postgres connection string (if you connected Neon through Vercel Storage, `DATABASE_URL`/`POSTGRES_URL` is added for you)
   - `JWT_SECRET` = a long random string (`python -c "import secrets;print(secrets.token_urlsafe(48))"`)
4. **Deploy**. On the first API request the tables and demo users are created automatically.
5. Visit `https://<your-app>.vercel.app` and sign in with the demo credentials.

CLI alternative:
```bash
npm i -g vercel
vercel link
vercel env add DATABASE_URL
vercel env add JWT_SECRET
vercel --prod
```

## Payment workflow

1. **Customer payment**: the customer selects a merchant, enters an amount and selects **Food** or **Water**.
2. **Pending**: a transaction is created as `PROVIDER_PENDING`. The wallet is **not** debited yet; the amount is held against the *available* balance so pending payments cannot overspend.
3. **Admin processing**: the admin simulates the provider callback.
   - **SUCCESS** → `LEDGER_POSTED`: wallet debited, merchant payable credited, two balanced ledger entries (DR `CUSTOMER_WALLET:<wallet>` / CR `MERCHANT_PAYABLE:<merchant>`), settlement status `PENDING_SETTLEMENT`.
   - **FAILED** → `FAILED`: no debit, no payable credit, no ledger posting.
4. **Settlement**: the admin batches all `LEDGER_POSTED` payments that are not yet in a batch (one batch per merchant). Each gets a unique reference `STL-YYYYMMDD-XXXXXXXX` and status `SETTLEMENT_SIMULATED_ONLY`.
5. **Reconciliation** compares successful transactions with their ledger entries, debit vs credit totals, wallet/payable balances vs ledger positions, and settlement batches vs their items, then reports `MATCHED` / `BALANCED` / `SIMULATED_ONLY`, or `MISMATCH` / `UNBALANCED` with a list of specific issues.

## Implementation details

**Money handling**
- All amounts are stored as `BIGINT` **minor units** (1 LRD = 100). No floating point is used in calculations.
- Input is parsed with `Decimal`. Empty, zero, negative, non-numeric, `NaN`/`Infinity`, more than 2 decimals, and amounts above 1,000,000 are rejected. Validation runs in the browser and again in the API.

**Data integrity and concurrency**
- Financial operations run in one DB transaction with row locks (`SELECT … FOR UPDATE`) on the wallet, transaction and merchant rows.
- **No double processing**: the callback locks the transaction and only accepts `PROVIDER_PENDING`; a repeat attempt returns `409 Conflict`. The unique constraint `(transaction_id, account_code, entry_side)` on ledger entries is a second guard.
- **No duplicate payments**: the frontend sends an `Idempotency-Key` per payment attempt. `UNIQUE(customer_id, idempotency_key)` means a double-click or retry returns the original payment.
- **No double settlement**: eligible rows are locked while a batch is created, and `UNIQUE(settlement_items.transaction_id)` makes it impossible for a transaction to be in two batches.
- DB `CHECK` constraints: wallet balance ≥ 0, amount > 0, valid status values, and each ledger line has exactly one of debit/credit.
- The ledger writer refuses to post an unbalanced journal.

**Security**
- PINs and passwords are hashed with bcrypt. The API never returns hashes.
- JWTs carry user id + role. Every endpoint is protected by a backend role guard (`require_role`): customers get `403` on merchant/admin APIs, and merchants get `403` on admin APIs.
- Customers only see their own transactions (queries are always scoped to the logged-in customer). Merchants only see their own payments, with customer mobile numbers masked.
- Login returns the same error for an unknown user, a wrong PIN or the wrong portal, so it does not reveal which part failed.
- Expired or invalid tokens return `401`. The frontend then clears the session and sends the user back to login with a message.
- A generic `500` handler avoids leaking stack traces.

**Database tables**: `users`, `customers`, `merchants`, `wallets`, `payment_categories`, `transactions`, `ledger_entries`, `settlement_batches`, `settlement_items` (settlement transaction records), `reconciliation_runs`, `audit_logs`. See `backend/db/schema.sql`.

**Frontend**
- Shared login page with role tabs. Each role is redirected to its own dashboard. Routes are protected, and opening another role's portal shows *Access denied*.
- Each portal has its own sidebar and accent colour on a shared design system.
- Includes summary cards, bar charts, searchable and filterable tables, status badges, confirmation dialogs, loading and empty states, and success/error toasts.
- Customer, merchant and admin views poll every 5–10 s, so changes made by the admin appear automatically.
- Responsive: on phones the sidebar collapses into a drawer and tables become stacked cards.

## Code style

- Frontend is formatted with Prettier (`npm run format` in `frontend/`).
- Backend is formatted and linted with Ruff (`ruff format . && ruff check .` from the repo root), configured in `ruff.toml`.

## API overview

| Method | Path | Role |
|---|---|---|
| POST | `/api/auth/login` · GET `/api/auth/me` · POST `/api/auth/logout` | any |
| GET | `/api/customer/dashboard`, `/merchants`, `/categories`, `/transactions` | customer |
| POST | `/api/customer/payments` (header `Idempotency-Key`) | customer |
| GET | `/api/merchant/dashboard`, `/payments`, `/settlements` | merchant |
| GET | `/api/admin/dashboard`, `/transactions`, `/customers`, `/merchants`, `/ledger` | admin |
| POST | `/api/admin/transactions/{id}/process` `{outcome: SUCCESS\|FAILED}` | admin |
| GET/POST | `/api/admin/settlements`, GET `/api/admin/settlements/eligible` | admin |
| GET/POST | `/api/admin/reconciliation` | admin |

## Testing scenarios covered

`backend/tests/test_workflow.py` automates: customer, merchant and admin login; invalid login; Food and Water payments created as pending; invalid amounts rejected; admin success (posted to ledger) and failure; merchant sees incoming payments; payable changes only on success; settlement batch creation; duplicate settlement prevented; duplicate processing prevented; idempotent duplicate payment; overspending (including pending holds) prevented; customer data isolation; customer/merchant blocked from admin; reconciliation success; and reconciliation detecting a tampered balance.

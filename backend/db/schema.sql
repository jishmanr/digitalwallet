
\restrict gFhDatm8REOdNCHpBP8gYfKPmubRzalk1BdovTi8HIcuRcxGciUJMhji1UIsfgd

CREATE TABLE public.audit_logs (
    id integer NOT NULL,
    actor_user_id integer,
    action character varying(48) NOT NULL,
    target character varying(64),
    detail text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE SEQUENCE public.audit_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.audit_logs_id_seq OWNED BY public.audit_logs.id;

CREATE TABLE public.customers (
    id integer NOT NULL,
    user_id integer NOT NULL,
    name character varying(120) NOT NULL,
    mobile character varying(20) NOT NULL,
    email character varying(120),
    kyc_level character varying(16) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE SEQUENCE public.customers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.customers_id_seq OWNED BY public.customers.id;

CREATE TABLE public.ledger_entries (
    id integer NOT NULL,
    entry_ref character varying(40) NOT NULL,
    journal_ref character varying(40) NOT NULL,
    transaction_id integer,
    account_code character varying(64) NOT NULL,
    account_type character varying(24) NOT NULL,
    entry_side character varying(6) NOT NULL,
    debit_minor bigint NOT NULL,
    credit_minor bigint NOT NULL,
    currency character varying(3) NOT NULL,
    description character varying(200) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ledger_nonneg CHECK (((debit_minor >= 0) AND (credit_minor >= 0))),
    CONSTRAINT ck_ledger_one_side CHECK (((debit_minor = 0) <> (credit_minor = 0)))
);

CREATE SEQUENCE public.ledger_entries_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.ledger_entries_id_seq OWNED BY public.ledger_entries.id;

CREATE TABLE public.merchants (
    id integer NOT NULL,
    user_id integer NOT NULL,
    merchant_code character varying(32) NOT NULL,
    name character varying(120) NOT NULL,
    location character varying(120),
    pos_status character varying(16) NOT NULL,
    payable_balance_minor bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_merchant_payable_nonneg CHECK ((payable_balance_minor >= 0))
);

CREATE SEQUENCE public.merchants_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.merchants_id_seq OWNED BY public.merchants.id;

CREATE TABLE public.payment_categories (
    id integer NOT NULL,
    code character varying(16) NOT NULL,
    name character varying(64) NOT NULL,
    is_active boolean NOT NULL
);

CREATE SEQUENCE public.payment_categories_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.payment_categories_id_seq OWNED BY public.payment_categories.id;

CREATE TABLE public.reconciliation_runs (
    id integer NOT NULL,
    run_reference character varying(40) NOT NULL,
    overall_status character varying(24) NOT NULL,
    transaction_status character varying(24) NOT NULL,
    ledger_status character varying(24) NOT NULL,
    settlement_status character varying(24) NOT NULL,
    posted_txn_count integer NOT NULL,
    posted_txn_total_minor bigint NOT NULL,
    ledger_debit_total_minor bigint NOT NULL,
    ledger_credit_total_minor bigint NOT NULL,
    settled_total_minor bigint NOT NULL,
    issues jsonb NOT NULL,
    details jsonb NOT NULL,
    performed_by integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE SEQUENCE public.reconciliation_runs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.reconciliation_runs_id_seq OWNED BY public.reconciliation_runs.id;

CREATE TABLE public.settlement_batches (
    id integer NOT NULL,
    batch_reference character varying(40) NOT NULL,
    merchant_id integer NOT NULL,
    total_amount_minor bigint NOT NULL,
    transaction_count integer NOT NULL,
    currency character varying(3) NOT NULL,
    status character varying(32) NOT NULL,
    created_by integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_batch_total_positive CHECK ((total_amount_minor > 0))
);

CREATE SEQUENCE public.settlement_batches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.settlement_batches_id_seq OWNED BY public.settlement_batches.id;

CREATE TABLE public.settlement_items (
    id integer NOT NULL,
    batch_id integer NOT NULL,
    transaction_id integer NOT NULL,
    amount_minor bigint NOT NULL
);

CREATE SEQUENCE public.settlement_items_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.settlement_items_id_seq OWNED BY public.settlement_items.id;

CREATE TABLE public.transactions (
    id integer NOT NULL,
    reference character varying(32) NOT NULL,
    customer_id integer NOT NULL,
    merchant_id integer NOT NULL,
    wallet_id integer NOT NULL,
    category_id integer NOT NULL,
    amount_minor bigint NOT NULL,
    currency character varying(3) NOT NULL,
    payment_method character varying(32) NOT NULL,
    status character varying(24) NOT NULL,
    settlement_status character varying(32) NOT NULL,
    idempotency_key character varying(64),
    note character varying(200),
    failure_reason character varying(200),
    processed_at timestamp with time zone,
    processed_by integer,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_txn_amount_positive CHECK ((amount_minor > 0)),
    CONSTRAINT ck_txn_settlement_status CHECK (((settlement_status)::text = ANY ((ARRAY['NOT_ELIGIBLE'::character varying, 'PENDING_SETTLEMENT'::character varying, 'SETTLEMENT_SIMULATED_ONLY'::character varying])::text[]))),
    CONSTRAINT ck_txn_status CHECK (((status)::text = ANY ((ARRAY['PROVIDER_PENDING'::character varying, 'LEDGER_POSTED'::character varying, 'FAILED'::character varying])::text[])))
);

CREATE SEQUENCE public.transactions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.transactions_id_seq OWNED BY public.transactions.id;

CREATE TABLE public.users (
    id integer NOT NULL,
    username character varying(64) NOT NULL,
    password_hash character varying(128) NOT NULL,
    role character varying(16) NOT NULL,
    full_name character varying(120) NOT NULL,
    is_active boolean NOT NULL,
    last_login_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_users_role CHECK (((role)::text = ANY ((ARRAY['customer'::character varying, 'merchant'::character varying, 'admin'::character varying])::text[])))
);

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;

CREATE TABLE public.wallets (
    id integer NOT NULL,
    customer_id integer NOT NULL,
    wallet_number character varying(32) NOT NULL,
    currency character varying(3) NOT NULL,
    balance_minor bigint NOT NULL,
    status character varying(16) NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_wallet_balance_nonneg CHECK ((balance_minor >= 0))
);

CREATE SEQUENCE public.wallets_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.wallets_id_seq OWNED BY public.wallets.id;

ALTER TABLE ONLY public.audit_logs ALTER COLUMN id SET DEFAULT nextval('public.audit_logs_id_seq'::regclass);

ALTER TABLE ONLY public.customers ALTER COLUMN id SET DEFAULT nextval('public.customers_id_seq'::regclass);

ALTER TABLE ONLY public.ledger_entries ALTER COLUMN id SET DEFAULT nextval('public.ledger_entries_id_seq'::regclass);

ALTER TABLE ONLY public.merchants ALTER COLUMN id SET DEFAULT nextval('public.merchants_id_seq'::regclass);

ALTER TABLE ONLY public.payment_categories ALTER COLUMN id SET DEFAULT nextval('public.payment_categories_id_seq'::regclass);

ALTER TABLE ONLY public.reconciliation_runs ALTER COLUMN id SET DEFAULT nextval('public.reconciliation_runs_id_seq'::regclass);

ALTER TABLE ONLY public.settlement_batches ALTER COLUMN id SET DEFAULT nextval('public.settlement_batches_id_seq'::regclass);

ALTER TABLE ONLY public.settlement_items ALTER COLUMN id SET DEFAULT nextval('public.settlement_items_id_seq'::regclass);

ALTER TABLE ONLY public.transactions ALTER COLUMN id SET DEFAULT nextval('public.transactions_id_seq'::regclass);

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);

ALTER TABLE ONLY public.wallets ALTER COLUMN id SET DEFAULT nextval('public.wallets_id_seq'::regclass);

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.customers
    ADD CONSTRAINT customers_mobile_key UNIQUE (mobile);

ALTER TABLE ONLY public.customers
    ADD CONSTRAINT customers_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.customers
    ADD CONSTRAINT customers_user_id_key UNIQUE (user_id);

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT ledger_entries_entry_ref_key UNIQUE (entry_ref);

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT ledger_entries_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.merchants
    ADD CONSTRAINT merchants_merchant_code_key UNIQUE (merchant_code);

ALTER TABLE ONLY public.merchants
    ADD CONSTRAINT merchants_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.merchants
    ADD CONSTRAINT merchants_user_id_key UNIQUE (user_id);

ALTER TABLE ONLY public.payment_categories
    ADD CONSTRAINT payment_categories_code_key UNIQUE (code);

ALTER TABLE ONLY public.payment_categories
    ADD CONSTRAINT payment_categories_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.reconciliation_runs
    ADD CONSTRAINT reconciliation_runs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.reconciliation_runs
    ADD CONSTRAINT reconciliation_runs_run_reference_key UNIQUE (run_reference);

ALTER TABLE ONLY public.settlement_batches
    ADD CONSTRAINT settlement_batches_batch_reference_key UNIQUE (batch_reference);

ALTER TABLE ONLY public.settlement_batches
    ADD CONSTRAINT settlement_batches_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.settlement_items
    ADD CONSTRAINT settlement_items_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.settlement_items
    ADD CONSTRAINT settlement_items_transaction_id_key UNIQUE (transaction_id);

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_reference_key UNIQUE (reference);

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT uq_ledger_txn_account_side UNIQUE (transaction_id, account_code, entry_side);

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT uq_txn_customer_idem UNIQUE (customer_id, idempotency_key);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);

ALTER TABLE ONLY public.wallets
    ADD CONSTRAINT wallets_customer_id_key UNIQUE (customer_id);

ALTER TABLE ONLY public.wallets
    ADD CONSTRAINT wallets_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.wallets
    ADD CONSTRAINT wallets_wallet_number_key UNIQUE (wallet_number);

CREATE INDEX ix_ledger_entries_account_code ON public.ledger_entries USING btree (account_code);

CREATE INDEX ix_ledger_entries_journal_ref ON public.ledger_entries USING btree (journal_ref);

CREATE INDEX ix_ledger_entries_transaction_id ON public.ledger_entries USING btree (transaction_id);

CREATE INDEX ix_settlement_batches_merchant_id ON public.settlement_batches USING btree (merchant_id);

CREATE INDEX ix_settlement_items_batch_id ON public.settlement_items USING btree (batch_id);

CREATE INDEX ix_transactions_customer_id ON public.transactions USING btree (customer_id);

CREATE INDEX ix_transactions_merchant_id ON public.transactions USING btree (merchant_id);

CREATE INDEX ix_transactions_status ON public.transactions USING btree (status);

CREATE INDEX ix_users_role ON public.users USING btree (role);

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.customers
    ADD CONSTRAINT customers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.ledger_entries
    ADD CONSTRAINT ledger_entries_transaction_id_fkey FOREIGN KEY (transaction_id) REFERENCES public.transactions(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.merchants
    ADD CONSTRAINT merchants_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.reconciliation_runs
    ADD CONSTRAINT reconciliation_runs_performed_by_fkey FOREIGN KEY (performed_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.settlement_batches
    ADD CONSTRAINT settlement_batches_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.settlement_batches
    ADD CONSTRAINT settlement_batches_merchant_id_fkey FOREIGN KEY (merchant_id) REFERENCES public.merchants(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.settlement_items
    ADD CONSTRAINT settlement_items_batch_id_fkey FOREIGN KEY (batch_id) REFERENCES public.settlement_batches(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.settlement_items
    ADD CONSTRAINT settlement_items_transaction_id_fkey FOREIGN KEY (transaction_id) REFERENCES public.transactions(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.payment_categories(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES public.customers(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_merchant_id_fkey FOREIGN KEY (merchant_id) REFERENCES public.merchants(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_processed_by_fkey FOREIGN KEY (processed_by) REFERENCES public.users(id);

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_wallet_id_fkey FOREIGN KEY (wallet_id) REFERENCES public.wallets(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.wallets
    ADD CONSTRAINT wallets_customer_id_fkey FOREIGN KEY (customer_id) REFERENCES public.customers(id) ON DELETE RESTRICT;

\unrestrict gFhDatm8REOdNCHpBP8gYfKPmubRzalk1BdovTi8HIcuRcxGciUJMhji1UIsfgd


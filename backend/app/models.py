"""PostgreSQL schema. All money is stored as BIGINT minor units (1 LRD = 100 minor)."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# Enumerations kept as CHECK-constrained strings so they stay readable in SQL.
ROLES = ("customer", "merchant", "admin")
TXN_PENDING = "PROVIDER_PENDING"
TXN_POSTED = "LEDGER_POSTED"
TXN_FAILED = "FAILED"
TXN_STATUSES = (TXN_PENDING, TXN_POSTED, TXN_FAILED)

SETTLE_NOT_ELIGIBLE = "NOT_ELIGIBLE"
SETTLE_PENDING = "PENDING_SETTLEMENT"
SETTLE_SIMULATED = "SETTLEMENT_SIMULATED_ONLY"
SETTLE_STATUSES = (SETTLE_NOT_ELIGIBLE, SETTLE_PENDING, SETTLE_SIMULATED)


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )  # mobile / merchant id / admin
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    customer: Mapped["Customer | None"] = relationship(back_populates="user", uselist=False)
    merchant: Mapped["Merchant | None"] = relationship(back_populates="user", uselist=False)


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(120))
    kyc_level: Mapped[str] = mapped_column(String(16), default="BASIC", nullable=False)

    user: Mapped[User] = relationship(back_populates="customer")
    wallet: Mapped["Wallet"] = relationship(back_populates="customer", uselist=False)


class Merchant(TimestampMixin, Base):
    __tablename__ = "merchants"
    __table_args__ = (CheckConstraint("payable_balance_minor >= 0", name="ck_merchant_payable_nonneg"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    merchant_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    location: Mapped[str | None] = mapped_column(String(120))
    pos_status: Mapped[str] = mapped_column(String(16), default="ONLINE", nullable=False)
    # Increases only when a payment is LEDGER_POSTED.
    payable_balance_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    user: Mapped[User] = relationship(back_populates="merchant")

    @property
    def ledger_account(self) -> str:
        return f"MERCHANT_PAYABLE:{self.merchant_code}"


class Wallet(TimestampMixin, Base):
    __tablename__ = "wallets"
    __table_args__ = (CheckConstraint("balance_minor >= 0", name="ck_wallet_balance_nonneg"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    wallet_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="LRD", nullable=False)
    balance_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    customer: Mapped[Customer] = relationship(back_populates="wallet")

    @property
    def ledger_account(self) -> str:
        return f"CUSTOMER_WALLET:{self.wallet_number}"


class PaymentCategory(Base):
    __tablename__ = "payment_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="ck_txn_amount_positive"),
        CheckConstraint(_in("status", TXN_STATUSES), name="ck_txn_status"),
        CheckConstraint(_in("settlement_status", SETTLE_STATUSES), name="ck_txn_settlement_status"),
        # Same customer cannot submit the same idempotency key twice (duplicate payment protection).
        UniqueConstraint("customer_id", "idempotency_key", name="uq_txn_customer_idem"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    merchant_id: Mapped[int] = mapped_column(
        ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id", ondelete="RESTRICT"), nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("payment_categories.id", ondelete="RESTRICT"), nullable=False
    )
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="LRD", nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), default="SIMULATED_PAYMENT", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default=TXN_PENDING, nullable=False, index=True)
    settlement_status: Mapped[str] = mapped_column(String(32), default=SETTLE_NOT_ELIGIBLE, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(String(200))
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    customer: Mapped[Customer] = relationship()
    merchant: Mapped[Merchant] = relationship()
    category: Mapped[PaymentCategory] = relationship()
    settlement_item: Mapped["SettlementItem | None"] = relationship(
        back_populates="transaction", uselist=False
    )


class LedgerEntry(TimestampMixin, Base):
    """Double-entry ledger line. Exactly one of debit/credit is positive."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("debit_minor >= 0 AND credit_minor >= 0", name="ck_ledger_nonneg"),
        CheckConstraint("(debit_minor = 0) <> (credit_minor = 0)", name="ck_ledger_one_side"),
        # A transaction can only be posted once per account+side.
        UniqueConstraint("transaction_id", "account_code", "entry_side", name="uq_ledger_txn_account_side"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_ref: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    journal_ref: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # groups balanced lines
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="RESTRICT"), index=True
    )
    account_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_type: Mapped[str] = mapped_column(
        String(24), nullable=False
    )  # CUSTOMER_WALLET / MERCHANT_PAYABLE / SYSTEM
    entry_side: Mapped[str] = mapped_column(String(6), nullable=False)  # DEBIT / CREDIT
    debit_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    credit_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="LRD", nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)

    transaction: Mapped[Transaction | None] = relationship()


class SettlementBatch(TimestampMixin, Base):
    __tablename__ = "settlement_batches"
    __table_args__ = (CheckConstraint("total_amount_minor > 0", name="ck_batch_total_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    merchant_id: Mapped[int] = mapped_column(
        ForeignKey("merchants.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    total_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    transaction_count: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="LRD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=SETTLE_SIMULATED, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    merchant: Mapped[Merchant] = relationship()
    items: Mapped[list["SettlementItem"]] = relationship(back_populates="batch")


class SettlementItem(Base):
    """Settlement transaction record. UNIQUE(transaction_id) blocks double settlement."""

    __tablename__ = "settlement_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("settlement_batches.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)

    batch: Mapped[SettlementBatch] = relationship(back_populates="items")
    transaction: Mapped[Transaction] = relationship(back_populates="settlement_item")


class ReconciliationRun(TimestampMixin, Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    overall_status: Mapped[str] = mapped_column(String(24), nullable=False)  # RECONCILED / MISMATCH
    transaction_status: Mapped[str] = mapped_column(String(24), nullable=False)  # MATCHED / MISMATCH
    ledger_status: Mapped[str] = mapped_column(String(24), nullable=False)  # BALANCED / UNBALANCED
    settlement_status: Mapped[str] = mapped_column(String(24), nullable=False)  # SIMULATED_ONLY / MISMATCH
    posted_txn_count: Mapped[int] = mapped_column(Integer, nullable=False)
    posted_txn_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ledger_debit_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ledger_credit_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    settled_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issues: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    performed_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    target: Mapped[str | None] = mapped_column(String(64))
    detail: Mapped[str | None] = mapped_column(Text)

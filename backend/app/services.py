"""Core financial business logic. Every function runs inside the caller's DB transaction
and uses row-level locks (SELECT ... FOR UPDATE) so concurrent requests cannot double-process."""

from collections import defaultdict
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from .models import (
    SETTLE_NOT_ELIGIBLE,
    SETTLE_PENDING,
    SETTLE_SIMULATED,
    TXN_FAILED,
    TXN_PENDING,
    TXN_POSTED,
    AuditLog,
    Customer,
    LedgerEntry,
    Merchant,
    PaymentCategory,
    ReconciliationRun,
    SettlementBatch,
    SettlementItem,
    Transaction,
    User,
    Wallet,
)
from .money import fmt
from .refs import make_ref

SYSTEM_FUNDING_ACCOUNT = "SYSTEM:WALLET_FUNDING"


def audit(db: Session, actor: User | None, action: str, target: str | None = None, detail: str | None = None):
    db.add(AuditLog(actor_user_id=actor.id if actor else None, action=action, target=target, detail=detail))


def _post_journal(
    db: Session, *, journal_ref: str, txn: Transaction | None, lines: list[dict], description: str
):
    """Insert a balanced set of ledger lines. Refuses to write an unbalanced journal."""
    debit = sum(line.get("debit", 0) for line in lines)
    credit = sum(line.get("credit", 0) for line in lines)
    if debit != credit or debit <= 0:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Refusing to post unbalanced journal")
    for i, line in enumerate(lines, start=1):
        d, c = line.get("debit", 0), line.get("credit", 0)
        db.add(
            LedgerEntry(
                entry_ref=f"{journal_ref}-{i:02d}",
                journal_ref=journal_ref,
                transaction_id=txn.id if txn else None,
                account_code=line["account"],
                account_type=line["account"].split(":", 1)[0],
                entry_side="DEBIT" if d else "CREDIT",
                debit_minor=d,
                credit_minor=c,
                description=description,
            )
        )


def fund_wallet(
    db: Session,
    wallet: Wallet,
    amount_minor: int,
    description: str = "Opening wallet balance (simulated top-up)",
):
    """Double entry: DR system funding / CR customer wallet."""
    wallet.balance_minor += amount_minor
    _post_journal(
        db,
        journal_ref=make_ref("FUND"),
        txn=None,
        lines=[
            {"account": SYSTEM_FUNDING_ACCOUNT, "debit": amount_minor},
            {"account": wallet.ledger_account, "credit": amount_minor},
        ],
        description=description,
    )


def pending_hold(db: Session, wallet_id: int) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
                Transaction.wallet_id == wallet_id, Transaction.status == TXN_PENDING
            )
        )
        or 0
    )


# ---------------------------------------------------------------- payments
def create_payment(
    db: Session,
    *,
    customer: Customer,
    merchant_code: str,
    category_code: str,
    amount_minor: int,
    idempotency_key: str | None,
    note: str | None,
) -> tuple[Transaction, bool]:
    """Returns (transaction, created). Replaying the same idempotency key returns the original payment."""
    if idempotency_key:
        existing = db.scalar(
            select(Transaction).where(
                Transaction.customer_id == customer.id, Transaction.idempotency_key == idempotency_key
            )
        )
        if existing:
            return existing, False

    # Lock the wallet so concurrent payments cannot jointly overspend the available balance.
    wallet = db.scalar(select(Wallet).where(Wallet.customer_id == customer.id).with_for_update())
    if wallet is None or wallet.status != "ACTIVE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Wallet is not active")
    merchant = db.scalar(select(Merchant).where(Merchant.merchant_code == merchant_code))
    if merchant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Merchant not found")
    if merchant.pos_status != "ONLINE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Merchant POS is offline")
    category = db.scalar(
        select(PaymentCategory).where(
            PaymentCategory.code == category_code, PaymentCategory.is_active.is_(True)
        )
    )
    if category is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Payment category must be Food or Water")

    available = wallet.balance_minor - pending_hold(db, wallet.id)
    if amount_minor > available:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Insufficient balance: available {fmt(available)} LRD (including pending payments)",
        )

    txn = Transaction(
        reference=make_ref("TXN"),
        customer_id=customer.id,
        merchant_id=merchant.id,
        wallet_id=wallet.id,
        category_id=category.id,
        amount_minor=amount_minor,
        status=TXN_PENDING,
        settlement_status=SETTLE_NOT_ELIGIBLE,
        idempotency_key=idempotency_key,
        note=note,
    )
    db.add(txn)
    db.flush()
    audit(
        db,
        customer.user,
        "PAYMENT_INITIATED",
        txn.reference,
        f"{fmt(amount_minor)} LRD to {merchant.merchant_code}",
    )
    return txn, True


def process_payment(
    db: Session, *, admin: User, txn_id: int, outcome: str, reason: str | None
) -> Transaction:
    """Simulated provider callback. Only PROVIDER_PENDING transactions can be processed, exactly once."""
    txn = db.scalar(select(Transaction).where(Transaction.id == txn_id).with_for_update())
    if txn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    if txn.status != TXN_PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Transaction {txn.reference} was already processed ({txn.status})"
        )

    now = datetime.now(UTC)
    if outcome == "SUCCESS":
        wallet = db.scalar(select(Wallet).where(Wallet.id == txn.wallet_id).with_for_update())
        merchant = db.scalar(select(Merchant).where(Merchant.id == txn.merchant_id).with_for_update())
        if wallet.balance_minor < txn.amount_minor:
            # Cannot happen thanks to pending holds, but never let a wallet go negative.
            txn.status = TXN_FAILED
            txn.failure_reason = "Insufficient wallet balance at settlement time"
        else:
            wallet.balance_minor -= txn.amount_minor
            merchant.payable_balance_minor += txn.amount_minor
            txn.status = TXN_POSTED
            txn.settlement_status = SETTLE_PENDING
            _post_journal(
                db,
                journal_ref=f"JRN-{txn.reference}",
                txn=txn,
                lines=[
                    {"account": wallet.ledger_account, "debit": txn.amount_minor},
                    {"account": merchant.ledger_account, "credit": txn.amount_minor},
                ],
                description=f"Payment {txn.reference}: {txn.category.name} purchase at {merchant.name}",
            )
    elif outcome == "FAILED":
        txn.status = TXN_FAILED
        txn.failure_reason = reason or "Simulated provider failure"
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Outcome must be SUCCESS or FAILED")

    txn.processed_at = now
    txn.processed_by = admin.id
    audit(db, admin, f"PAYMENT_{outcome}", txn.reference, txn.failure_reason)
    db.flush()
    return txn


# ---------------------------------------------------------------- settlement
def eligible_for_settlement(db: Session, merchant_id: int | None = None, lock: bool = False):
    q = (
        select(Transaction)
        .outerjoin(SettlementItem, SettlementItem.transaction_id == Transaction.id)
        .where(
            Transaction.status == TXN_POSTED,
            Transaction.settlement_status == SETTLE_PENDING,
            SettlementItem.id.is_(None),
        )
        .order_by(Transaction.id)
    )
    if merchant_id:
        q = q.where(Transaction.merchant_id == merchant_id)
    if lock:
        q = q.with_for_update(of=Transaction)
    return list(db.scalars(q))


def create_settlement_batches(db: Session, *, admin: User, merchant_id: int | None) -> list[SettlementBatch]:
    txns = eligible_for_settlement(db, merchant_id, lock=True)
    if not txns:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "No eligible transactions: all LEDGER_POSTED payments are already in a settlement batch",
        )
    by_merchant: dict[int, list[Transaction]] = defaultdict(list)
    for t in txns:
        by_merchant[t.merchant_id].append(t)

    batches = []
    for m_id, items in by_merchant.items():
        batch = SettlementBatch(
            batch_reference=make_ref("STL"),
            merchant_id=m_id,
            total_amount_minor=sum(t.amount_minor for t in items),
            transaction_count=len(items),
            status=SETTLE_SIMULATED,
            created_by=admin.id,
        )
        db.add(batch)
        db.flush()
        for t in items:
            db.add(SettlementItem(batch_id=batch.id, transaction_id=t.id, amount_minor=t.amount_minor))
            t.settlement_status = SETTLE_SIMULATED
        audit(
            db,
            admin,
            "SETTLEMENT_BATCH_CREATED",
            batch.batch_reference,
            f"{len(items)} txns, {fmt(batch.total_amount_minor)} LRD",
        )
        batches.append(batch)
    db.flush()  # UNIQUE(settlement_items.transaction_id) is the final guard against double settlement
    return batches


# ---------------------------------------------------------------- ledger & reconciliation
def ledger_totals(db: Session) -> tuple[int, int]:
    d, c = db.execute(
        select(
            func.coalesce(func.sum(LedgerEntry.debit_minor), 0),
            func.coalesce(func.sum(LedgerEntry.credit_minor), 0),
        )
    ).one()
    return int(d), int(c)


def unbalanced_journals(db: Session) -> list[dict]:
    rows = db.execute(
        select(
            LedgerEntry.journal_ref,
            func.sum(LedgerEntry.debit_minor),
            func.sum(LedgerEntry.credit_minor),
        )
        .group_by(LedgerEntry.journal_ref)
        .having(func.sum(LedgerEntry.debit_minor) != func.sum(LedgerEntry.credit_minor))
    ).all()
    return [{"journal_ref": r[0], "debit": fmt(r[1]), "credit": fmt(r[2])} for r in rows]


class _IssueLog(list):
    """Collects reconciliation problems as plain dicts, ready to store as JSON."""

    def add(self, area: str, reference: str, message: str) -> None:
        self.append({"area": area, "reference": reference, "message": message})

    @property
    def areas(self) -> set[str]:
        return {item["area"] for item in self}


def _check_transactions_against_ledger(db: Session, issues: _IssueLog):
    """Every posted payment needs one debit and one credit for its exact amount.
    Pending or failed payments must have no postings at all."""
    posted = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.status == TXN_POSTED)
            .options(joinedload(Transaction.merchant))
        )
    )
    lines_by_txn: dict[int, list[LedgerEntry]] = defaultdict(list)
    for entry in db.scalars(select(LedgerEntry).where(LedgerEntry.transaction_id.is_not(None))):
        lines_by_txn[entry.transaction_id].append(entry)

    matched = 0
    for txn in posted:
        lines = lines_by_txn.get(txn.id, [])
        debits = sum(line.debit_minor for line in lines)
        credits = sum(line.credit_minor for line in lines)
        merchant_credited = any(
            line.account_code == txn.merchant.ledger_account and line.credit_minor for line in lines
        )

        if not lines:
            issues.add("TRANSACTION", txn.reference, "Posted transaction has no ledger entries")
        elif debits != txn.amount_minor or credits != txn.amount_minor:
            issues.add(
                "TRANSACTION",
                txn.reference,
                f"Ledger shows {fmt(debits)} / {fmt(credits)}, transaction is {fmt(txn.amount_minor)}",
            )
        elif not merchant_credited:
            issues.add("TRANSACTION", txn.reference, "Merchant payable account was not credited")
        else:
            matched += 1

    not_posted = set(db.scalars(select(Transaction.id).where(Transaction.status != TXN_POSTED)))
    for txn_id in not_posted & lines_by_txn.keys():
        issues.add(
            "TRANSACTION", db.get(Transaction, txn_id).reference, "Pending/failed transaction has postings"
        )

    payment_lines = sum(len(lines) for lines in lines_by_txn.values())
    return posted, matched, payment_lines


def _check_ledger_balance(db: Session, issues: _IssueLog) -> tuple[int, int]:
    """Debits must equal credits overall and per journal, and every wallet and
    merchant balance must agree with its position in the ledger."""
    total_debit, total_credit = ledger_totals(db)
    if total_debit != total_credit:
        issues.add("LEDGER", "ALL", f"Total debits {fmt(total_debit)} != total credits {fmt(total_credit)}")

    for journal in unbalanced_journals(db):
        issues.add(
            "LEDGER",
            journal["journal_ref"],
            f"Journal unbalanced: DR {journal['debit']} / CR {journal['credit']}",
        )

    net_by_account = dict(
        db.execute(
            select(
                LedgerEntry.account_code,
                func.sum(LedgerEntry.credit_minor) - func.sum(LedgerEntry.debit_minor),
            ).group_by(LedgerEntry.account_code)
        ).all()
    )

    for wallet in db.scalars(select(Wallet)):
        in_ledger = int(net_by_account.get(wallet.ledger_account, 0))
        if in_ledger != wallet.balance_minor:
            issues.add(
                "LEDGER",
                wallet.wallet_number,
                f"Wallet holds {fmt(wallet.balance_minor)} but the ledger says {fmt(in_ledger)}",
            )

    for merchant in db.scalars(select(Merchant)):
        in_ledger = int(net_by_account.get(merchant.ledger_account, 0))
        if in_ledger != merchant.payable_balance_minor:
            issues.add(
                "LEDGER",
                merchant.merchant_code,
                f"Payable is {fmt(merchant.payable_balance_minor)} but the ledger says {fmt(in_ledger)}",
            )

    return total_debit, total_credit


def _check_settlements(db: Session, issues: _IssueLog, posted_total: int) -> int:
    """Batches must add up, only hold posted payments of their own merchant,
    and every payment marked as settled must actually be in a batch."""
    batches = db.scalars(
        select(SettlementBatch).options(
            joinedload(SettlementBatch.items).joinedload(SettlementItem.transaction)
        )
    ).unique()

    settled_total = 0
    for batch in batches:
        ref = batch.batch_reference
        settled_total += batch.total_amount_minor
        items_total = sum(item.amount_minor for item in batch.items)

        if items_total != batch.total_amount_minor or len(batch.items) != batch.transaction_count:
            issues.add(
                "SETTLEMENT",
                ref,
                f"Batch says {fmt(batch.total_amount_minor)}, items add up to {fmt(items_total)}",
            )

        for item in batch.items:
            txn = item.transaction
            if txn.status != TXN_POSTED:
                issues.add("SETTLEMENT", ref, f"{txn.reference} is {txn.status} but was settled")
            if txn.merchant_id != batch.merchant_id:
                issues.add("SETTLEMENT", ref, f"{txn.reference} belongs to another merchant")
            if item.amount_minor != txn.amount_minor:
                issues.add("SETTLEMENT", ref, f"{txn.reference} was settled for a different amount")

    orphans = db.scalars(
        select(Transaction)
        .outerjoin(SettlementItem, SettlementItem.transaction_id == Transaction.id)
        .where(Transaction.settlement_status == SETTLE_SIMULATED, SettlementItem.id.is_(None))
    )
    for txn in orphans:
        issues.add("SETTLEMENT", txn.reference, "Marked as settled but not in any batch")

    if settled_total > posted_total:
        issues.add("SETTLEMENT", "ALL", "More has been settled than was ever posted")

    return settled_total


def run_reconciliation(db: Session, *, admin: User) -> ReconciliationRun:
    issues = _IssueLog()

    posted, matched, payment_lines = _check_transactions_against_ledger(db, issues)
    posted_total = sum(txn.amount_minor for txn in posted)
    total_debit, total_credit = _check_ledger_balance(db, issues)
    settled_total = _check_settlements(db, issues, posted_total)

    def count(status: str) -> int:
        return db.scalar(select(func.count()).where(Transaction.status == status))

    run = ReconciliationRun(
        run_reference=make_ref("REC"),
        transaction_status="MISMATCH" if "TRANSACTION" in issues.areas else "MATCHED",
        ledger_status="UNBALANCED" if "LEDGER" in issues.areas else "BALANCED",
        settlement_status="MISMATCH" if "SETTLEMENT" in issues.areas else "SIMULATED_ONLY",
        overall_status="MISMATCH" if issues else "RECONCILED",
        posted_txn_count=len(posted),
        posted_txn_total_minor=posted_total,
        ledger_debit_total_minor=total_debit,
        ledger_credit_total_minor=total_credit,
        settled_total_minor=settled_total,
        issues=list(issues),
        details={
            "matched_transactions": matched,
            "ledger_entries_for_payments": payment_lines,
            "unsettled_posted_total": fmt(posted_total - settled_total),
            "pending_transactions": count(TXN_PENDING),
            "failed_transactions": count(TXN_FAILED),
        },
        performed_by=admin.id,
    )
    db.add(run)
    audit(db, admin, "RECONCILIATION_RUN", run.run_reference, run.overall_status)
    db.flush()
    return run

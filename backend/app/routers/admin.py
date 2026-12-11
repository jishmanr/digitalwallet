from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    SETTLE_PENDING,
    TXN_FAILED,
    TXN_PENDING,
    TXN_POSTED,
    Customer,
    LedgerEntry,
    Merchant,
    PaymentCategory,
    ReconciliationRun,
    SettlementBatch,
    Transaction,
    User,
    Wallet,
)
from ..money import fmt
from ..security import require_role
from ..serializers import batch_out, iso, ledger_out, txn_out
from ..services import (
    create_settlement_batches,
    eligible_for_settlement,
    ledger_totals,
    pending_hold,
    process_payment,
    run_reconciliation,
    unbalanced_journals,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_user = require_role("admin")


def _sum(db, col, *where):
    return db.scalar(select(func.coalesce(func.sum(col), 0)).where(*where)) or 0


@router.get("/dashboard")
def dashboard(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Transaction.status, func.count()).group_by(Transaction.status)).all())
    by_cat = db.execute(
        select(
            PaymentCategory.name,
            Transaction.status,
            func.count(),
            func.coalesce(func.sum(Transaction.amount_minor), 0),
        )
        .join(Transaction, Transaction.category_id == PaymentCategory.id)
        .group_by(PaymentCategory.name, Transaction.status)
    ).all()
    daily = db.execute(
        select(
            func.date(Transaction.created_at),
            func.count(),
            func.coalesce(func.sum(Transaction.amount_minor), 0),
        )
        .where(Transaction.status == TXN_POSTED)
        .group_by(func.date(Transaction.created_at))
        .order_by(func.date(Transaction.created_at).desc())
        .limit(14)
    ).all()
    per_merchant = db.execute(
        select(Merchant.name, Merchant.merchant_code, Merchant.payable_balance_minor).order_by(Merchant.name)
    ).all()
    d, c = ledger_totals(db)
    last_rec = db.scalar(select(ReconciliationRun).order_by(ReconciliationRun.id.desc()).limit(1))
    return {
        "totals": {
            "customers": db.scalar(select(func.count(Customer.id))),
            "merchants": db.scalar(select(func.count(Merchant.id))),
            "transactions": sum(counts.values()),
            "successful": counts.get(TXN_POSTED, 0),
            "pending": counts.get(TXN_PENDING, 0),
            "failed": counts.get(TXN_FAILED, 0),
            "payment_volume": fmt(_sum(db, Transaction.amount_minor, Transaction.status == TXN_POSTED)),
            "pending_volume": fmt(_sum(db, Transaction.amount_minor, Transaction.status == TXN_PENDING)),
            "merchant_payable": fmt(_sum(db, Merchant.payable_balance_minor)),
            "wallet_float": fmt(_sum(db, Wallet.balance_minor)),
        },
        "settlement": {
            "batches": db.scalar(select(func.count(SettlementBatch.id))),
            "settled_amount": fmt(_sum(db, SettlementBatch.total_amount_minor)),
            "awaiting_settlement": fmt(
                _sum(db, Transaction.amount_minor, Transaction.settlement_status == SETTLE_PENDING)
            ),
            "awaiting_count": db.scalar(
                select(func.count(Transaction.id)).where(Transaction.settlement_status == SETTLE_PENDING)
            ),
        },
        "ledger": {
            "total_debit": fmt(d),
            "total_credit": fmt(c),
            "status": "BALANCED" if d == c else "UNBALANCED",
        },
        "by_category": [
            {"category": r[0], "status": r[1], "count": r[2], "amount": r[3] / 100} for r in by_cat
        ],
        "daily_volume": [{"date": str(r[0]), "count": r[1], "amount": r[2] / 100} for r in reversed(daily)],
        "merchant_payables": [{"name": r[0], "code": r[1], "payable": r[2] / 100} for r in per_merchant],
        "last_reconciliation": {
            "reference": last_rec.run_reference,
            "status": last_rec.overall_status,
            "at": iso(last_rec.created_at),
        }
        if last_rec
        else None,
    }


@router.get("/transactions")
def transactions(
    status_: str | None = Query(default=None, alias="status"),
    category: str | None = None,
    merchant: str | None = None,
    q: str | None = None,
    _: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Transaction)
        .join(Customer, Customer.id == Transaction.customer_id)
        .join(Merchant, Merchant.id == Transaction.merchant_id)
    )
    if status_:
        stmt = stmt.where(Transaction.status == status_)
    if merchant:
        stmt = stmt.where(Merchant.merchant_code == merchant)
    if category:
        stmt = stmt.join(PaymentCategory).where(PaymentCategory.code == category.upper())
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Transaction.reference.ilike(like),
                Customer.name.ilike(like),
                Customer.mobile.ilike(like),
                Merchant.name.ilike(like),
                cast(Transaction.amount_minor / 100, String).ilike(like),
            )
        )
    return [txn_out(t, view="admin") for t in db.scalars(stmt.order_by(Transaction.id.desc()).limit(1000))]


class ProcessIn(BaseModel):
    outcome: Literal["SUCCESS", "FAILED"]
    reason: str | None = Field(default=None, max_length=200)


@router.post("/transactions/{txn_id}/process")
def process(txn_id: int, body: ProcessIn, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    txn = process_payment(db, admin=admin, txn_id=txn_id, outcome=body.outcome, reason=body.reason)
    db.commit()
    return txn_out(txn, view="admin")


@router.get("/customers")
def customers(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    out = []
    for c in db.scalars(select(Customer).order_by(Customer.id)):
        n, total = db.execute(
            select(func.count(), func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
                Transaction.customer_id == c.id, Transaction.status == TXN_POSTED
            )
        ).one()
        out.append(
            {
                "name": c.name,
                "mobile": c.mobile,
                "email": c.email,
                "wallet_number": c.wallet.wallet_number,
                "balance": fmt(c.wallet.balance_minor),
                "pending_hold": fmt(pending_hold(db, c.wallet.id)),
                "successful_payments": n,
                "total_spent": fmt(total),
                "status": c.wallet.status,
                "last_login_at": iso(c.user.last_login_at),
            }
        )
    return out


@router.get("/merchants")
def merchants(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    out = []
    for m in db.scalars(select(Merchant).order_by(Merchant.id)):
        n = db.scalar(
            select(func.count()).where(Transaction.merchant_id == m.id, Transaction.status == TXN_POSTED)
        )
        out.append(
            {
                "name": m.name,
                "code": m.merchant_code,
                "location": m.location,
                "pos_status": m.pos_status,
                "payable_balance": fmt(m.payable_balance_minor),
                "successful_payments": n,
                "awaiting_settlement": fmt(
                    _sum(
                        db,
                        Transaction.amount_minor,
                        Transaction.merchant_id == m.id,
                        Transaction.settlement_status == SETTLE_PENDING,
                    )
                ),
                "last_login_at": iso(m.user.last_login_at),
            }
        )
    return out


# ------------------------------------------------------------------ settlements
@router.get("/settlements/eligible")
def settlement_preview(
    merchant: str | None = None, _: User = Depends(admin_user), db: Session = Depends(get_db)
):
    m_id = None
    if merchant:
        m = db.scalar(select(Merchant).where(Merchant.merchant_code == merchant))
        if m is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Merchant not found")
        m_id = m.id
    txns = eligible_for_settlement(db, m_id)
    return {
        "count": len(txns),
        "total": fmt(sum(t.amount_minor for t in txns)),
        "transactions": [txn_out(t, view="admin") for t in txns],
    }


class SettlementIn(BaseModel):
    merchant_code: str | None = None  # None = all merchants (one batch per merchant)


@router.post("/settlements", status_code=201)
def create_settlement(body: SettlementIn, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    m_id = None
    if body.merchant_code:
        m = db.scalar(select(Merchant).where(Merchant.merchant_code == body.merchant_code))
        if m is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Merchant not found")
        m_id = m.id
    try:
        batches = create_settlement_batches(db, admin=admin, merchant_id=m_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Duplicate settlement prevented: transaction already in a batch"
        ) from exc
    return [batch_out(b, with_items=True) for b in batches]


@router.get("/settlements")
def settlements(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [
        batch_out(b, with_items=True)
        for b in db.scalars(select(SettlementBatch).order_by(SettlementBatch.id.desc()))
    ]


# ------------------------------------------------------------------ ledger
@router.get("/ledger")
def ledger(
    q: str | None = None,
    account_type: str | None = None,
    _: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    stmt = select(LedgerEntry).outerjoin(Transaction, Transaction.id == LedgerEntry.transaction_id)
    if account_type:
        stmt = stmt.where(LedgerEntry.account_type == account_type)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                LedgerEntry.entry_ref.ilike(like),
                LedgerEntry.account_code.ilike(like),
                LedgerEntry.description.ilike(like),
                Transaction.reference.ilike(like),
            )
        )
    entries = list(db.scalars(stmt.order_by(LedgerEntry.id.desc()).limit(1000)))
    d, c = ledger_totals(db)
    bad = unbalanced_journals(db)
    return {
        "status": "BALANCED" if d == c and not bad else "UNBALANCED",
        "total_debit": fmt(d),
        "total_credit": fmt(c),
        "difference": fmt(d - c),
        "unbalanced_journals": bad,
        "entry_count": db.scalar(select(func.count(LedgerEntry.id))),
        "entries": [ledger_out(e) for e in entries],
    }


# ------------------------------------------------------------------ reconciliation
def rec_out(r: ReconciliationRun) -> dict:
    return {
        "reference": r.run_reference,
        "overall_status": r.overall_status,
        "transaction_status": r.transaction_status,
        "ledger_status": r.ledger_status,
        "settlement_status": r.settlement_status,
        "posted_txn_count": r.posted_txn_count,
        "posted_txn_total": fmt(r.posted_txn_total_minor),
        "ledger_debit_total": fmt(r.ledger_debit_total_minor),
        "ledger_credit_total": fmt(r.ledger_credit_total_minor),
        "settled_total": fmt(r.settled_total_minor),
        "issues": r.issues,
        "details": r.details,
        "created_at": iso(r.created_at),
    }


@router.post("/reconciliation", status_code=201)
def reconcile(admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    run = run_reconciliation(db, admin=admin)
    db.commit()
    return rec_out(run)


@router.get("/reconciliation")
def reconciliation_history(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [
        rec_out(r)
        for r in db.scalars(select(ReconciliationRun).order_by(ReconciliationRun.id.desc()).limit(50))
    ]

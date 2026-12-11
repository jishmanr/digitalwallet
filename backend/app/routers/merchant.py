from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    SETTLE_PENDING,
    TXN_FAILED,
    TXN_PENDING,
    TXN_POSTED,
    Customer,
    Merchant,
    PaymentCategory,
    SettlementBatch,
    Transaction,
    User,
)
from ..money import fmt
from ..security import require_role
from ..serializers import batch_out, txn_out

router = APIRouter(prefix="/api/merchant", tags=["merchant"])


def get_merchant(user: User = Depends(require_role("merchant"))) -> Merchant:
    if user.merchant is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No merchant profile")
    return user.merchant


def _sum(db, *where):
    return db.scalar(select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(*where)) or 0


@router.get("/dashboard")
def dashboard(m: Merchant = Depends(get_merchant), db: Session = Depends(get_db)):
    mine = Transaction.merchant_id == m.id
    counts = dict(
        db.execute(select(Transaction.status, func.count()).where(mine).group_by(Transaction.status)).all()
    )
    by_cat = db.execute(
        select(PaymentCategory.name, func.count(), func.coalesce(func.sum(Transaction.amount_minor), 0))
        .join(Transaction, Transaction.category_id == PaymentCategory.id)
        .where(mine, Transaction.status == TXN_POSTED)
        .group_by(PaymentCategory.name)
    ).all()
    settled = db.scalar(
        select(func.coalesce(func.sum(SettlementBatch.total_amount_minor), 0)).where(
            SettlementBatch.merchant_id == m.id
        )
    )
    recent = db.scalars(select(Transaction).where(mine).order_by(Transaction.id.desc()).limit(8))
    return {
        "merchant": {
            "name": m.name,
            "code": m.merchant_code,
            "location": m.location,
            "pos_status": m.pos_status,
        },
        "stats": {
            "total_incoming": sum(counts.values()),
            "successful": counts.get(TXN_POSTED, 0),
            "pending": counts.get(TXN_PENDING, 0),
            "failed": counts.get(TXN_FAILED, 0),
            "total_payable": fmt(m.payable_balance_minor),
            "pending_amount": fmt(_sum(db, mine, Transaction.status == TXN_PENDING)),
            "awaiting_settlement": fmt(_sum(db, mine, Transaction.settlement_status == SETTLE_PENDING)),
            "settled_simulated": fmt(settled),
        },
        "categories": [{"category": r[0], "count": r[1], "amount": fmt(r[2])} for r in by_cat],
        "recent_transactions": [txn_out(t, view="merchant") for t in recent],
    }


@router.get("/payments")
def payments(
    status_: str | None = Query(default=None, alias="status"),
    category: str | None = None,
    settlement: str | None = None,
    q: str | None = None,
    m: Merchant = Depends(get_merchant),
    db: Session = Depends(get_db),
):
    stmt = select(Transaction).where(Transaction.merchant_id == m.id)
    if status_:
        stmt = stmt.where(Transaction.status == status_)
    if settlement:
        stmt = stmt.where(Transaction.settlement_status == settlement)
    if category:
        stmt = stmt.join(PaymentCategory).where(PaymentCategory.code == category.upper())
    if q:
        stmt = stmt.join(Customer, Customer.id == Transaction.customer_id).where(
            Transaction.reference.ilike(f"%{q}%") | Customer.name.ilike(f"%{q}%")
        )
    return [txn_out(t, view="merchant") for t in db.scalars(stmt.order_by(Transaction.id.desc()).limit(500))]


@router.get("/settlements")
def settlements(m: Merchant = Depends(get_merchant), db: Session = Depends(get_db)):
    batches = db.scalars(
        select(SettlementBatch).where(SettlementBatch.merchant_id == m.id).order_by(SettlementBatch.id.desc())
    )
    return {
        "total_payable": fmt(m.payable_balance_minor),
        "awaiting_settlement": fmt(
            _sum(db, Transaction.merchant_id == m.id, Transaction.settlement_status == SETTLE_PENDING)
        ),
        "batches": [batch_out(b, with_items=True) for b in batches],
    }

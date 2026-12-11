from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    TXN_FAILED,
    TXN_PENDING,
    TXN_POSTED,
    Customer,
    Merchant,
    PaymentCategory,
    Transaction,
    User,
)
from ..money import fmt, parse_amount
from ..security import require_role
from ..serializers import merchant_brief, txn_out
from ..services import create_payment, pending_hold

router = APIRouter(prefix="/api/customer", tags=["customer"])
current_customer_user = require_role("customer")


def get_customer(user: User = Depends(current_customer_user)) -> Customer:
    if user.customer is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No customer profile")
    return user.customer


@router.get("/dashboard")
def dashboard(c: Customer = Depends(get_customer), db: Session = Depends(get_db)):
    counts = dict(
        db.execute(
            select(Transaction.status, func.count())
            .where(Transaction.customer_id == c.id)
            .group_by(Transaction.status)
        ).all()
    )
    spent = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
            Transaction.customer_id == c.id, Transaction.status == TXN_POSTED
        )
    )
    hold = pending_hold(db, c.wallet.id)
    recent = db.scalars(
        select(Transaction).where(Transaction.customer_id == c.id).order_by(Transaction.id.desc()).limit(5)
    )
    return {
        "customer": {
            "name": c.name,
            "mobile": c.mobile,
            "email": c.email,
            "kyc_level": c.kyc_level,
            "member_since": c.created_at.isoformat(),
        },
        "wallet": {
            "wallet_number": c.wallet.wallet_number,
            "currency": c.wallet.currency,
            "status": c.wallet.status,
            "balance": fmt(c.wallet.balance_minor),
            "pending_hold": fmt(hold),
            "available_balance": fmt(c.wallet.balance_minor - hold),
        },
        "stats": {
            "total_transactions": sum(counts.values()),
            "successful": counts.get(TXN_POSTED, 0),
            "pending": counts.get(TXN_PENDING, 0),
            "failed": counts.get(TXN_FAILED, 0),
            "total_spent": fmt(spent),
        },
        "recent_transactions": [txn_out(t, view="customer") for t in recent],
    }


@router.get("/merchants")
def merchants(_: Customer = Depends(get_customer), db: Session = Depends(get_db)):
    return [merchant_brief(m) for m in db.scalars(select(Merchant).order_by(Merchant.name))]


@router.get("/categories")
def categories(_: Customer = Depends(get_customer), db: Session = Depends(get_db)):
    return [
        {"code": c.code, "name": c.name}
        for c in db.scalars(
            select(PaymentCategory).where(PaymentCategory.is_active.is_(True)).order_by(PaymentCategory.id)
        )
    ]


class PaymentIn(BaseModel):
    merchant_code: str = Field(min_length=1, max_length=32)
    category_code: str = Field(min_length=1, max_length=16)
    amount: str | int | float | None = None
    note: str | None = Field(default=None, max_length=200)

    @field_validator("amount", mode="before")
    @classmethod
    def _amount(cls, v):
        parse_amount(v)  # raises ValueError -> 422 with message
        return v


@router.post("/payments", status_code=201)
def pay(
    body: PaymentIn,
    response: Response,
    c: Customer = Depends(get_customer),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, max_length=64),
):
    try:
        txn, created = create_payment(
            db,
            customer=c,
            merchant_code=body.merchant_code,
            category_code=body.category_code.upper(),
            amount_minor=parse_amount(body.amount),
            idempotency_key=idempotency_key,
            note=body.note,
        )
        db.commit()
    except IntegrityError:
        # Lost a race on the same idempotency key: return the original payment.
        db.rollback()
        txn = db.scalar(
            select(Transaction).where(
                Transaction.customer_id == c.id, Transaction.idempotency_key == idempotency_key
            )
        )
        if txn is None:
            raise
        created = False
    if not created:
        response.status_code = 200
    return {"duplicate": not created, "transaction": txn_out(txn, view="customer")}


@router.get("/transactions")
def transactions(
    status_: str | None = Query(default=None, alias="status"),
    category: str | None = None,
    q: str | None = None,
    c: Customer = Depends(get_customer),
    db: Session = Depends(get_db),
):
    stmt = select(Transaction).where(Transaction.customer_id == c.id)  # own transactions only
    if status_:
        stmt = stmt.where(Transaction.status == status_)
    if category:
        stmt = stmt.join(PaymentCategory).where(PaymentCategory.code == category.upper())
    if q:
        stmt = stmt.join(Merchant, Merchant.id == Transaction.merchant_id).where(
            Transaction.reference.ilike(f"%{q}%") | Merchant.name.ilike(f"%{q}%")
        )
    return [txn_out(t, view="customer") for t in db.scalars(stmt.order_by(Transaction.id.desc()).limit(500))]


@router.get("/transactions/{reference}")
def transaction_detail(reference: str, c: Customer = Depends(get_customer), db: Session = Depends(get_db)):
    t = db.scalar(
        select(Transaction).where(Transaction.reference == reference, Transaction.customer_id == c.id)
    )
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return txn_out(t, view="customer")

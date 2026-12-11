"""Explicit response shaping: never leak password hashes, idempotency keys or internal ids we don't need."""

from .models import LedgerEntry, Merchant, SettlementBatch, Transaction
from .money import fmt


def iso(dt):
    return dt.isoformat() if dt else None


def txn_out(t: Transaction, *, view: str) -> dict:
    data = {
        "id": t.id,
        "reference": t.reference,
        "amount": fmt(t.amount_minor),
        "amount_minor": t.amount_minor,
        "currency": t.currency,
        "category": t.category.name,
        "category_code": t.category.code,
        "status": t.status,
        "settlement_status": t.settlement_status,
        "settlement_batch": t.settlement_item.batch.batch_reference if t.settlement_item else None,
        "payment_method": "Simulated Payment",
        "failure_reason": t.failure_reason,
        "created_at": iso(t.created_at),
        "processed_at": iso(t.processed_at),
    }
    if view in ("customer", "admin"):
        data["merchant"] = {"name": t.merchant.name, "code": t.merchant.merchant_code}
    if view in ("merchant", "admin"):
        mobile = t.customer.mobile
        data["customer"] = {
            "name": t.customer.name,
            # merchants see a masked mobile number; admins see it in full
            "mobile": mobile if view == "admin" else f"{mobile[:4]}****{mobile[-4:]}",
        }
    if view == "admin":
        data["note"] = t.note
    return data


def merchant_brief(m: Merchant) -> dict:
    return {"code": m.merchant_code, "name": m.name, "location": m.location, "pos_status": m.pos_status}


def batch_out(b: SettlementBatch, with_items: bool = False) -> dict:
    data = {
        "id": b.id,
        "batch_reference": b.batch_reference,
        "merchant": {"name": b.merchant.name, "code": b.merchant.merchant_code},
        "total_amount": fmt(b.total_amount_minor),
        "total_amount_minor": b.total_amount_minor,
        "transaction_count": b.transaction_count,
        "currency": b.currency,
        "status": b.status,
        "created_at": iso(b.created_at),
    }
    if with_items:
        data["transactions"] = [
            {
                "reference": i.transaction.reference,
                "amount": fmt(i.amount_minor),
                "category": i.transaction.category.name,
                "created_at": iso(i.transaction.created_at),
            }
            for i in b.items
        ]
    return data


def ledger_out(e: LedgerEntry) -> dict:
    return {
        "id": e.id,
        "entry_ref": e.entry_ref,
        "journal_ref": e.journal_ref,
        "transaction_reference": e.transaction.reference if e.transaction else e.journal_ref,
        "account_code": e.account_code,
        "account_type": e.account_type,
        "side": e.entry_side,
        "debit": fmt(e.debit_minor),
        "credit": fmt(e.credit_minor),
        "debit_minor": e.debit_minor,
        "credit_minor": e.credit_minor,
        "currency": e.currency,
        "description": e.description,
        "created_at": iso(e.created_at),
    }

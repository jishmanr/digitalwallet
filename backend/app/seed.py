"""Creates tables and idempotently inserts the demo accounts. Run: python -m app.seed"""

from sqlalchemy import select, text

from .database import Base, SessionLocal, engine
from .models import Customer, Merchant, PaymentCategory, User, Wallet
from .security import hash_password
from .services import fund_wallet

DEMO_CUSTOMERS = [
    # mobile, pin, name, email, wallet, opening balance (minor units)
    ("+231770000001", "1234", "Demo Customer", "demo.customer@example.com", "WAL-231770000001", 5_000_000),
    ("+231770000002", "1234", "Grace Kollie", "grace.kollie@example.com", "WAL-231770000002", 2_500_000),
]
DEMO_MERCHANTS = [
    ("mer_demo_001", "1234", "Market Stall", "Waterside Market, Monrovia"),
    ("mer_demo_002", "1234", "Clean Water Depot", "Sinkor, Monrovia"),
]
DEMO_ADMIN = ("admin", "admin123", "Operations Admin")
CATEGORIES = [("FOOD", "Food"), ("WATER", "Water")]


def init_db():
    with engine.begin() as conn:
        # Serialise concurrent cold starts (serverless) while creating schema.
        conn.execute(text("SELECT pg_advisory_xact_lock(424242)"))
        Base.metadata.create_all(conn)
    seed()


def seed():
    with SessionLocal() as db, db.begin():
        db.execute(text("SELECT pg_advisory_xact_lock(424243)"))
        for code, name in CATEGORIES:
            if not db.scalar(select(PaymentCategory).where(PaymentCategory.code == code)):
                db.add(PaymentCategory(code=code, name=name))

        if not db.scalar(select(User).where(User.username == DEMO_ADMIN[0])):
            db.add(
                User(
                    username=DEMO_ADMIN[0],
                    password_hash=hash_password(DEMO_ADMIN[1]),
                    role="admin",
                    full_name=DEMO_ADMIN[2],
                )
            )

        for mobile, pin, name, email, wallet_no, opening in DEMO_CUSTOMERS:
            if db.scalar(select(User).where(User.username == mobile)):
                continue
            user = User(username=mobile, password_hash=hash_password(pin), role="customer", full_name=name)
            db.add(user)
            db.flush()
            cust = Customer(user_id=user.id, name=name, mobile=mobile, email=email)
            db.add(cust)
            db.flush()
            wallet = Wallet(customer_id=cust.id, wallet_number=wallet_no, balance_minor=0)
            db.add(wallet)
            db.flush()
            fund_wallet(db, wallet, opening)

        for code, pin, name, location in DEMO_MERCHANTS:
            if db.scalar(select(User).where(User.username == code)):
                continue
            user = User(username=code, password_hash=hash_password(pin), role="merchant", full_name=name)
            db.add(user)
            db.flush()
            db.add(Merchant(user_id=user.id, merchant_code=code, name=name, location=location))


if __name__ == "__main__":
    init_db()
    print("Database initialised and demo data seeded.")

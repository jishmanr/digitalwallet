import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/wallet_test")

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(engine)
    import app.main as m

    m._initialised = False
    with TestClient(app) as c:
        yield c


def login(client, role, ident, secret):
    r = client.post("/api/auth/login", json={"role": role, "identifier": ident, "secret": secret})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def cust(client):
    return login(client, "customer", "+231770000001", "1234")


@pytest.fixture(scope="session")
def merch(client):
    return login(client, "merchant", "mer_demo_001", "1234")


@pytest.fixture(scope="session")
def admin(client):
    return login(client, "admin", "admin", "admin123")

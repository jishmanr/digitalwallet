"""Covers the 17 testing scenarios from the assignment plus duplicate/edge cases."""

import uuid

from conftest import login


def pay(client, h, amount, cat="FOOD", merchant="mer_demo_001", key=None):
    return client.post(
        "/api/customer/payments",
        headers={**h, "Idempotency-Key": key or str(uuid.uuid4())},
        json={"merchant_code": merchant, "category_code": cat, "amount": amount},
    )


def test_logins_and_landing(client, cust, merch, admin):
    for h, landing in (
        (cust, "/customer/dashboard"),
        (merch, "/merchant/dashboard"),
        (admin, "/admin/dashboard"),
    ):
        assert client.get("/api/auth/me", headers=h).json()["landing"] == landing


def test_invalid_login(client):
    r = client.post(
        "/api/auth/login", json={"role": "customer", "identifier": "+231770000001", "secret": "9999"}
    )
    assert r.status_code == 401 and "Invalid credentials" in r.json()["detail"]
    # right credentials, wrong portal
    r = client.post("/api/auth/login", json={"role": "admin", "identifier": "mer_demo_001", "secret": "1234"})
    assert r.status_code == 401


def test_access_control(client, cust, merch):
    assert client.get("/api/admin/dashboard", headers=cust).status_code == 403
    assert client.get("/api/admin/dashboard", headers=merch).status_code == 403
    assert client.get("/api/merchant/dashboard", headers=cust).status_code == 403
    assert client.get("/api/customer/dashboard", headers=merch).status_code == 403
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.get("/api/admin/dashboard", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert (
        client.post(
            "/api/admin/transactions/1/process", headers=merch, json={"outcome": "SUCCESS"}
        ).status_code
        == 403
    )


def test_invalid_amounts(client, cust):
    for bad in ["", None, "0", "-5", "abc", "NaN", "1e400", "10.123", "99999999"]:
        r = pay(client, cust, bad)
        assert r.status_code in (400, 422), (bad, r.text)
    r = pay(client, cust, "10", cat="FUEL")
    assert r.status_code == 400


def test_full_workflow(client, cust, merch, admin):
    start = client.get("/api/customer/dashboard", headers=cust).json()["wallet"]
    assert start["balance"] == "50000.00"

    food = pay(client, cust, "100")
    water = pay(client, cust, "25.50", cat="WATER")
    assert food.status_code == 201 and water.status_code == 201
    food, water = food.json()["transaction"], water.json()["transaction"]
    assert food["status"] == water["status"] == "PROVIDER_PENDING"

    # pending does not change balance or payable
    d = client.get("/api/customer/dashboard", headers=cust).json()
    assert d["wallet"]["balance"] == "50000.00" and d["wallet"]["available_balance"] == "49874.50"
    assert d["stats"]["pending"] == 2
    md = client.get("/api/merchant/dashboard", headers=merch).json()
    assert md["stats"]["total_payable"] == "0.00" and md["stats"]["pending"] == 2
    incoming = client.get("/api/merchant/payments", headers=merch).json()
    assert incoming[0]["customer"]["name"] == "Demo Customer" and "****" in incoming[0]["customer"]["mobile"]

    # admin success
    r = client.post(
        f"/api/admin/transactions/{food['id']}/process", headers=admin, json={"outcome": "SUCCESS"}
    )
    assert r.status_code == 200 and r.json()["status"] == "LEDGER_POSTED"
    # duplicate processing rejected
    r = client.post(
        f"/api/admin/transactions/{food['id']}/process", headers=admin, json={"outcome": "SUCCESS"}
    )
    assert r.status_code == 409
    r = client.post(
        f"/api/admin/transactions/{food['id']}/process", headers=admin, json={"outcome": "FAILED"}
    )
    assert r.status_code == 409
    # admin failure
    r = client.post(
        f"/api/admin/transactions/{water['id']}/process", headers=admin, json={"outcome": "FAILED"}
    )
    assert r.json()["status"] == "FAILED"

    d = client.get("/api/customer/dashboard", headers=cust).json()
    assert d["wallet"]["balance"] == "49900.00" and d["wallet"]["available_balance"] == "49900.00"
    md = client.get("/api/merchant/dashboard", headers=merch).json()
    assert md["stats"]["total_payable"] == "100.00"  # failed payment did not increase it

    led = client.get("/api/admin/ledger", headers=admin).json()
    assert led["status"] == "BALANCED"
    txn_lines = [e for e in led["entries"] if e["transaction_reference"] == food["reference"]]
    assert sorted((e["debit"], e["credit"]) for e in txn_lines) == [("0.00", "100.00"), ("100.00", "0.00")]
    assert not [e for e in led["entries"] if e["transaction_reference"] == water["reference"]]

    # settlement
    prev = client.get("/api/admin/settlements/eligible", headers=admin).json()
    assert prev["count"] == 1 and prev["total"] == "100.00"
    r = client.post("/api/admin/settlements", headers=admin, json={})
    assert r.status_code == 201
    batch = r.json()[0]
    assert batch["status"] == "SETTLEMENT_SIMULATED_ONLY" and batch["total_amount"] == "100.00"
    assert [t["reference"] for t in batch["transactions"]] == [food["reference"]]
    # duplicate settlement prevented
    assert client.post("/api/admin/settlements", headers=admin, json={}).status_code == 409

    ms = client.get("/api/merchant/settlements", headers=merch).json()
    assert ms["batches"][0]["batch_reference"] == batch["batch_reference"]
    mp = client.get("/api/merchant/payments", headers=merch).json()
    posted = next(p for p in mp if p["reference"] == food["reference"])
    assert (
        posted["settlement_status"] == "SETTLEMENT_SIMULATED_ONLY"
        and posted["settlement_batch"] == batch["batch_reference"]
    )

    rec = client.post("/api/admin/reconciliation", headers=admin).json()
    assert rec["overall_status"] == "RECONCILED", rec["issues"]
    assert (rec["transaction_status"], rec["ledger_status"], rec["settlement_status"]) == (
        "MATCHED",
        "BALANCED",
        "SIMULATED_ONLY",
    )


def test_idempotent_payment(client, cust):
    key = str(uuid.uuid4())
    a = pay(client, cust, "5", key=key)
    b = pay(client, cust, "5", key=key)
    assert a.status_code == 201 and b.status_code == 200
    assert (
        a.json()["transaction"]["reference"] == b.json()["transaction"]["reference"] and b.json()["duplicate"]
    )


def test_overspend_including_pending(client):
    h = login(client, "customer", "+231770000002", "1234")
    assert pay(client, h, "25000").status_code == 201
    r = pay(client, h, "0.01")
    assert r.status_code == 400 and "Insufficient" in r.json()["detail"]


def test_customer_isolation(client, cust):
    h2 = login(client, "customer", "+231770000002", "1234")
    ref = client.get("/api/customer/transactions", headers=h2).json()[0]["reference"]
    assert client.get(f"/api/customer/transactions/{ref}", headers=cust).status_code == 404
    assert all(t["reference"] != ref for t in client.get("/api/customer/transactions", headers=cust).json())


WHERE_DEMO = "WHERE merchant_code = 'mer_demo_001'"


def test_reconciliation_detects_tampering(client, admin):
    from sqlalchemy import text

    from app.database import engine

    with engine.begin() as c:
        c.execute(
            text(f"UPDATE merchants SET payable_balance_minor = payable_balance_minor + 1 {WHERE_DEMO}")
        )
    rec = client.post("/api/admin/reconciliation", headers=admin).json()
    assert rec["overall_status"] == "MISMATCH" and rec["ledger_status"] == "UNBALANCED"
    assert any(i["reference"] == "mer_demo_001" for i in rec["issues"])
    with engine.begin() as c:
        c.execute(
            text(f"UPDATE merchants SET payable_balance_minor = payable_balance_minor - 1 {WHERE_DEMO}")
        )

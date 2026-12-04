import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Используем изолированную БД для автотестов
tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
tmp_db.close()
os.environ["DB_PATH"] = tmp_db.name

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402


@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    yield


client = TestClient(app)


def test_health_and_seed_accounts():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    acc_res = client.get("/api/accounts")
    assert acc_res.status_code == 200
    accounts = acc_res.json()
    assert len(accounts) >= 4


def test_transfer_with_idempotency_and_fee():
    accounts = client.get("/api/accounts").json()
    rub_accounts = [a for a in accounts if a["currency"] == "RUB"]
    src, dst = rub_accounts[0], rub_accounts[1]

    payload = {
        "from_account": src["account_number"],
        "to_account": dst["account_number"],
        "amount": "1000.00",
        "description": "Тестовый перевод",
        "idempotency_key": "test-idem-key-001",
    }
    r1 = client.post("/api/transfers", json=payload)
    assert r1.status_code == 201
    tx1 = r1.json()
    assert tx1["status"] == "COMPLETED"
    assert tx1["fee"] == "5.00"

    # Повторный запрос с тем же idempotency_key не должен списывать средства дважды
    r2 = client.post("/api/transfers", json=payload)
    assert r2.status_code == 201
    assert r2.json()["tx_uuid"] == tx1["tx_uuid"]


def test_antifraud_high_value_flagging():
    accounts = client.get("/api/accounts").json()
    rub_accounts = [a for a in accounts if a["currency"] == "RUB"]
    # Счёт ООО «ТехноФин Сервис» имеет 1 500 000.00 RUB
    src = [a for a in rub_accounts if float(a["balance"]) >= 1000000][0]
    dst = [a for a in rub_accounts if a["account_number"] != src["account_number"]][0]

    r = client.post(
        "/api/transfers",
        json={
            "from_account": src["account_number"],
            "to_account": dst["account_number"],
            "amount": "700000.00",
            "description": "Крупный перевод свыше 600 000 руб.",
            "idempotency_key": "test-aml-001",
        },
    )
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "PENDING_REVIEW"
    assert data["risk_score"] >= 70

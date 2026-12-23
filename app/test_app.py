import app as api

client = api.app.test_client()
PAYMENT = {"upi_id": "test@upi", "amount": 100}


def test_health():
    assert client.get("/health").status_code == 200


def test_payment_success(monkeypatch):
    monkeypatch.setattr(api, "FAILURE_RATE", 0)
    assert client.post("/pay", json=PAYMENT).status_code == 200


def test_negative_amount_rejected():
    res = client.post("/pay", json={"upi_id": "test@upi", "amount": -5})
    assert res.status_code == 400


def test_failure_switch(monkeypatch):
    monkeypatch.setattr(api, "FAILURE_RATE", 1)
    assert client.post("/pay", json=PAYMENT).status_code == 500

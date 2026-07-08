from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PAYLOAD = {
    "cash": 300000,
    "gold": [{"grams": 20, "karat": 22}],
    "silver_grams": 0,
    "business_inventory": 100000,
    "liabilities": 50000,
    "gold_rate_per_gram": 20000,
    "silver_rate_per_gram": 250,
    "currency": "PKR",
}


def test_health():
    assert client.get("/api/health").json()["service"] == "nisab"


def test_calculate():
    resp = client.post("/api/calculate", json=PAYLOAD)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # 300k + (20g×22/24×20000=366,666.67) + 100k − 50k = 716,666.67
    assert body["net_wealth"] == 716666.67
    assert body["meets_nisab"] is True
    assert body["zakat_due"] == round(716666.6666 * 0.025, 2)


def test_calculate_validation():
    bad = dict(PAYLOAD, gold_rate_per_gram=0)
    assert client.post("/api/calculate", json=bad).status_code == 422


def test_bad_karat_rejected():
    bad = dict(PAYLOAD, gold=[{"grams": 10, "karat": 23}])
    resp = client.post("/api/calculate", json=bad)
    assert resp.status_code == 400
    assert "karat" in resp.json()["detail"].lower()


def test_pdf_export():
    resp = client.post("/api/pdf", json=PAYLOAD)
    assert resp.status_code == 200
    assert resp.content[:5] == b"%PDF-"
    assert len(resp.content) > 1500

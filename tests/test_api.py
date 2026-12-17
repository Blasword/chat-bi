"""FastAPI 接口测试：用 TestClient，不调真实模型（/api/ask 被 monkeypatch）。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def test_health_lists_tables():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert "orders" in body["tables"]
    assert body["tables"]["orders"] > 1000


def test_schema_contains_orders():
    body = client.get("/api/schema").json()
    assert "orders(" in body["schema"]
    assert "orders" in body["tables"]


def test_ask_rejects_empty_and_long_question():
    assert client.post("/api/ask", json={"question": "   "}).status_code == 400
    assert client.post("/api/ask", json={"question": "x" * 501}).status_code == 400


def test_ask_returns_json_result(monkeypatch):
    monkeypatch.setattr(
        main,
        "ask",
        lambda question: {
            "ok": True,
            "question": question,
            "columns": ["n"],
            "rows": [[5000]],
            "row_count": 1,
            "truncated": False,
        },
    )
    response = client.post("/api/ask", json={"question": "一共有多少订单？"})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["rows"] == [[5000]]

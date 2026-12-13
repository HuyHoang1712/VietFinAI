import pytest
from fastapi.testclient import TestClient

from vietfin_ai.api.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "demo.db")) as api:
        yield api


@pytest.mark.parametrize(
    "question",
    [
        "Tôi đã chi bao nhiêu tháng 5/2026?",
        " TỔNG  CHI TIÊU tháng 05/2026 là bao nhiêu? ",
    ],
)
def test_expenses_exclude_salary(client, question):
    response = client.post("/ask", json={"question": question})
    assert response.status_code == 200
    result = response.json()
    assert result["source"] == "synthetic_demo"
    assert result["month"] == "2026-05"
    assert result["total_vnd"] == 255000
    assert result["by_category_vnd"] == {"Ăn uống": 135000, "Đi lại": 120000}
    assert "255.000 đồng" in result["answer"]


def test_missing_month(client):
    result = client.post("/ask", json={"question": "Chi tháng 1/2025"}).json()
    assert result["total_vnd"] is None
    assert result["by_category_vnd"] == {}


@pytest.mark.parametrize(
    "question",
    [
        "Chi tháng 13/2026",
        "Lãi suất chính thức?",
        "Chi tháng 5/2026 OR 1=1",
        "",
        "x" * 161,
    ],
)
def test_unsupported_requests(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422

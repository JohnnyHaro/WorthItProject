"""Check the HTTP contract used by the local browser app."""

import pytest
from fastapi.testclient import TestClient

import finance
from main import app

client = TestClient(app)


def test_post_evaluate_serializes_money_as_text():
    """API-01. Return a complete analysis with exact currency strings."""
    response = client.post(
        "/api/evaluate",
        json={
            "profile": {
                "income": "150.30",
                "expenses": "100.10",
                "minimum_debt_payment": "0.10",
                "checking": "50.10",
                "savings": "0",
            },
            "purchase": {"name": "Books", "price": "50.10"},
        },
    )
    assert response.status_code == 200
    assert response.json()["discretionary_income"] == "50.10"
    assert response.json()["checking_after_purchase"] == "0.00"
    assert response.json()["status"] == "fits_plan"


def test_post_evaluate_returns_validation_error_without_analysis():
    """API-02. Invalid purchase data yields a field error and no result."""
    response = client.post(
        "/api/evaluate",
        json={"profile": {}, "purchase": {"name": "Books", "price": "zero"}},
    )
    assert response.status_code == 422
    assert response.json() == {
        "field": "purchase.price",
        "message": "Enter an amount from 0.00 to 999999999.99 with up to two decimal places.",
    }


def test_post_evaluate_reports_missing_profile_object():
    """API-03. An incomplete request receives a controlled validation response."""
    response = client.post("/api/evaluate", json={"purchase": {"name": "Books", "price": "3.00"}})
    assert response.status_code == 422
    assert response.json()["field"] == "profile"


@pytest.mark.parametrize(
    "goal, expected_status",
    [(None, 200), ({"name": "Emergency fund", "target": "1000", "contribution": "50"}, 422)],
    ids=["without-goal", "with-goal"],
)
def test_post_evaluate_requires_savings_only_with_a_goal(goal, expected_status):
    response = client.post(
        "/api/evaluate",
        json={
            "profile": {
                "income": "2000",
                "expenses": "1600",
                "minimum_debt_payment": "100",
                "checking": "400",
            },
            "purchase": {"name": "Books", "price": "80"},
            "goal": goal,
        },
    )
    assert response.status_code == expected_status
    payload = response.json()
    if goal is None:
        assert payload["status"] == "fits_plan"
        assert payload["goal"] is None
    else:
        assert payload["field"] == "profile.savings"


@pytest.mark.parametrize(
    "draw, expense, cost, checking, monthly, answer, if_wait, if_buy",
    [
        pytest.param(0, "Oil change needed", "70.00", "260.00", "100.00", "Neither", "240.00", "100.00", id="oil-change"),
        pytest.param(1, "Flat tire replacement", "212.00", "118.00", "-42.00", "Monthly budget", "138.00", "0.00", id="flat-tire"),
        pytest.param(2, "Doctor’s physical visit copay", "20.00", "310.00", "150.00", "Neither", "240.00", "150.00", id="doctor-copay"),
    ],
)
def test_what_if_backpack_draws(monkeypatch, draw, expense, cost, checking, monthly, answer, if_wait, if_buy):
    """Each fixed draw reduces both limits and projects the optional goal."""
    monkeypatch.setattr(finance, "choice", lambda expenses: expenses[draw])
    response = client.post(
        "/api/what-if",
        json={
            "profile": {
                "income": "2500",
                "expenses": "2030",
                "minimum_debt_payment": "120",
                "checking": "510",
                "savings": "600",
            },
            "purchase": {"name": "Backpack", "price": "180"},
            "goal": {"name": "Next semester’s books", "target": "1400", "contribution": "240"},
        },
    )
    assert response.status_code == 200
    result = response.json()
    assert result["expense"] == expense
    assert result["cost"] == cost
    assert result["checking_after_purchase"] == checking
    assert result["monthly_after_purchase"] == monthly
    assert result["answer"] == answer
    assert result["goal"]["contribution_before_purchase"] == if_wait
    assert result["goal"]["contribution_after_purchase"] == if_buy


@pytest.mark.parametrize(
    "checking, income, answer",
    [
        pytest.param("120", "120", "Neither", id="zero-still-fits"),
        pytest.param("119.99", "120", "Checking", id="checking-one-cent-over"),
        pytest.param("120", "119.99", "Monthly budget", id="monthly-one-cent-over"),
        pytest.param("119.99", "119.99", "Both", id="both-one-cent-over"),
        pytest.param("10", "10", "Both", id="surprise-alone-exceeds-both"),
    ],
)
def test_what_if_picks_answer_without_savings_goal(monkeypatch, checking, income, answer):
    monkeypatch.setattr(finance, "choice", lambda expenses: expenses[2])
    payload = {
        "profile": {"income": income, "expenses": "0", "minimum_debt_payment": "0", "checking": checking},
        "purchase": {"name": "Headphones", "price": "100"},
    }

    original = client.post("/api/evaluate", json=payload).json()
    response = client.post("/api/what-if", json=payload)

    assert response.status_code == 200
    assert response.json()["answer"] == answer
    assert response.json()["goal"] is None
    assert client.post("/api/evaluate", json=payload).json() == original


def test_what_if_rejects_invalid_purchase():
    response = client.post(
        "/api/what-if", json={"profile": {}, "purchase": {"name": "Headphones", "price": "0"}}
    )
    assert response.status_code == 422
    assert response.json()["field"] == "purchase.price"

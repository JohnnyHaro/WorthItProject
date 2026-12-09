"""Verify that the optional AI request stays separate from purchase evaluation."""

import json

import httpx2
import pytest
from fastapi.testclient import TestClient

from main import app

ORIGIN = "http://127.0.0.1:5173"
PAYLOAD = {
    "profile": {
        "income": "2500",
        "expenses": "2030",
        "minimum_debt_payment": "120",
        "checking": "510",
        "savings": "600",
        "total_debt": "1800",
    },
    "purchase": {"name": "A personal purchase name", "price": "180"},
    "goal": {"name": "A personal savings goal", "target": "1400", "contribution": "240"},
}


@pytest.fixture
def client():
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        yield client


def model_response(text: str) -> dict:
    return {
        "status": "completed",
        "output": [
            {"type": "reasoning"},
            {"type": "message", "content": [{"type": "output_text", "text": text}]},
        ],
    }


def reject_network(*args, **kwargs):
    pytest.fail("No request to OpenAI was expected")


def test_purchase_evaluation_works_without_an_api_key(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("explanations.httpx2.post", reject_network)
    result = client.post("/api/evaluate", json=PAYLOAD)
    assert result.status_code == 200
    assert result.json()["status"] == "reduces_savings"
    assert result.json()["goal"]["contribution_after_purchase"] == "170.00"
    explanation = client.post("/api/explain", json=PAYLOAD)
    assert explanation.status_code == 503
    assert "API key" in explanation.json()["detail"]


def test_ai_receives_only_outcome_facts_and_returns_only_prose(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-testing")
    narrative = "This purchase fits your monthly budget. It leaves less to put toward your savings goal."
    calls = []

    def send(url, *, headers, json, timeout):
        calls.append(url)
        assert headers["Authorization"] == "Bearer fake-key-for-testing"
        assert timeout == 8.0
        assert json["store"] is False
        assert json["model"] == "gpt-6-luna"
        assert json["input"] == expected_facts
        return httpx2.Response(200, json=model_response(narrative), request=httpx2.Request("POST", url))

    expected_facts = json.dumps({
        "verdict": "reduces_savings",
        "checking_limit_exceeded": False,
        "monthly_budget_limit_exceeded": False,
        "savings_goal_active": True,
        "purchase_reduces_goal_contribution": True,
        "goal_contribution_already_short": False,
    })
    monkeypatch.setattr("explanations.httpx2.post", send)
    original = client.post("/api/evaluate", json=PAYLOAD).json()
    assert not calls
    reply = client.post("/api/explain", json=PAYLOAD)
    assert reply.status_code == 200
    assert reply.json() == {"explanation": narrative}
    assert calls == ["https://api.openai.com/v1/responses"]
    assert client.post("/api/evaluate", json=PAYLOAD).json() == original


@pytest.mark.parametrize("failure", ["timeout", "quota", "incomplete", "refusal", "invented amount"])
def test_ai_failure_leaves_purchase_evaluation_available(client, monkeypatch, failure):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-testing")

    def send(url, **kwargs):
        if failure == "timeout":
            raise httpx2.ReadTimeout("provider detail")
        if failure == "quota":
            return httpx2.Response(429, text="provider detail", request=httpx2.Request("POST", url))
        payload = {
            "incomplete": {"status": "incomplete", "output": []},
            "refusal": {
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "Refused"}]}],
            },
            "invented amount": model_response("You have an extra $500 to spend."),
        }[failure]
        return httpx2.Response(200, json=payload, request=httpx2.Request("POST", url))

    monkeypatch.setattr("explanations.httpx2.post", send)
    reply = client.post("/api/explain", json=PAYLOAD)
    assert reply.status_code == 503
    assert reply.json() == {"detail": "The AI explanation is unavailable right now. Try again in a moment."}
    assert client.post("/api/evaluate", json=PAYLOAD).json()["status"] == "reduces_savings"


def test_ai_requests_require_the_local_browser_origin(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-testing")
    monkeypatch.setattr("explanations.httpx2.post", reject_network)
    reply = client.post("/api/explain", headers={"Origin": "https://example.test"}, json=PAYLOAD)
    assert reply.status_code == 403


def test_invalid_purchase_is_rejected_before_requesting_an_explanation(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-testing")
    monkeypatch.setattr("explanations.httpx2.post", reject_network)
    reply = client.post(
        "/api/explain", json={**PAYLOAD, "purchase": {"name": "Example", "price": "0"}}
    )
    assert reply.status_code == 422
    assert reply.json()["field"] == "purchase.price"

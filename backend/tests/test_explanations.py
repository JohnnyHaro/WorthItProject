"""Test the optional Ollama explanation without running a model."""

from json import loads

import httpx2
import pytest
from fastapi.testclient import TestClient

import explanations
from main import app

ORIGIN = "http://127.0.0.1:5173"
OLLAMA_URL = "http://127.0.0.1:11434/v1/chat/completions"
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


def model_response(text):
    return {"choices": [{"message": {"content": text}}]}


def reject_network(*args, **kwargs):
    pytest.fail("The app should not request an explanation here")


def test_purchase_evaluation_works_without_ollama(client, monkeypatch):
    monkeypatch.setattr(explanations.httpx2, "post", reject_network)

    result = client.post("/api/evaluate", json=PAYLOAD)

    assert result.status_code == 200
    assert result.json()["status"] == "reduces_savings"
    assert result.json()["goal"]["contribution_after_purchase"] == "170.00"


def test_ollama_receives_only_outcome_facts(client, monkeypatch):
    monkeypatch.setattr(explanations, "OLLAMA_CHAT_URL", OLLAMA_URL)
    monkeypatch.setattr(explanations, "MODEL", "llama3.2")
    narrative = "This purchase fits your monthly budget. It leaves less to put toward your savings goal."
    calls = []

    expected_facts = {
        "verdict": "reduces_savings",
        "checking_limit_exceeded": False,
        "monthly_budget_limit_exceeded": False,
        "savings_goal_active": True,
        "purchase_reduces_goal_contribution": True,
        "goal_contribution_already_short": False,
    }

    def send(url, *, json, timeout):
        calls.append(url)
        assert json["model"] == "llama3.2"
        assert json["stream"] is False
        assert timeout == 15.0
        facts = json["messages"][1]
        assert facts["role"] == "user"
        # The model sees only the verdict and flags, never the submitted names or amounts.
        assert loads(facts["content"]) == expected_facts
        return httpx2.Response(
            200, json=model_response(narrative), request=httpx2.Request("POST", url)
        )

    monkeypatch.setattr(explanations.httpx2, "post", send)
    original = client.post("/api/evaluate", json=PAYLOAD).json()

    reply = client.post("/api/explain", json=PAYLOAD)

    assert reply.status_code == 200
    assert reply.json() == {"explanation": narrative}
    assert calls == [OLLAMA_URL]
    assert client.post("/api/evaluate", json=PAYLOAD).json() == original


@pytest.mark.parametrize("failure", ["offline", "timeout", "http-error", "missing-text", "invented-amount"])
def test_ollama_failure_leaves_purchase_evaluation_available(client, monkeypatch, failure):
    def send(url, **kwargs):
        if failure == "offline":
            raise httpx2.ConnectError("Ollama is stopped")
        if failure == "timeout":
            raise httpx2.ReadTimeout("Ollama did not respond")
        request = httpx2.Request("POST", url)
        if failure == "http-error":
            return httpx2.Response(500, request=request)
        payload = {"choices": []}
        if failure == "invented-amount":
            payload = model_response("You have an extra $500 to spend.")
        return httpx2.Response(200, json=payload, request=request)

    monkeypatch.setattr(explanations.httpx2, "post", send)
    original = client.post("/api/evaluate", json=PAYLOAD).json()

    reply = client.post("/api/explain", json=PAYLOAD)

    assert reply.status_code == 503
    assert reply.json() == {"detail": "The AI explanation is unavailable right now. Try again in a moment."}
    assert client.post("/api/evaluate", json=PAYLOAD).json() == original


def test_explanation_requests_require_the_local_browser_origin(client, monkeypatch):
    monkeypatch.setattr(explanations.httpx2, "post", reject_network)

    reply = client.post("/api/explain", headers={"Origin": "https://example.test"}, json=PAYLOAD)

    assert reply.status_code == 403


def test_invalid_purchase_is_rejected_before_requesting_an_explanation(client, monkeypatch):
    monkeypatch.setattr(explanations.httpx2, "post", reject_network)

    reply = client.post(
        "/api/explain", json={**PAYLOAD, "purchase": {"name": "Example", "price": "0"}}
    )

    assert reply.status_code == 422
    assert reply.json()["field"] == "purchase.price"

"""Optional wording for an already-calculated purchase result via local Ollama."""

import json
import os
import unicodedata

import httpx2

OLLAMA_CHAT_URL = os.environ.get(
    "WORTHIT_OLLAMA_URL", "http://127.0.0.1:11434/v1/chat/completions"
)
MODEL = os.environ.get("WORTHIT_OLLAMA_MODEL", "llama3.2")

INSTRUCTIONS = (
    "You are a warm, supportive, and friendly financial helper. "
    "Explain the trade-off in this purchase check in two to four short, encouraging, plain-English sentences. "
    "Use a kind, conversational tone without lecturing or judging, and rely only on the supplied facts. "
    "Mention a checking or monthly budget limit if it is exceeded, and explain any effect on the active goal. "
    "If the savings contribution was already short, keep that separate from the effect of the purchase. "
    "Refer to the item as 'this purchase'. Spell out any numbers as words. "
    "Do not use digits, currency symbols, advice about what to choose, headings, or Markdown."
)


class ExplanationUnavailable(RuntimeError):
    """The optional explanation could not be generated."""


def outcome_facts(result: dict) -> dict:
    goal = result["goal"]
    return {
        "verdict": result["status"],
        "checking_limit_exceeded": result["checking_after_purchase"].startswith("-"),
        "monthly_budget_limit_exceeded": result["monthly_after_purchase"].startswith("-"),
        "savings_goal_active": goal is not None,
        "purchase_reduces_goal_contribution": bool(
            goal and goal["purchase_contribution_reduction"] != "0.00"
        ),
        "goal_contribution_already_short": bool(
            goal and goal["existing_contribution_shortfall"] != "0.00"
        ),
    }


def response_text(payload: dict) -> str:
    choices = payload.get("choices") or []
    if not choices:
        raise ValueError("Empty explanation response")
    message = choices[0].get("message") or {}
    text = message.get("content")
    if not isinstance(text, str):
        raise ValueError("Missing explanation text")

    text = " ".join(text.split())
    if not 0 < len(text) <= 500 or any(
        char.isnumeric() or unicodedata.category(char) == "Sc" for char in text
    ):
        raise ValueError(f"Unexpected explanation: {text!r}")
    return text


def generate_explanation(result: dict) -> str:
    try:
        response = httpx2.post(
            OLLAMA_CHAT_URL,
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": INSTRUCTIONS},
                    {"role": "user", "content": json.dumps(outcome_facts(result))},
                ],
                "stream": False,
                "options": {
                    "temperature": 0.2,
                    "num_predict": 120,
                },
            },
            timeout=15.0,
        )
        response.raise_for_status()
        return response_text(response.json())
    except (httpx2.HTTPError, KeyError, TypeError, ValueError) as exc:
        print("Ollama explain error:", repr(exc))
        raise ExplanationUnavailable(
            "The AI explanation is unavailable right now. Try again in a moment."
        ) from None

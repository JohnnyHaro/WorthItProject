"""Check that local sessions and saved financial profiles stay account-specific."""

from contextlib import closing
import sqlite3

import pytest
from fastapi.testclient import TestClient

from accounts import COOKIE
from main import app

ORIGIN = "http://127.0.0.1:5173"
ACCOUNT = "/api/account"
EMAIL = "tester@example.test"
PASSWORD = "fictional passphrase for testing"
PROFILE = {
    "income": "2000",
    "expenses": "1650",
    "minimum_debt_payment": "100",
    "checking": "400",
    "savings": "450",
    "total_debt": "1200",
}
GOAL = {"name": " Emergency fund ", "target": "1000", "contribution": "100"}


@pytest.fixture
def account_setup(tmp_path, monkeypatch):
    path = tmp_path / "accounts.sqlite3"
    monkeypatch.setenv("WORTHIT_DB_PATH", str(path))
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        yield client, path


def credentials(email=EMAIL, password=PASSWORD):
    return {"email": email, "password": password}


def account_header(email=EMAIL):
    return {"X-WorthIt-Account": email}


def test_guest_can_use_worthit_without_creating_a_database(account_setup):
    client, path = account_setup
    assert client.get(ACCOUNT).json() == {"email": None, "has_profile": False}
    assert not path.exists()
    response = client.post("/api/evaluate", json={
        "profile": PROFILE, "purchase": {"name": "Headphones", "price": "80"}, "goal": GOAL,
    })
    assert response.status_code == 200
    assert response.json()["status"] == "fits_plan"
    assert not path.exists()


def test_sign_up_hashes_passwords_and_rejects_duplicates(account_setup):
    client, path = account_setup
    assert client.post(ACCOUNT + "/signup", json=credentials(password="too short")).status_code == 422
    created = client.post(ACCOUNT + "/signup", json=credentials(" Tester@Example.Test "))
    assert created.status_code == 201
    assert created.json() == {"email": EMAIL, "has_profile": False}
    cookie = created.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert created.headers["Cache-Control"] == "no-store"

    with closing(sqlite3.connect(path)) as db:
        password_hash = db.execute("SELECT password_hash FROM users").fetchone()[0]
        assert password_hash.startswith("$argon2id$")
        assert PASSWORD not in password_hash
    assert client.post(ACCOUNT + "/signup", json=credentials(EMAIL.upper())).status_code == 409
    assert client.get(ACCOUNT).json()["email"] == EMAIL


def test_sign_in_and_out_invalidate_the_server_session(account_setup):
    client, _ = account_setup
    assert client.post(ACCOUNT + "/signup", json=credentials()).status_code == 201
    original_cookie = client.cookies.get(COOKIE)
    assert client.post(ACCOUNT + "/signout", headers=account_header()).status_code == 204
    assert client.get(ACCOUNT).json()["email"] is None
    assert client.get(ACCOUNT, headers={"Cookie": f"{COOKIE}={original_cookie}"}).json()["email"] is None

    assert client.post(ACCOUNT + "/signin", json=credentials(password="different password")).status_code == 401
    assert client.post(ACCOUNT + "/signin", json=credentials()).status_code == 200
    assert client.cookies.get(COOKIE) != original_cookie
    assert client.get(ACCOUNT).json()["email"] == EMAIL


def test_profile_is_validated_and_replaced_for_the_same_account(account_setup):
    client, _ = account_setup
    assert client.post(ACCOUNT + "/signup", json=credentials()).status_code == 201
    headers = account_header()
    assert client.get(ACCOUNT + "/profile", headers=headers).status_code == 404
    assert client.put(ACCOUNT + "/profile", headers=headers, json={
        "profile": PROFILE, "goal": GOAL, "purchase": {"name": "Headphones", "price": "80"},
    }).status_code == 204

    saved = client.get(ACCOUNT + "/profile", headers=headers).json()
    assert set(saved) == {"profile", "goal"}
    assert saved["profile"]["savings"] == "450.00"
    assert saved["goal"] == {"name": "Emergency fund", "target": "1000.00", "contribution": "100.00"}

    invalid = client.put(ACCOUNT + "/profile", headers=headers, json={
        "profile": {**PROFILE, "checking": "-1"}, "goal": None,
    })
    assert invalid.status_code == 422
    assert invalid.json()["field"] == "profile.checking"
    assert client.get(ACCOUNT + "/profile", headers=headers).json() == saved

    assert client.put(ACCOUNT + "/profile", headers=headers, json={
        "profile": {**PROFILE, "checking": "550"}, "goal": None,
    }).status_code == 204
    replaced = client.get(ACCOUNT + "/profile", headers=headers).json()
    assert replaced["profile"]["checking"] == "550.00"
    assert replaced["profile"]["savings"] == ""
    assert replaced["goal"] is None


def test_saved_profiles_are_isolated_after_switching_accounts(account_setup):
    client, path = account_setup
    assert client.post(ACCOUNT + "/signup", json=credentials()).status_code == 201
    assert client.put(ACCOUNT + "/profile", headers=account_header(), json={"profile": PROFILE}).status_code == 204
    assert client.post(ACCOUNT + "/signout", headers=account_header()).status_code == 204
    assert client.get(ACCOUNT + "/profile", headers=account_header()).status_code == 401

    second_email = "second@example.test"
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as other:
        assert other.post(ACCOUNT + "/signup", json=credentials(second_email)).status_code == 201
        assert other.get(ACCOUNT + "/profile", headers=account_header()).status_code == 401
        assert other.get(ACCOUNT + "/profile", headers=account_header(second_email)).status_code == 404
        assert other.put(ACCOUNT + "/profile", headers=account_header(second_email), json={
            "profile": {**PROFILE, "income": "3000"},
        }).status_code == 204

    assert client.post(ACCOUNT + "/signin", json=credentials()).json()["has_profile"]
    assert client.get(ACCOUNT + "/profile", headers=account_header()).json()["profile"]["income"] == "2000.00"
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 2


def test_account_writes_require_same_browser_origin(account_setup):
    client, path = account_setup
    forbidden = client.post(ACCOUNT + "/signup", headers={"Origin": "https://example.test"}, json=credentials())
    assert forbidden.status_code == 403
    assert not path.exists()


def test_expired_sessions_cannot_load_a_profile(account_setup):
    client, path = account_setup
    assert client.post(ACCOUNT + "/signup", json=credentials()).status_code == 201
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE sessions SET expires_at = 0")
    assert client.get(ACCOUNT).json()["email"] is None
    assert client.get(ACCOUNT + "/profile", headers=account_header()).status_code == 401

"""Local accounts and one saved financial profile per user."""

import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from pydantic import BaseModel, Field, SecretStr

from finance import display_money, money, name

COOKIE = "worthit_session"
ACCOUNT_PATH = "/api/account"
SESSION_SECONDS = 12 * 60 * 60
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
DEFAULT_DATABASE = Path(__file__).resolve().parent / ".worthit" / "accounts.sqlite3"
PASSWORD_HASH = PasswordHash.recommended()
DUMMY_HASH = PASSWORD_HASH.hash(secrets.token_urlsafe(24))
EMAIL_FORMAT = re.compile(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    payload TEXT NOT NULL
);
"""


def check_local_request(request: Request, response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    if request.url.hostname not in LOCAL_HOSTS:
        raise HTTPException(403, "Open WorthIt on this computer to use this feature.")

    # The frontend proxies the API at the same origin. Require that origin on writes.
    origin = request.headers.get("Origin")
    expected_origin = f"{request.url.scheme}://{request.url.netloc}"
    if (request.method != "GET" or origin is not None) and origin != expected_origin:
        raise HTTPException(403, "Open WorthIt at its local browser address and try again.")


router = APIRouter(prefix=ACCOUNT_PATH, dependencies=[Depends(check_local_request)])


class Credentials(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)


class FinancialProfile(BaseModel):
    profile: dict[str, str]
    goal: dict[str, str] | None = None


@contextmanager
def database():
    path = Path(os.environ.get("WORTHIT_DB_PATH", DEFAULT_DATABASE))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        yield db


def cookie_hash(request: Request) -> str | None:
    token = request.cookies.get(COOKIE)
    return sha256(token.encode()).hexdigest() if token else None


def session_user(db: sqlite3.Connection, token_hash: str) -> sqlite3.Row | None:
    return db.execute(
        """SELECT users.id, users.email, profiles.payload
           FROM sessions JOIN users ON users.id = sessions.user_id
           LEFT JOIN profiles ON profiles.user_id = users.id
           WHERE sessions.token_hash = ? AND sessions.expires_at > ?""",
        (token_hash, int(time.time())),
    ).fetchone()


def require_user(db: sqlite3.Connection, request: Request) -> sqlite3.Row:
    token_hash = cookie_hash(request)
    user = session_user(db, token_hash) if token_hash else None
    # Keep an account panel left open in an older tab tied to the account it showed.
    if user is None or request.headers.get("X-WorthIt-Account") != user["email"]:
        raise HTTPException(401, "Your account changed or your session ended. Sign in again.")
    return user


def create_session(db: sqlite3.Connection, request: Request, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires_at <= ? OR token_hash = ?", (now, cookie_hash(request)))
    db.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (sha256(token.encode()).hexdigest(), user_id, now + SESSION_SECONDS),
    )
    return token


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        COOKIE, token, max_age=SESSION_SECONDS, path=ACCOUNT_PATH,
        httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )


def normalize_profile(data: FinancialProfile) -> dict:
    profile = {
        key: display_money(money(data.profile.get(key), f"profile.{key}"))
        for key in ("income", "expenses", "minimum_debt_payment", "checking")
    }
    debt = data.profile.get("total_debt", "").strip()
    profile["total_debt"] = display_money(money(debt, "profile.total_debt")) if debt else ""
    profile["savings"] = ""
    goal = None
    if data.goal is not None:
        profile["savings"] = display_money(money(data.profile.get("savings"), "profile.savings"))
        goal = {
            "name": name(data.goal.get("name"), "goal.name"),
            "target": display_money(money(data.goal.get("target"), "goal.target", positive=True)),
            "contribution": display_money(money(data.goal.get("contribution"), "goal.contribution")),
        }
    return {"profile": profile, "goal": goal}


@router.get("")
def account_status(request: Request) -> dict:
    user = None
    token_hash = cookie_hash(request)
    if token_hash:
        with database() as db:
            user = session_user(db, token_hash)
    return {
        "email": user["email"] if user else None,
        "has_profile": user is not None and user["payload"] is not None,
    }


@router.post("/signup", status_code=201)
def sign_up(data: Credentials, request: Request, response: Response) -> dict:
    email = data.email.strip().lower()
    if not email.isascii() or not EMAIL_FORMAT.fullmatch(email):
        raise HTTPException(422, "Enter a valid email address.")
    password = data.password.get_secret_value()
    if len(password) < 15:
        raise HTTPException(422, "Use a password with at least 15 characters.")
    password_hash = PASSWORD_HASH.hash(password)

    with database() as db:
        inserted = db.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?) ON CONFLICT(email) DO NOTHING",
            (email, password_hash),
        )
        if inserted.rowcount != 1:
            raise HTTPException(409, "An account with this email already exists on this computer.")
        token = create_session(db, request, inserted.lastrowid)

    set_session_cookie(response, request, token)
    return {"email": email, "has_profile": False}


@router.post("/signin")
def sign_in(data: Credentials, request: Request, response: Response) -> dict:
    with database() as db:
        user = db.execute(
            """SELECT users.id, users.email, users.password_hash, profiles.user_id AS saved_user_id
               FROM users LEFT JOIN profiles ON profiles.user_id = users.id WHERE users.email = ?""",
            (data.email.strip().lower(),),
        ).fetchone()
        stored_hash = user["password_hash"] if user else DUMMY_HASH
        if not PASSWORD_HASH.verify(data.password.get_secret_value(), stored_hash) or user is None:
            raise HTTPException(401, "The email or password is incorrect.")
        token = create_session(db, request, user["id"])

    set_session_cookie(response, request, token)
    return {"email": user["email"], "has_profile": user["saved_user_id"] is not None}


@router.post("/signout", status_code=204)
def sign_out(request: Request, response: Response) -> None:
    if token_hash := cookie_hash(request):
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            require_user(db, request)
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
    response.delete_cookie(COOKIE, path=ACCOUNT_PATH, httponly=True, samesite="strict")


@router.get("/profile")
def load_profile(request: Request) -> dict:
    with database() as db:
        user = require_user(db, request)
    if user["payload"] is None:
        raise HTTPException(404, "This account has no saved profile yet.")
    return json.loads(user["payload"])


@router.put("/profile", status_code=204)
def save_profile(data: FinancialProfile, request: Request) -> None:
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        user = require_user(db, request)
        payload = json.dumps(normalize_profile(data))
        db.execute(
            """INSERT INTO profiles (user_id, payload) VALUES (?, ?)
               ON CONFLICT(user_id) DO UPDATE SET payload = excluded.payload""",
            (user["id"], payload),
        )

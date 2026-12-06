"""Handler-level tests with a fake database (no network, no real SQL)."""

import hashlib
import importlib
import json
import os
import sys

import azure.functions as func
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared import auth  # noqa: E402


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k, v in {"DB_HOST": "h", "DB_NAME": "n", "DB_USER": "u", "DB_PASS": "p"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("TOKEN_SECRET", raising=False)


class FakeDB:
    """Records SQL; answers fetch_all from a list of canned responses."""

    def __init__(self, fetch_results=None, rowcount=1):
        self.fetch_results = list(fetch_results or [])
        self.rowcount = rowcount
        self.executed = []
        self.fetched = []

    def fetch_all(self, sql, params=()):
        self.fetched.append((sql, params))
        return self.fetch_results.pop(0) if self.fetch_results else []

    def execute(self, sql, params=()):
        self.executed.append((sql, params))
        return self.rowcount


def load(name, monkeypatch, db):
    module = importlib.import_module(f"{name}")
    monkeypatch.setattr(module, "AzureSQLDB", lambda: db)
    return module


def request(method, url, body=None, user=None, params=None):
    headers = {"Content-Type": "application/json"}
    if user:
        headers["Authorization"] = f"Bearer {auth.issue_token(user)}"
    return func.HttpRequest(
        method=method, url=url, headers=headers, params=params or {},
        body=json.dumps(body).encode() if body is not None else b"",
    )


def body_of(resp):
    return json.loads(resp.get_body())


# ---- attempts ---------------------------------------------------------------

def test_attempts_require_token(monkeypatch):
    mod = load("attempts", monkeypatch, FakeDB())
    # Old-style X-Username header must no longer work
    req = func.HttpRequest(method="GET", url="/api/attempts", headers={"X-Username": "harry"},
                           params={"username": "harry"}, body=b"")
    assert mod.main(req).status_code == 401


def test_attempt_number_is_automatic_when_blank(monkeypatch):
    db = FakeDB(fetch_results=[[{"max_attempt": 3}]])
    mod = load("attempts", monkeypatch, db)
    resp = mod.main(request("POST", "/api/attempts", user="harry",
                            body={"rid": 7, "mode": "Lead", "result": "Sent", "attemptNo": ""}))
    assert resp.status_code == 201
    assert body_of(resp)["attempt_no"] == 4
    inserted = db.executed[0][1]
    assert inserted[0] == "harry" and inserted[3] == 4


def test_attempt_user_comes_from_token_not_body(monkeypatch):
    db = FakeDB(fetch_results=[[{"max_attempt": None}]])
    mod = load("attempts", monkeypatch, db)
    mod.main(request("POST", "/api/attempts", user="harry",
                     body={"rid": 7, "mode": "Lead", "result": "Sent", "username": "buddy"}))
    assert db.executed[0][1][0] == "harry"


def test_attempt_number_too_low_rejected(monkeypatch):
    db = FakeDB(fetch_results=[[{"max_attempt": 3}]])
    mod = load("attempts", monkeypatch, db)
    resp = mod.main(request("POST", "/api/attempts", user="harry",
                            body={"rid": 7, "mode": "Lead", "result": "Sent", "attemptNo": 2}))
    assert resp.status_code == 400
    assert db.executed == []


def test_get_attempts_uses_token_user(monkeypatch):
    db = FakeDB(fetch_results=[[{"RID": 1, "Date_column": __import__("datetime").date(2026, 12, 6)}]])
    mod = load("attempts", monkeypatch, db)
    resp = mod.main(request("GET", "/api/attempts", user="harry", params={
        "username": "buddy", "company": "Urban Climb", "suburb": "Blackburn",
        "location": "5", "type_column": "Sport"}))
    assert resp.status_code == 200
    assert body_of(resp)["attempts"][0]["Date_column"] == "2026-12-06"
    assert db.fetched[0][1][0] == "harry"


def test_server_errors_do_not_leak_details(monkeypatch):
    class Boom(FakeDB):
        def fetch_all(self, sql, params=()):
            raise RuntimeError("SECRET connection string details")

    mod = load("attempts", monkeypatch, Boom())
    resp = mod.main(request("POST", "/api/attempts", user="harry",
                            body={"rid": 7, "mode": "Lead", "result": "Sent"}))
    assert resp.status_code == 500
    assert "SECRET" not in resp.get_body().decode()


# ---- routes -----------------------------------------------------------------

def test_wall_reset_archives_location(monkeypatch):
    db = FakeDB(rowcount=6)
    mod = load("routes", monkeypatch, db)
    resp = mod.main(request("POST", "/api/routes", user="harry", body={
        "action": "archive_location", "company": "Urban Climb", "suburb": "Blackburn",
        "location": "12", "type_column": "Boulder"}))
    assert resp.status_code == 200
    assert body_of(resp)["archived"] == 6
    sql, params = db.executed[0]
    assert "Existing = 0" in sql and params == ("Urban Climb", "Blackburn", "12", "Boulder")


def test_new_route_gets_creation_date(monkeypatch):
    db = FakeDB(fetch_results=[[{"GS": "Urban Climb Bouldering"}]])
    mod = load("routes", monkeypatch, db)
    resp = mod.main(request("POST", "/api/routes", user="harry", body={
        "action": "add", "routes": [{"companyName": "Urban Climb", "suburb": "Blackburn",
                                     "location": "12", "type_column": "Boulder",
                                     "grade": "Yellow", "colour": "Red"}]}))
    assert resp.status_code == 201
    assert db.executed[0][1][0]  # CreationDate filled in


def test_routes_require_token(monkeypatch):
    mod = load("routes", monkeypatch, FakeDB())
    req = func.HttpRequest(method="GET", url="/api/routes", headers={}, params={}, body=b"")
    assert mod.main(req).status_code == 401


# ---- login / register -------------------------------------------------------

def _legacy(pw, salt="s4lt"):
    return f"{salt}:{hashlib.sha256((pw + salt).encode()).hexdigest()}"


def test_login_returns_token_and_upgrades_legacy_hash(monkeypatch):
    db = FakeDB(fetch_results=[[{"Username": "harry", "Pass": _legacy("pw"), "FirstName": "H",
                                 "LastName": "D", "Email": "", "Access": "Regular"}]])
    mod = load("login_user", monkeypatch, db)
    resp = mod.main(request("POST", "/api/login_user", body={"username": "harry", "password": "pw"}))
    assert resp.status_code == 200
    data = body_of(resp)
    assert auth.verify_token(data["token"]) == "harry"
    assert "Pass" not in json.dumps(data)
    assert db.executed and db.executed[0][1][0].startswith("pbkdf2_sha256$")


@pytest.mark.parametrize("rows,password", [([], "pw"), (None, "wrong")])
def test_login_failures_share_one_message(monkeypatch, rows, password):
    user_row = [{"Username": "harry", "Pass": _legacy("pw"), "FirstName": "", "LastName": "",
                 "Email": "", "Access": "Regular"}]
    db = FakeDB(fetch_results=[rows if rows is not None else user_row])
    mod = load("login_user", monkeypatch, db)
    resp = mod.main(request("POST", "/api/login_user", body={"username": "harry", "password": password}))
    assert resp.status_code == 401
    assert body_of(resp)["error"] == "Invalid username or password"


def test_register_stores_pbkdf2_hash(monkeypatch):
    db = FakeDB(fetch_results=[[]])
    mod = load("register_users", monkeypatch, db)
    resp = mod.main(request("POST", "/api/register_users",
                            body={"username": "buddy", "password": "longenough"}))
    assert resp.status_code == 201
    assert db.executed[0][1][1].startswith("pbkdf2_sha256$")


# ---- reference data ---------------------------------------------------------

def test_reference_data_is_public(monkeypatch):
    db = FakeDB(fetch_results=[[{"Mode_column": "Lead"}]])
    mod = load("misc_additions", monkeypatch, db)
    req = func.HttpRequest(method="GET", url="/api/misc_additions", headers={},
                           params={"entity": "mode"}, body=b"")
    assert mod.main(req).status_code == 200


def test_adding_reference_data_requires_token(monkeypatch):
    mod = load("misc_additions", monkeypatch, FakeDB())
    req = func.HttpRequest(method="POST", url="/api/misc_additions", headers={},
                           params={}, body=b'{"entity": "colour"}')
    assert mod.main(req).status_code == 401

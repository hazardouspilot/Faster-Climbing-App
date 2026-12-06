import hashlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymssql  # noqa: E402

from shared import auth, passwords  # noqa: E402
from shared.db_pymssql import CONNECT_RETRY_DELAYS, AzureSQLDB  # noqa: E402


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("DB_HOST", "h")
    monkeypatch.setenv("DB_NAME", "n")
    monkeypatch.setenv("DB_USER", "u")
    monkeypatch.setenv("DB_PASS", "p")
    monkeypatch.delenv("TOKEN_SECRET", raising=False)


class FakeReq:
    def __init__(self, headers):
        self.headers = headers


# ---- tokens ---------------------------------------------------------------

def test_token_round_trip():
    token = auth.issue_token("harry")
    assert auth.verify_token(token) == "harry"
    assert auth.get_username(FakeReq({"Authorization": f"Bearer {token}"})) == "harry"


def test_tampered_payload_rejected():
    token = auth.issue_token("harry")
    payload, sig = token.split(".")
    forged = auth._b64encode(json.dumps({"sub": "buddy", "exp": 9999999999}).encode())
    assert auth.verify_token(f"{forged}.{sig}") is None


def test_expired_token_rejected():
    token = auth.issue_token("harry", now=1_000)
    assert auth.verify_token(token, now=1_000 + auth.TOKEN_TTL_SECONDS + 1) is None


def test_token_from_other_secret_rejected(monkeypatch):
    token = auth.issue_token("harry")
    monkeypatch.setenv("TOKEN_SECRET", "different")
    assert auth.verify_token(token) is None


@pytest.mark.parametrize("header", [{}, {"Authorization": "harry"}, {"Authorization": "Bearer junk"},
                                    {"X-Username": "harry"}])
def test_missing_or_bad_auth_header(header):
    assert auth.get_username(FakeReq(header)) is None


# ---- passwords ------------------------------------------------------------

def test_new_hash_verifies():
    stored = passwords.hash_password("s3cret!")
    assert stored.startswith("pbkdf2_sha256$")
    assert passwords.verify_password("s3cret!", stored) == (True, False)
    assert passwords.verify_password("wrong", stored) == (False, False)


def test_legacy_hash_verifies_and_requests_rehash():
    salt = "abc123"
    legacy = f"{salt}:{hashlib.sha256(('pw' + salt).encode()).hexdigest()}"
    assert passwords.verify_password("pw", legacy) == (True, True)
    assert passwords.verify_password("nope", legacy) == (False, False)


@pytest.mark.parametrize("stored", ["", None, "garbage", "pbkdf2_sha256$x$y"])
def test_malformed_hash_rejected(stored):
    assert passwords.verify_password("pw", stored) == (False, False)


# ---- DB connect retry (serverless auto-pause) -----------------------------

class FakeConn:
    def close(self):
        pass


def test_connect_retries_while_database_resumes():
    calls, sleeps = [], []

    def connect(**kwargs):
        calls.append(kwargs)
        if len(calls) < 3:
            raise pymssql.OperationalError(40613, b"Database is not currently available")
        return FakeConn()

    db = AzureSQLDB(connect=connect, sleep=sleeps.append)
    with db.get_connection() as conn:
        assert isinstance(conn, FakeConn)
    assert len(calls) == 3
    assert sleeps == list(CONNECT_RETRY_DELAYS[:2])


def test_connect_gives_up_after_all_retries():
    sleeps = []

    def connect(**kwargs):
        raise pymssql.OperationalError(40613, b"still paused")

    db = AzureSQLDB(connect=connect, sleep=sleeps.append)
    with pytest.raises(pymssql.OperationalError):
        with db.get_connection():
            pass
    assert sleeps == list(CONNECT_RETRY_DELAYS)


@pytest.mark.parametrize("host,server,port", [
    ("myserver.database.windows.net", "myserver.database.windows.net", "1433"),
    ("myserver.database.windows.net,1433", "myserver.database.windows.net", "1433"),
    ("myserver.database.windows.net,14330", "myserver.database.windows.net", "14330"),
])
def test_db_host_formats(monkeypatch, host, server, port):
    monkeypatch.setenv("DB_HOST", host)
    seen = {}

    def connect(**kwargs):
        seen.update(kwargs)
        return FakeConn()

    with AzureSQLDB(connect=connect, sleep=lambda s: None).get_connection():
        pass
    assert (seen["server"], seen["port"]) == (server, port)


def test_non_transient_errors_are_not_retried():
    sleeps = []

    def connect(**kwargs):
        raise ValueError("bad config")

    db = AzureSQLDB(connect=connect, sleep=sleeps.append)
    with pytest.raises(ValueError):
        with db.get_connection():
            pass
    assert sleeps == []

"""Signed session tokens.

A token is ``<base64url(json payload)>.<base64url(HMAC-SHA256 signature)>``.
The API identifies the user ONLY from a valid token in the
``Authorization: Bearer <token>`` header. Usernames sent in headers, query
params or bodies are never trusted.

Signing key: the TOKEN_SECRET app setting. If that isn't set (the current
live Function App doesn't have it yet), a key is derived from DB_PASS so the
app keeps working without an Azure config change. v3 moves this to Key Vault.
"""

import base64
import hashlib
import hmac
import json
import os
import time

TOKEN_TTL_SECONDS = 90 * 24 * 3600  # stay logged in on your phone for ~3 months


def _secret() -> bytes:
    secret = os.environ.get("TOKEN_SECRET")
    if secret:
        return secret.encode()
    db_pass = os.environ.get("DB_PASS")
    if not db_pass:
        raise RuntimeError("TOKEN_SECRET (or DB_PASS) must be set to sign tokens")
    return hashlib.sha256(b"climbing-app-token-v1:" + db_pass.encode()).digest()


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload_b64: str) -> str:
    return _b64encode(hmac.new(_secret(), payload_b64.encode(), hashlib.sha256).digest())


def issue_token(username: str, now: float = None) -> str:
    issued = int(time.time() if now is None else now)
    payload = {"sub": username, "iat": issued, "exp": issued + TOKEN_TTL_SECONDS}
    payload_b64 = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    return f"{payload_b64}.{_sign(payload_b64)}"


def verify_token(token: str, now: float = None):
    """Return the username if the token is valid and unexpired, else None."""
    if not token or token.count(".") != 1:
        return None
    payload_b64, signature = token.split(".")
    if not hmac.compare_digest(signature, _sign(payload_b64)):
        return None
    try:
        payload = json.loads(_b64decode(payload_b64))
    except (ValueError, UnicodeDecodeError):
        return None
    current = time.time() if now is None else now
    if not isinstance(payload.get("exp"), int) or payload["exp"] < current:
        return None
    username = payload.get("sub")
    return username if isinstance(username, str) and username else None


def get_username(req) -> str:
    """Username from the request's bearer token, or None."""
    header = req.headers.get("Authorization") or ""
    if not header.startswith("Bearer "):
        return None
    return verify_token(header[len("Bearer "):].strip())

"""Password hashing (stdlib only, no extra dependencies).

New format:    pbkdf2_sha256$<iterations>$<salt>$<hex digest>
Legacy format: <salt>:<sha256(password + salt) hex>   (single SHA-256 round)

Legacy hashes still verify, and the caller should re-hash on successful
login (``needs_rehash``) so accounts upgrade transparently.
"""

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 310_000  # OWASP guidance for PBKDF2-HMAC-SHA256


def _pbkdf2(password: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    return f"{ALGORITHM}${ITERATIONS}${salt}${_pbkdf2(password, salt, ITERATIONS)}"


def verify_password(password: str, stored: str):
    """Return (matches, needs_rehash)."""
    if not stored:
        return False, False

    if stored.startswith(ALGORITHM + "$"):
        try:
            _, iterations, salt, digest = stored.split("$")
            iterations = int(iterations)
        except ValueError:
            return False, False
        ok = hmac.compare_digest(_pbkdf2(password, salt, iterations), digest)
        return ok, ok and iterations < ITERATIONS

    if ":" in stored:  # legacy salt:sha256
        salt, digest = stored.split(":", 1)
        ok = hmac.compare_digest(hashlib.sha256((password + salt).encode()).hexdigest(), digest)
        return ok, ok

    return False, False

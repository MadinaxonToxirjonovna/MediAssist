"""
Authentication primitives — no external dependencies (portable).

- Password hashing via PBKDF2-HMAC-SHA256 (stdlib hashlib).
- Stateless signed tokens (HMAC-SHA256), JWT-like but dependency-free.
- The signing secret is read from APP_SECRET env var, else generated once
  and persisted next to the SQLite DB so tokens survive restarts.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from backend.database import DB_PATH

_PBKDF2_ITERATIONS = 200_000
_TOKEN_TTL_SECONDS = 30 * 24 * 3600  # 30 days

_SECRET_PATH = DB_PATH.parent / "secret.key"


def _get_secret() -> bytes:
    env = os.environ.get("APP_SECRET", "").strip()
    if env:
        return env.encode("utf-8")
    if _SECRET_PATH.exists():
        return _SECRET_PATH.read_bytes()
    _SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_bytes(32)
    _SECRET_PATH.write_bytes(secret)
    return secret


# ---------- Password hashing ----------


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), _PBKDF2_ITERATIONS
    )
    return hmac.compare_digest(dk.hex(), dk_hex)


# ---------- Tokens ----------


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def make_token(user_id: int, email: str, role: str) -> str:
    payload = {
        "uid": user_id,
        "email": email,
        "role": role,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    body = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _b64url(hmac.new(_get_secret(), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_token(token: str) -> dict | None:
    try:
        body, sig = token.split(".", 1)
    except ValueError:
        return None
    expected = _b64url(
        hmac.new(_get_secret(), body.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(_b64url_decode(body))
    except Exception:  # noqa: BLE001
        return None
    if payload.get("exp") and time.time() > payload["exp"]:
        return None
    return payload

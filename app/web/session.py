"""Signed-cookie sessions (no server-side session store, so it works on serverless hosts)."""
import base64
import hashlib
import hmac
import os
import secrets
import time

COOKIE_NAME = "fitagent_session"
MAX_AGE_SECONDS = 60 * 60 * 24 * 30
_dev_secret = secrets.token_bytes(32)


def _secret():
    explicit = os.getenv("FITAGENT_SESSION_SECRET")
    if explicit:
        return explicit.encode()
    encryption_key = os.getenv("FITAGENT_ENCRYPTION_KEY")
    if encryption_key:  # derive a separate key so the two secrets aren't used interchangeably
        return hashlib.sha256(b"fitagent-session:" + encryption_key.encode()).digest()
    if os.getenv("VERCEL") or os.getenv("DATABASE_URL"):
        raise RuntimeError("Set FITAGENT_SESSION_SECRET (or FITAGENT_ENCRYPTION_KEY) for deployed sessions.")
    return _dev_secret  # local dev only: sessions reset when the server restarts


def _sign(payload):
    return base64.urlsafe_b64encode(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def create_token(user_id, now=None):
    expires = int((now or time.time()) + MAX_AGE_SECONDS)
    payload = f"{user_id}.{expires}"
    return f"{payload}.{_sign(payload)}"


def read_token(token, now=None):
    """Return the user id for a valid, unexpired token, else None."""
    try:
        user_id, expires, signature = token.rsplit(".", 2)
        if not hmac.compare_digest(signature, _sign(f"{user_id}.{expires}")):
            return None
        if int(expires) < (now or time.time()):
            return None
        return user_id
    except (ValueError, AttributeError):
        return None

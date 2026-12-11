import asyncio
import hashlib
import hmac
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings
from app.utils.helpers import AppError

# ---------- passwords (bcrypt is CPU bound -> run in a thread) ----------

async def hash_password(password: str) -> str:
    return (await asyncio.to_thread(bcrypt.hashpw, password.encode(), bcrypt.gensalt())).decode()


async def check_password(password: str, hashed: str) -> bool:
    try:
        return await asyncio.to_thread(bcrypt.checkpw, password.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False


# ---------- JWT ----------

def create_token(kind: str, user_id, device_id=None, platform="web", version=0) -> str:
    now = datetime.now(timezone.utc)
    life = timedelta(minutes=settings.ACCESS_TOKEN_LIFETIME) if kind == "access" \
        else timedelta(days=settings.REFRESH_TOKEN_LIFETIME)
    payload = {
        "user_id": str(user_id), "device_id": str(device_id) if device_id else None,
        "platform": platform, "type": kind, "ver": version,
        "iat": now, "exp": now + life, "jti": str(uuid.uuid4()),
        "iss": settings.JWT_ISSUER, "aud": settings.JWT_AUDIENCE,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, kind: str) -> dict | None:
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM],
            audience=settings.JWT_AUDIENCE, issuer=settings.JWT_ISSUER,
            options={"require": ["exp", "iat", "jti", "type"]},
        )
    except jwt.PyJWTError:
        return None
    return payload if payload["type"] == kind else None


# ---------- CSRF (double-submit cookie, HMAC signed) ----------

CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "x-csrf-token"
CSRF_MAX_AGE = 3600


def _sign(msg: str) -> str:
    return hmac.new(settings.CSRF_SECRET_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()


def generate_csrf_token() -> str:
    msg = f"{int(time.time())}.{secrets.token_urlsafe(32)}"
    return f"{msg}.{_sign(msg)}"


def validate_csrf(cookie: str | None, header: str | None) -> None:
    if not cookie or not header:
        raise AppError("CSRF token missing", "FORBIDDEN")
    if not hmac.compare_digest(cookie, header):
        raise AppError("Invalid CSRF token", "FORBIDDEN")
    try:
        ts, nonce, sig = cookie.split(".", 2)
        age = int(time.time()) - int(ts)
    except ValueError:
        raise AppError("Invalid CSRF token", "FORBIDDEN")
    if age < 0 or age > CSRF_MAX_AGE:
        raise AppError("CSRF token expired", "FORBIDDEN")
    if not hmac.compare_digest(sig, _sign(f"{ts}.{nonce}")):
        raise AppError("Invalid CSRF signature", "FORBIDDEN")

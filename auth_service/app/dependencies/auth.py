from dataclasses import dataclass

from redis.exceptions import RedisError
from sqlalchemy import select
from starlette.requests import HTTPConnection

from app.core.database import session_scope
from app.core.security import decode_token
from app.models.user import User
from app.services import token_service as tokens
from app.utils.helpers import AppError, parse_uuid


@dataclass
class AuthContext:
    user: User
    device_id: str | None
    platform: str | None


async def verify_access_token(token: str) -> dict:
    """JWT + blacklist + token-version checks (no DB). Shared by queries and the subscription."""
    payload = decode_token(token, "access")
    if not payload:
        raise AppError("Invalid or expired token", "UNAUTHENTICATED")
    try:
        if await tokens.is_blacklisted(payload["jti"]):
            raise AppError("Token revoked. Please login again.", "UNAUTHENTICATED")
        if payload.get("ver", 0) != await tokens.get_version(payload.get("user_id")):
            raise AppError("Session revoked. Please login again.", "UNAUTHENTICATED")
    except RedisError:
        raise AppError("Authentication service temporarily unavailable", "UNAVAILABLE")
    if not payload.get("user_id"):
        raise AppError("Invalid token payload", "UNAUTHENTICATED")
    return payload


async def authenticate(conn: HTTPConnection) -> AuthContext:
    header = conn.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError("Invalid authorization header", "UNAUTHENTICATED")
    payload = await verify_access_token(token.strip())
    async with session_scope() as db:
        user = (await db.execute(select(User).where(
            User.id == parse_uuid(payload["user_id"]), User.is_deleted.is_(False), User.is_active.is_(True)
        ))).scalar_one_or_none()
    if not user:
        raise AppError("User not found or inactive", "UNAUTHENTICATED")
    return AuthContext(user, payload.get("device_id"), payload.get("platform"))

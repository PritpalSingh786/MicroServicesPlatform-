import jwt
from asgiref.sync import markcoroutinefunction
from django.conf import settings
from redis.exceptions import RedisError

from gateway.utils.logger import get_logger
from gateway.utils.redis_client import get_redis

log = get_logger("auth")


async def verify_access_token(token: str) -> dict | None:
    """Signature + expiry + the same Redis revocation checks auth_service does (blacklist, token version)."""
    try:
        p = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM], audience=settings.JWT_AUDIENCE,
                       issuer=settings.JWT_ISSUER, options={"require": ["exp", "iat", "jti", "type"]})
    except jwt.PyJWTError:
        return None
    if p.get("type") != "access" or not p.get("user_id"):
        return None
    try:
        r = get_redis()
        if await r.exists(f"token-blacklist:{p['jti']}"):
            return None
        if p.get("ver", 0) != int(await r.get(f"token-version:{p['user_id']}") or 0):
            return None
    except RedisError:
        log.warning("redis unavailable: treating token as invalid")
        return None
    return {"user_id": p["user_id"], "device_id": p.get("device_id"), "platform": p.get("platform"), "jti": p["jti"]}


class AuthenticationMiddleware:
    """Sets request.auth (dict or None). Never rejects by itself: public operations stay public;
    downstream services enforce operation-level authorization."""
    async_capable, sync_capable = True, False

    def __init__(self, get_response):
        self.get_response = get_response
        markcoroutinefunction(self)

    async def __call__(self, request):
        request.auth = None
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer" and token:
            request.auth = await verify_access_token(token.strip())
        return await self.get_response(request)

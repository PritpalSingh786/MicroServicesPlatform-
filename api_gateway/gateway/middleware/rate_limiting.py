from asgiref.sync import markcoroutinefunction
from django.conf import settings
from django.http import JsonResponse
from redis.exceptions import RedisError

from gateway.middleware.logging import client_ip
from gateway.utils.logger import get_logger
from gateway.utils.redis_client import get_redis

log = get_logger("ratelimit")


class RateLimitMiddleware:
    """Per-IP fixed window on the gateway GraphQL HTTP entry points. Fails open if Redis is down."""
    async_capable, sync_capable = True, False

    def __init__(self, get_response):
        self.get_response = get_response
        markcoroutinefunction(self)

    async def __call__(self, request):
        if request.method == "POST" and request.path in ("/", "/graphql", "/graphql/"):
            key = f"gw-rl:{client_ip(request)}"
            try:
                r = get_redis()
                count = await r.incr(key)
                if count == 1:
                    await r.expire(key, 60)
                if count > settings.RATE_LIMIT_PER_MINUTE:
                    resp = JsonResponse({"errors": [{"message": "Too many requests", "extensions": {"code": "RATE_LIMITED"}}]}, status=429)
                    resp["Retry-After"] = str(await r.ttl(key))
                    return resp
            except RedisError:
                log.warning("redis unavailable, rate limit skipped")
        return await self.get_response(request)

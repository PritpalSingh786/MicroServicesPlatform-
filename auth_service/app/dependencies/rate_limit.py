from app.core.database import redis_client as r
from app.utils.helpers import AppError


async def rate_limit(action: str, key: str | None, limit: int, window: int = 60) -> None:
    """Fixed-window limiter in Redis, e.g. rate_limit('login', ip, 5)."""
    k = f"rl:{action}:{key or 'unknown'}"
    count = await r.incr(k)
    if count == 1:
        await r.expire(k, window)
    if count > limit:
        raise AppError("Too many requests. Please try again later.", "RATE_LIMITED")

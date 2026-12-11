"""Everything stored in Redis: token versions, blacklist, sessions, one-time tokens, logout events."""
import hmac
import json
import secrets
from datetime import datetime, timezone

from app.core.config import settings
from app.core.database import redis_client as r
from app.utils.constants import LOGOUT_CHANNEL, TOKEN_TTL


# ---------- token version (bump = revoke every issued token) ----------
async def get_version(user_id) -> int:
    return int(await r.get(f"token-version:{user_id}") or 0)


async def bump_version(user_id) -> int:
    return await r.incr(f"token-version:{user_id}")


# ---------- blacklist ----------
async def blacklist(payload: dict) -> bool:
    """True if newly blacklisted. NX makes refresh rotation single-use even under concurrency."""
    jti, exp = payload.get("jti"), payload.get("exp")
    if not jti or not exp:
        return False
    remaining = int(float(exp) - datetime.now(timezone.utc).timestamp())
    if remaining <= 0:
        return True
    return bool(await r.set(f"token-blacklist:{jti}", "1", ex=remaining, nx=True))


async def is_blacklisted(jti: str) -> bool:
    return bool(await r.exists(f"token-blacklist:{jti}"))


# ---------- sessions (one hash per user, field = refresh jti) ----------
def _skey(user_id) -> str:
    return f"sessions-for-user-{user_id}"


async def store_session(jti: str, user_id, device_id, platform, device_name="", ip="") -> None:
    data = {"jti": jti, "user_id": str(user_id), "device_id": str(device_id) if device_id else None,
            "platform": platform, "device_name": device_name, "ip_address": ip,
            "created_at": datetime.now(timezone.utc).isoformat()}
    await r.hset(_skey(user_id), jti, json.dumps(data))
    await r.expire(_skey(user_id), settings.REFRESH_TOKEN_LIFETIME * 86400)


async def get_session(user_id, jti: str) -> dict:
    raw = await r.hget(_skey(user_id), jti)
    try:
        return json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}


async def remove_session(user_id, jti: str) -> None:
    await r.hdel(_skey(user_id), jti)


# ---------- one-time tokens (verify email / reset password / secure reset) ----------
async def issue_token(kind: str, user_id) -> str:
    token = secrets.token_urlsafe(32)
    await r.setex(f"{kind}:{user_id}", TOKEN_TTL[kind], token)
    return token


async def check_token(kind: str, user_id, token: str) -> bool:
    stored = await r.get(f"{kind}:{user_id}")
    return stored is not None and hmac.compare_digest(stored, token)


async def delete_token(kind: str, user_id) -> None:
    await r.delete(f"{kind}:{user_id}")


# ---------- logout events (replaces socket.io): published here, consumed by the GraphQL subscription ----------
async def publish_logout(user_id, device_id, message: str) -> None:
    event = {"type": "LOGOUT", "message": message, "action": "redirect_login"}
    await r.publish(LOGOUT_CHANNEL.format(user_id=user_id, device_id=device_id), json.dumps(event))


async def logout_all_devices(user_id, message: str) -> int:
    sessions = await r.hgetall(_skey(user_id))
    await r.delete(_skey(user_id))
    devices = set()
    for raw in sessions.values():
        try:
            d = json.loads(raw).get("device_id")
        except (TypeError, json.JSONDecodeError):
            continue
        if d:
            devices.add(d)
    for d in devices:
        await publish_logout(user_id, d, message)
    return len(sessions)

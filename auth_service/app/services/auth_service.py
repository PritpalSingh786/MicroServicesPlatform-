"""Business logic. Same behaviour as the old REST routers, exposed through GraphQL resolvers."""
from datetime import datetime, timezone

from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security as sec
from app.core.config import settings
from app.models.user import Device, User
from app.schemas.user import PasswordChangeIn, RegisterIn, SecurePasswordChangeIn
from app.services import email_service as mail
from app.services import token_service as tokens
from app.utils.constants import RESET_PASSWORD, SECURE_RESET, VERIFY_EMAIL
from app.utils.helpers import AppError, parse_uuid, validate

now = lambda: datetime.now(timezone.utc)  # noqa: E731


def _cookie(response, token: str):
    response.set_cookie("refresh_token", token, httponly=True, secure=not settings.DEBUG, samesite="lax",
                        max_age=settings.REFRESH_TOKEN_LIFETIME * 86400, path="/")


async def _issue_verification(user: User) -> None:
    await mail.queue_email(*mail.verification_mail(user, await tokens.issue_token(VERIFY_EMAIL, user.id)))


async def _get_by_user_id(db: AsyncSession, user_id: str) -> User | None:
    return (await db.execute(select(User).where(User.user_id == user_id, User.is_deleted.is_(False)))).scalar_one_or_none()


async def _get_by_uuid(db: AsyncSession, raw_id: str) -> User | None:
    return (await db.execute(select(User).where(User.id == parse_uuid(raw_id), User.is_deleted.is_(False)))).scalar_one_or_none()


# ---------------- register / verify ----------------
async def register(db, data: dict):
    p = validate(RegisterIn, data)
    if (await db.execute(select(User.id).where(func.lower(User.user_id) == p.user_id.lower()))).first():
        raise AppError("userId already exists", "BAD_REQUEST", {"userId": "userId already exists"})
    if (await db.execute(select(User.id).where(func.lower(User.email) == str(p.email).lower()))).first():
        raise AppError("Email already exists", "BAD_REQUEST", {"email": "Email already exists"})
    user = User(user_id=p.user_id, email=str(p.email).lower(), hashed_password=await sec.hash_password(p.password),
                is_active=False, email_verified=False)
    db.add(user)
    await db.flush()
    await _issue_verification(user)
    return user, "Registration successful. Please check your email for verification link (expires in 5 minutes)."


async def verify_email(db, user_id: str, token: str) -> User:
    user = await _get_by_user_id(db, user_id)
    if not user or not await tokens.check_token(VERIFY_EMAIL, user.id, token):
        raise AppError("Verification link has expired or is invalid.", "BAD_REQUEST")
    user.email_verified = user.is_active = True
    await tokens.delete_token(VERIFY_EMAIL, user.id)
    return user


# ---------------- login / refresh / logout ----------------
async def login(db, ctx, user_id: str, password: str, platform: str, ip: str | None, user_agent: str):
    user = await _get_by_user_id(db, user_id)
    if not user or not await sec.check_password(password, user.hashed_password):
        raise AppError("Invalid credentials", "BAD_REQUEST")
    if not user.email_verified or not user.is_active:
        await _issue_verification(user)
        raise AppError("Email not verified. A verification link has been sent to your email. "
                       "Please verify your email before logging in.", "EMAIL_NOT_VERIFIED")

    name = user_agent[:255] or "Unknown"
    device = (await db.execute(select(Device).where(
        Device.user_id == user.id, Device.device_name == name, Device.is_deleted.is_(False)))).scalar_one_or_none()
    if not device:
        device = Device(user_id=user.id, device_name=name, user_agent=user_agent, ip_address=ip, is_active=True)
        db.add(device)
    device.ip_address, device.user_agent, device.is_active, device.last_login = ip, user_agent, True, now()
    user.last_login = now()
    await db.flush()

    ver = await tokens.get_version(user.id)
    access = sec.create_token("access", user.id, device.device_id, platform, ver)
    refresh = sec.create_token("refresh", user.id, device.device_id, platform, ver)
    try:
        await tokens.store_session(sec.decode_token(refresh, "refresh")["jti"], user.id, device.device_id, platform, name, ip or "")
    except RedisError:
        raise AppError("Could not create session. Please try again.", "UNAVAILABLE")

    await mail.queue_email(*mail.login_alert_mail(user, name, ip, platform, await tokens.issue_token(SECURE_RESET, user.id)))

    if platform == "web":
        _cookie(ctx.response, refresh)
        return access, None, user
    return access, refresh, user


def _csrf_check(request):
    sec.validate_csrf(request.cookies.get(sec.CSRF_COOKIE), request.headers.get(sec.CSRF_HEADER))


async def refresh(db, ctx, refresh_token: str | None, platform: str):
    req = ctx.request
    if platform == "web":
        _csrf_check(req)
    value = req.cookies.get("refresh_token") if platform == "web" else refresh_token
    if not value:
        raise AppError("Refresh token missing", "UNAUTHENTICATED")
    payload = sec.decode_token(value, "refresh")
    if not payload:
        raise AppError("Invalid or expired refresh token", "UNAUTHENTICATED")
    if payload.get("platform") != platform:
        raise AppError("Refresh token platform mismatch", "UNAUTHENTICATED")

    uid, old_jti = payload["user_id"], payload["jti"]
    try:
        if await tokens.is_blacklisted(old_jti):
            raise AppError("Refresh token has been revoked. Please login again.", "UNAUTHENTICATED")
        ver = await tokens.get_version(uid)
        if payload.get("ver", 0) != ver:
            raise AppError("Session revoked. Please login again.", "UNAUTHENTICATED")
        if not await tokens.blacklist(payload):  # consume the old token atomically
            raise AppError("Refresh token has already been used. Please login again.", "UNAUTHENTICATED")
        info = await tokens.get_session(uid, old_jti)
        user = await _get_by_uuid(db, uid)
        if not user or not user.is_active:
            await tokens.remove_session(uid, old_jti)
            raise AppError("User account is unavailable", "UNAUTHENTICATED")
        device_id = payload.get("device_id")
        access = sec.create_token("access", user.id, device_id, platform, ver)
        new_refresh = sec.create_token("refresh", user.id, device_id, platform, ver)
        await tokens.store_session(sec.decode_token(new_refresh, "refresh")["jti"], user.id, device_id, platform,
                                   info.get("device_name", ""), info.get("ip_address", ""))
        await tokens.remove_session(uid, old_jti)
    except RedisError:
        raise AppError("Authentication service temporarily unavailable", "UNAVAILABLE")

    if platform == "web":
        _cookie(ctx.response, new_refresh)
        return access, None
    return access, new_refresh


async def logout(ctx, refresh_token: str | None, platform: str) -> None:
    req = ctx.request
    if platform == "web":
        _csrf_check(req)
    value = req.cookies.get("refresh_token") if platform == "web" else refresh_token
    try:
        payload = sec.decode_token(value, "refresh") if value else None
        if payload and payload.get("platform") == platform:
            await tokens.blacklist(payload)
            await tokens.remove_session(payload["user_id"], payload["jti"])
        scheme, _, bearer = req.headers.get("authorization", "").partition(" ")
        access = sec.decode_token(bearer.strip(), "access") if scheme.lower() == "bearer" else None
        if access:
            await tokens.blacklist(access)
    except RedisError:
        raise AppError("Could not revoke token. Please try again.", "UNAVAILABLE")
    if platform == "web":
        for name in ("refresh_token", sec.CSRF_COOKIE):
            ctx.response.delete_cookie(name, path="/", secure=not settings.DEBUG, httponly=name == "refresh_token", samesite="lax")


# ---------------- password flows ----------------
async def forgot_password(db, user_id: str) -> None:
    user = await _get_by_user_id(db, user_id)
    if user:  # same response either way -> no user enumeration
        await mail.queue_email(*mail.reset_mail(user, await tokens.issue_token(RESET_PASSWORD, user.id)))


async def password_change(db, data: dict) -> None:
    p = validate(PasswordChangeIn, data)
    user = await _get_by_uuid(db, p.user_id)
    if not user or not await tokens.check_token(RESET_PASSWORD, user.id, p.token):
        raise AppError("Invalid or expired link.", "BAD_REQUEST")
    user.hashed_password = await sec.hash_password(p.new_password)
    await tokens.bump_version(user.id)
    await tokens.delete_token(RESET_PASSWORD, user.id)
    await tokens.logout_all_devices(user.id, "Your account password was changed. You have been logged out.")


async def secure_password_change(db, data: dict) -> None:
    p = validate(SecurePasswordChangeIn, data)
    user = await _get_by_uuid(db, p.user_id)
    if not user or not await tokens.check_token(SECURE_RESET, user.id, p.token):
        raise AppError("Invalid or expired secure token", "BAD_REQUEST")
    if not await sec.check_password(p.current_password, user.hashed_password):
        raise AppError("Current password is incorrect", "BAD_REQUEST")
    user.hashed_password = await sec.hash_password(p.new_password)
    await tokens.bump_version(user.id)
    await tokens.delete_token(SECURE_RESET, user.id)
    await mail.queue_email(*mail.password_changed_mail(user))
    await tokens.logout_all_devices(user.id, "Your account password was changed. You have been logged out.")

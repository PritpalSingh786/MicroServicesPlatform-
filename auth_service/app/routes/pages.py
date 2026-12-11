"""Browser pages opened from e-mail links (verify e-mail, reset password). Forms talk to /graphql."""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import text

from app.core.database import redis_client, session_scope
from app.services import auth_service as svc
from app.services import token_service as tokens
from app.utils.constants import RESET_PASSWORD, SECURE_RESET
from app.utils.helpers import AppError, parse_uuid

router = APIRouter()
templates = Jinja2Templates(directory="templates")


def _page(request: Request, name: str, status: int = 200, **ctx):
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _error(request: Request, tpl: str, message: str):
    return _page(request, tpl, 400, message=message)


@router.get("/health")
async def health():
    async with session_scope() as db:
        await db.execute(text("SELECT 1"))
    await redis_client.ping()
    return {"status": "ok"}


@router.get("/pages/verify-email", response_class=HTMLResponse)
async def verify_email(request: Request, user_id: str | None = None, token: str | None = None):
    if not user_id or not token:
        return _error(request, "users/email_verification_error.html", "Verification link is incomplete.")
    try:
        async with session_scope() as db:
            user = await svc.verify_email(db, user_id, token)
            return _page(request, "users/email_verification_success.html", user_id=user.user_id, email=user.email)
    except AppError as e:
        return _error(request, "users/email_verification_error.html", e.message)


@router.get("/pages/password-change/{user_id}/{token}", response_class=HTMLResponse)
async def password_change_page(request: Request, user_id: str, token: str):
    if not await tokens.check_token(RESET_PASSWORD, user_id, token):
        return _error(request, "users/password_change_error.html", "Invalid or expired link.")
    return _page(request, "users/password_change_template.html", user_id=user_id, token=token)


@router.get("/pages/secure-password-change/{user_id}/{token}", response_class=HTMLResponse)
async def secure_password_change_page(request: Request, user_id: str, token: str):
    try:
        parse_uuid(user_id)
    except AppError:
        return _error(request, "users/error.html", "Invalid or expired link. Please request a new one.")
    if not await tokens.check_token(SECURE_RESET, user_id, token):
        return _error(request, "users/error.html", "Invalid or expired link. Please request a new one.")
    return _page(request, "users/secure_password_change_template.html", user_id=user_id, token=token)

from dataclasses import asdict

import strawberry
from strawberry.types import Info

from app.core.database import session_scope
from app.dependencies.rate_limit import rate_limit
from app.graphql import types as t
from app.services import auth_service as svc
from app.utils.helpers import client_ip


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def register(self, info: Info, input: t.RegisterInput) -> t.RegisterPayload:
        ctx = info.context
        await rate_limit("register", client_ip(ctx.request), 3)
        async with session_scope() as db:
            user, msg = await svc.register(db, asdict(input))
            return t.RegisterPayload(success=True, message=msg, user_id=user.user_id, email=user.email)

    @strawberry.mutation
    async def verify_email(self, user_id: str, token: str) -> t.MessagePayload:
        async with session_scope() as db:
            await svc.verify_email(db, user_id, token)
        return t.MessagePayload(success=True, message="Email verified successfully")

    @strawberry.mutation
    async def login(self, info: Info, input: t.LoginInput) -> t.LoginPayload:
        ctx, ip = info.context, client_ip(info.context.request)
        await rate_limit("login", ip, 5)
        async with session_scope() as db:
            access, refresh, user = await svc.login(db, ctx, input.user_id, input.password,
                                                    input.platform, ip, ctx.request.headers.get("user-agent", ""))
            return t.LoginPayload(access=access, refresh=refresh,
                                  user=t.UserType(id=str(user.id), user_id=user.user_id, email=user.email))

    @strawberry.mutation
    async def refresh_token(self, info: Info, input: t.TokenInput) -> t.RefreshPayload:
        async with session_scope() as db:
            access, refresh = await svc.refresh(db, info.context, input.refresh, input.platform)
        return t.RefreshPayload(access=access, refresh=refresh)

    @strawberry.mutation
    async def logout(self, info: Info, input: t.TokenInput) -> t.MessagePayload:
        await svc.logout(info.context, input.refresh, input.platform)
        return t.MessagePayload(success=True, message="Logout successful")

    @strawberry.mutation
    async def forgot_password(self, info: Info, input: t.ForgotPasswordInput) -> t.MessagePayload:
        await rate_limit("forgot", client_ip(info.context.request), 3)
        async with session_scope() as db:
            await svc.forgot_password(db, input.user_id)
        return t.MessagePayload(success=True, message="If the account exists, a password reset link has been sent.")

    @strawberry.mutation
    async def password_change(self, input: t.PasswordChangeInput) -> t.MessagePayload:
        async with session_scope() as db:
            await svc.password_change(db, asdict(input))
        return t.MessagePayload(success=True, message="Password changed successfully. Please login again.")

    @strawberry.mutation
    async def secure_password_change(self, info: Info, input: t.SecurePasswordChangeInput) -> t.MessagePayload:
        async with session_scope() as db:
            await svc.secure_password_change(db, asdict(input))
        return t.MessagePayload(success=True, message="Password changed successfully! You have been logged out from all devices.",
                                redirect="/login")

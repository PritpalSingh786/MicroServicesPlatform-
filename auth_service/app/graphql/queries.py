import strawberry
from strawberry.types import Info

from app.core import security as sec
from app.core.config import settings
from app.dependencies.auth import authenticate
from app.graphql.types import AuthenticatedPayload, CsrfPayload, UserType


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "ok"

    @strawberry.field
    def csrf_token(self, info: Info) -> CsrfPayload:
        """Web clients call this once; the token is also set as a cookie (double-submit)."""
        token = sec.generate_csrf_token()
        info.context.response.set_cookie(sec.CSRF_COOKIE, token, httponly=False, secure=not settings.DEBUG,
                                         samesite="lax", max_age=sec.CSRF_MAX_AGE, path="/")
        return CsrfPayload(csrf_token=token)

    @strawberry.field
    async def me(self, info: Info) -> AuthenticatedPayload:
        auth = await authenticate(info.context.request)
        u = auth.user
        return AuthenticatedPayload(msg="Welcome to authenticated view", device_id=auth.device_id, platform=auth.platform,
                                    user=UserType(id=str(u.id), user_id=u.user_id, email=u.email))

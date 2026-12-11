import strawberry


@strawberry.type
class UserType:
    id: strawberry.ID
    user_id: str
    email: str


@strawberry.type
class RegisterPayload:
    success: bool
    message: str
    user_id: str
    email: str


@strawberry.type
class LoginPayload:
    access: str
    refresh: str | None
    user: UserType


@strawberry.type
class RefreshPayload:
    access: str
    refresh: str | None


@strawberry.type
class MessagePayload:
    success: bool
    message: str
    redirect: str | None = None


@strawberry.type
class AuthenticatedPayload:
    msg: str
    user: UserType
    device_id: str | None
    platform: str | None


@strawberry.type
class CsrfPayload:
    csrf_token: str


@strawberry.type
class LogoutEvent:
    type: str
    message: str
    action: str


@strawberry.input
class RegisterInput:
    user_id: str
    email: str
    password: str


@strawberry.input
class LoginInput:
    user_id: str
    password: str
    platform: str = "web"


@strawberry.input
class TokenInput:  # refresh + logout
    refresh: str | None = None
    platform: str = "web"


@strawberry.input
class ForgotPasswordInput:
    user_id: str


@strawberry.input
class PasswordChangeInput:
    user_id: str
    token: str
    new_password: str
    confirm_password: str


@strawberry.input
class SecurePasswordChangeInput(PasswordChangeInput):
    current_password: str

import smtplib
from datetime import datetime
from email.message import EmailMessage

from app.core.config import settings
from app.utils.helpers import run_blocking
from app.utils.logger import get_logger

log = get_logger(__name__)


def send_smtp(subject: str, body: str, to: list[str]) -> None:
    """Blocking SMTP send. Runs inside the Celery worker (see app/tasks.py); raises on failure so Celery can retry."""
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, settings.mail_from, ", ".join(to)
    msg.set_content(body)
    if settings.EMAIL_USE_SSL:
        smtp = smtplib.SMTP_SSL(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=20)
    else:
        smtp = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=20)
    with smtp:
        if settings.EMAIL_USE_TLS and not settings.EMAIL_USE_SSL:
            smtp.starttls()
        if settings.EMAIL_HOST_USER:
            smtp.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
        smtp.send_message(msg)


async def queue_email(subject: str, body: str, to: list[str]) -> None:
    """Hand the mail to Celery (Redis broker). Never breaks the request if the broker is down."""
    from app.tasks import send_email_task  # lazy: tasks.py imports this module
    try:
        await run_blocking(send_email_task.delay, subject, body, to)
        log.info("email queued: %s -> %s", subject, to)
    except Exception:
        log.exception("email could not be queued: %s -> %s", subject, to)


def verification_mail(user, token: str):
    link = f"{settings.AUTH_PUBLIC_URL}/pages/verify-email?user_id={user.user_id}&token={token}"
    body = (f"Hello {user.user_id},\n\nPlease verify your email address using this link "
            f"(expires in 5 minutes):\n{link}")
    return "Verify Your Email - 5 Minutes Expiry", body, [user.email]


def reset_mail(user, token: str):
    link = f"{settings.AUTH_PUBLIC_URL}/pages/password-change/{user.id}/{token}"
    body = (f"Hello {user.user_id},\n\nWe received a password reset request.\n"
            f"Use this link within 5 minutes:\n{link}\n\nIf you did not request this, ignore this email.")
    return "Reset Your Password", body, [user.email]


def login_alert_mail(user, device_name: str, ip: str | None, platform: str, token: str):
    link = f"{settings.AUTH_PUBLIC_URL}/pages/secure-password-change/{user.id}/{token}"
    body = (f"Hello {user.user_id},\n\nWe detected a login to your account.\n\n"
            f"Device: {device_name}\nIP Address: {ip or 'Unknown'}\nPlatform: {platform}\n"
            f"Time: {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}\n\n"
            f"If this was NOT you, open this link within 3 minutes to secure your account:\n{link}\n\n"
            "This link expires in 3 minutes.")
    return f"New Login Detected - {user.user_id}", body, [user.email]


def password_changed_mail(user):
    body = (f"Hello {user.user_id},\n\nYour password has been successfully changed.\n"
            "You have been logged out from all devices for security reasons.\n\n"
            "If this was NOT you, please contact support immediately.")
    return "Password Changed Successfully", body, [user.email]

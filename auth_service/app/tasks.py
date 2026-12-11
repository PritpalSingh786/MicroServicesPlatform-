from app.celery_app import celery_app
from app.utils.logger import get_logger

log = get_logger(__name__)


class _MailTask(celery_app.Task):
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        log.error("email failed for good: %s -> %s (%s)", args[0], args[2], exc)


@celery_app.task(
    name="auth.send_email", base=_MailTask, bind=True,
    autoretry_for=(Exception,), retry_backoff=10, retry_backoff_max=300, retry_jitter=True, max_retries=3,
)
def send_email_task(self, subject: str, body: str, to: list[str]) -> None:
    """Send one e-mail. On SMTP errors Celery retries up to 3 times with growing delay."""
    from app.services.email_service import send_smtp  # lazy: email_service imports this module
    send_smtp(subject, body, to)
    log.info("email sent: %s -> %s", subject, to)

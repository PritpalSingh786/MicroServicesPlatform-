"""Celery app. Worker:  celery -A app.celery_app worker --loglevel=info"""
from celery import Celery
from celery.signals import setup_logging as _celery_setup_logging

from app.core.config import settings
from app.utils.logger import setup_logging

celery_app = Celery("auth_service", broker=settings.celery_broker_url, include=["app.tasks"])
celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_serializer="json",
    accept_content=["json"],
    task_acks_late=True,             # a mail is not lost if the worker dies while sending it
    worker_prefetch_multiplier=1,
    task_time_limit=60,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout": 3600},
)


@_celery_setup_logging.connect
def _configure_logging(**kwargs):
    """Use our JSON logger (stdout + LOG_DIR/<SERVICE_NAME>.log) inside the worker too."""
    setup_logging()

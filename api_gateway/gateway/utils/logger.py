import json
import logging
import os
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

from django.conf import settings

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {"ts": datetime.now(timezone.utc).isoformat(), "level": record.levelname,
                "service": settings.SERVICE_NAME, "logger": record.name,
                "request_id": request_id_ctx.get(), "msg": record.getMessage()}
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)


def setup_logging() -> None:
    root = logging.getLogger()
    if getattr(root, "_gateway_configured", False):
        return
    root.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
    handlers = [logging.StreamHandler(sys.stdout)]
    try:
        os.makedirs(settings.LOG_DIR, exist_ok=True)
        handlers.append(logging.FileHandler(os.path.join(settings.LOG_DIR, "api_gateway.log")))
    except OSError:
        pass
    for h in handlers:
        h.setFormatter(JsonFormatter())
        root.addHandler(h)
    root._gateway_configured = True
    logging.getLogger("uvicorn.access").disabled = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)

import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Same JSON shape as auth_service / api_gateway logs."""

    def format(self, record):
        data = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "blog_service",
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)

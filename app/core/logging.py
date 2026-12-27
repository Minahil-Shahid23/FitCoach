"""Logging with a request id on every line.

A request id lets someone follow one request through all its log lines. It is kept in a
ContextVar so functions do not need to pass it around.
"""

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    """Attach the current request id to each record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line, which log collectors in production can search."""

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data)


def setup_logging(env: str, level: str) -> None:
    """Configure the root logger: readable in development, JSON in production."""
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    if env == "prod":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")
        )
    root = logging.getLogger()
    for old in [h for h in root.handlers if getattr(h, "_fitcoach", False)]:
        root.removeHandler(old)
    handler._fitcoach = True
    root.addHandler(handler)
    root.setLevel(level.upper())
    # httpx logs full URLs of outgoing calls at INFO, which is noise and may include keys.
    logging.getLogger("httpx").setLevel(logging.WARNING)

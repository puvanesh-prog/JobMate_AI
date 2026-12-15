"""Structured logging setup with request IDs and secret redaction."""

import contextvars
import logging
import re

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

_SECRET_PATTERN = re.compile(
    r"(Bearer\s+[A-Za-z0-9\-._~+/]+=*|AIza[0-9A-Za-z\-_]{20,}|sb_[a-zA-Z0-9_]+|postgres(?:ql)?://[^:@\s]+:[^@\s]+@)",
    re.IGNORECASE,
)


class RequestContextFilter(logging.Filter):
    """Inject current request ID and redact obvious secret tokens from logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        if isinstance(record.msg, str):
            record.msg = _SECRET_PATTERN.sub("[REDACTED]", record.msg)
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger once with a clean timestamped format."""
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | req=%(request_id)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    handler.addFilter(RequestContextFilter())
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

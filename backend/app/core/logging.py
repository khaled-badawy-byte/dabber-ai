"""Logging setup with a redaction filter for secrets and PII-ish fields."""
from __future__ import annotations

import logging
import re

SECRET_PATTERNS = [
    re.compile(r"(?i)(authorization:\s*bearer\s+)[\w\-.]+"),
    re.compile(r"(?i)(bot\d+:)[\w\-]+"),
    re.compile(r'(?i)("(?:api_key|password|token|secret|init_data)"\s*:\s*")[^"]+'),
]

REDACTED = r"\1***"


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        for pattern in SECRET_PATTERNS:
            msg = pattern.sub(REDACTED, msg)
        record.msg = msg
        record.args = ()
        return True


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s :: %(message)s")
    )
    handler.addFilter(RedactionFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)

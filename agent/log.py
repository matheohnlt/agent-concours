"""Journal qui masque automatiquement les données personnelles."""
from __future__ import annotations

import logging
import sys

_SECRETS: list[str] = []


def register_secrets(values: list[str]) -> None:
    _SECRETS.extend(v for v in values if v)


class _Mask(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for s in _SECRETS:
            msg = msg.replace(s, "***")
        record.msg, record.args = msg, ()
        return True


def get(name: str = "agent") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
        h.addFilter(_Mask())
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
    return logger

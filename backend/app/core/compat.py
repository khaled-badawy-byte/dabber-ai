"""Compatibility shims so the code runs on Python 3.10 (local dev) and 3.12 (Docker)."""
from __future__ import annotations

try:  # Python 3.11+
    from enum import StrEnum
except ImportError:  # pragma: no cover - only on 3.10
    from enum import Enum

    class StrEnum(str, Enum):
        """Backport of enum.StrEnum: members compare equal to their value."""

        def __str__(self) -> str:  # noqa: D105
            return str(self.value)

        def _generate_next_value_(name, start, count, last_values):  # noqa: N805
            return name.lower()


__all__ = ["StrEnum"]

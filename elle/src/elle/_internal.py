"""Private implementation helpers shared across ELLE's modules.

These utilities are internal: they are not part of the public API and may
change at any time. They live in a stdlib-only leaf module so that domain,
learning, interfaces, and maturity code can share them without depending
on each other or creating import cycles.
"""

from __future__ import annotations

import math
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Mapping


def _now_utc() -> datetime:
    """Return the current UTC time."""
    return datetime.now(timezone.utc)


def _freeze(value: Any) -> Any:
    """Recursively copy JSON-like containers into immutable equivalents.

    Known-immutable scalar types (datetimes, UUIDs, Decimals, ...) pass
    through unchanged; unknown types are rejected because they might be
    mutable and would silently break deep-immutability guarantees.
    """
    if value is None or isinstance(value, (str, int, bool, bytes)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("floating-point values in event data must be finite")
        return value
    if isinstance(value, (datetime, date, time, timedelta, uuid.UUID, Decimal)):
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("mapping keys must be strings")
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, tuple):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, set):
        return frozenset(_freeze(item) for item in value)
    if isinstance(value, bytearray):
        return bytes(value)
    raise TypeError(f"unsupported mutable or non-JSON value: {type(value).__name__}")


def _sequence(value: Any, field_name: str) -> tuple[Any, ...]:
    """Copy a sequence into a tuple, rejecting a bare string.

    ``tuple("abc")`` silently explodes into ``("a", "b", "c")``, so a
    caller passing one string where a sequence is expected must fail loudly
    instead of corrupting the field character by character.
    """
    if isinstance(value, str):
        raise TypeError(f"{field_name} must be a sequence of items, not a single string")
    return tuple(value)


def _require_non_empty_str(value: Any, message: str) -> None:
    """Value must be a non-empty string."""
    if not isinstance(value, str) or not value:
        raise ValueError(message)


def _require_non_blank_str(value: Any, message: str) -> None:
    """Value must be a string with at least one non-whitespace character."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(message)


def _require_finite_number(value: Any, message: str) -> None:
    """Value must be a non-bool finite int or float."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(
        value
    ):
        raise ValueError(message)


def _require_unit_interval(value: Any, message: str) -> None:
    """Value must be a non-bool finite int or float within [0.0, 1.0].

    Self-sufficient: rejects bools, non-numbers, and non-finite values with
    ValueError, so callers do not need a separate _require_finite_number call.
    """
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0.0 <= value <= 1.0
    ):
        raise ValueError(message)


def _require_datetime(value: Any, message: str) -> None:
    if not isinstance(value, datetime):
        raise TypeError(message)


def _require_non_negative_int(value: Any, message: str) -> None:
    """Value must be a non-bool, non-negative int."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(message)


def _require_mapping(value: Any, message: str) -> None:
    if not isinstance(value, Mapping):
        raise TypeError(message)


def _require_instance(value: Any, expected_type: Any, message: str) -> None:
    if not isinstance(value, expected_type):
        raise TypeError(message)

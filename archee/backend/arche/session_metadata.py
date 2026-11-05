"""Minimal engine-owned session metadata boundary.

A small, safe surface for session-level runtime facts (source, label, correlation
ids, tags) that belong to a session but are not cartridge meaning. The engine owns
validation and copy-protected storage; the cartridge still owns meaning.

This is not memory, persistence, identity modeling, or governance. Metadata never
controls cartridge selection, prompt identity, sampling, or history policy.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

# Simple JSON-like scalar values only; nested objects are out of scope here.
_ALLOWED_VALUE_TYPES = (str, int, float, bool, type(None))

_EMPTY_METADATA: Mapping[str, Any] = MappingProxyType({})


class SessionMetadataError(ValueError):
    """Raised when session metadata is malformed."""


def normalize_session_metadata(
    metadata: Mapping[str, Any] | None,
) -> Mapping[str, Any]:
    """Validate and copy-protect session metadata.

    Returns a read-only mapping (an independent copy). ``None`` yields an empty
    mapping. A non-mapping input, a non-string key, or a value outside
    str/int/float/bool/None fails safely with SessionMetadataError.
    """
    if metadata is None:
        return _EMPTY_METADATA
    if not isinstance(metadata, Mapping):
        raise SessionMetadataError("metadata must be a mapping if set")

    normalized: dict[str, Any] = {}
    for key, value in metadata.items():
        if not isinstance(key, str):
            raise SessionMetadataError("metadata keys must be strings")
        # bool is a subclass of int, so it is covered by _ALLOWED_VALUE_TYPES.
        if not isinstance(value, _ALLOWED_VALUE_TYPES):
            raise SessionMetadataError(
                f"metadata value for {key!r} must be str, int, float, bool, or None"
            )
        normalized[key] = value

    return MappingProxyType(normalized)

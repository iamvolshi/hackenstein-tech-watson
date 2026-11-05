"""Meaning source enums."""

from __future__ import annotations

from enum import Enum


class MeaningSource(str, Enum):
    """Surfaces that may contribute to a meaning record."""

    LONG_TERM_STORE = "long_term_store"
    IMPRESSION = "impression"
    MYTH = "myth"
    REFLECTION = "reflection"
    WORKSPACE = "workspace"
    CONVERSATION = "conversation"
    ARCHIVE = "archive"

"""Entity alias operations.

Pure functions for alias normalization, preferred-name selection, and
deduplication. Aliases are the alternative names by which an entity may be
known; normalization makes them comparable and merges duplicates.

Alias normalization preserves SHERLOCK semantics from
``specialistIdentity.js:124-128`` (``normalizeSpecialistId``):
trim + lowercase. ``select_preferred_alias`` encodes the preference order
(SHERLOCK picks a canonical agent id from an alias set).
"""

from __future__ import annotations

from erie.entities.identity import normalize_alias as normalize_alias_text
from erie.entities.models import (
    AliasKind,
    EntityAlias,
)

__all__ = [
    "deduplicate_aliases",
    "make_alias",
    "normalize_alias",
    "resolve_alias_to_canonical",
    "select_preferred_alias",
]


def make_alias(
    alias_text: str,
    kind: AliasKind = AliasKind.ALIAS,
) -> EntityAlias:
    """Create a fully-normalized :class:`EntityAlias` from raw text.

    The ``normalized`` field is computed deterministically from ``alias_text``
    so the alias is immediately comparable and hashable.
    """
    if not alias_text or not str(alias_text).strip():
        raise ValueError("Alias text must be non-empty.")
    return EntityAlias(
        alias=str(alias_text).strip(),
        kind=kind,
        normalized=normalize_alias_text(alias_text),
    )


def normalize_alias(alias_text: str | None) -> str:
    """Public alias normalization (re-exported from :mod:`identity`).

    Lowercases, trims, and collapses internal whitespace so aliases are
    comparable regardless of casing or spacing.
    """
    return normalize_alias_text(alias_text)


def select_preferred_alias(aliases: tuple[EntityAlias, ...]) -> str | None:
    """Select the preferred canonical name from a set of aliases.

    Preference order (mirroring SHERLOCK's canonical-id selection in
    ``specialistIdentity.js``):
      1. An alias whose ``kind`` is ``canonical``.
      2. The shortest alias (most concise form).
      3. Alphabetical order of the *original* alias text (not normalized).
    """
    if not aliases:
        return None
    canonical_aliases = [a for a in aliases if a.kind == AliasKind.CANONICAL]
    if canonical_aliases:
        return _shortest_then_alpha(canonical_aliases)
    return _shortest_then_alpha(list(aliases))


def _shortest_then_alpha(items: list[EntityAlias]) -> str | None:
    """Sort by length then alphabetical, return the best alias text."""
    if not items:
        return None
    best = min(items, key=lambda a: (len(a.alias), a.alias))
    return best.alias


def deduplicate_aliases(
    aliases: tuple[EntityAlias, ...],
) -> tuple[EntityAlias, ...]:
    """Remove duplicate aliases by normalized form, preserving first occurrence.

    Two aliases with the same normalized text are considered the same alias
    regardless of casing or internal spacing. The first-seen alias (including
    its ``kind``) is kept.
    """
    seen: set[str] = set()
    result: list[EntityAlias] = []
    for alias in aliases:
        if alias.normalized in seen:
            continue
        seen.add(alias.normalized)
        result.append(alias)
    return tuple(result)


def resolve_alias_to_canonical(
    alias_text: str,
    aliases: tuple[EntityAlias, ...],
) -> EntityAlias | None:
    """Resolve an alias text to its matching EntityAlias, if present.

    Matching is on the ``normalized`` form (case-insensitive, whitespace-
    insensitive). Returns the first matching alias or ``None`` if no alias
    normalizes to the same form.
    """
    normalized = normalize_alias_text(alias_text)
    for alias in aliases:
        if alias.normalized == normalized:
            return alias
    return None

"""Tests for entity alias operations (normalization, selection, dedup)."""

from __future__ import annotations

import pytest

from erie.entities.aliases import (
    deduplicate_aliases,
    make_alias,
    normalize_alias,
    resolve_alias_to_canonical,
    select_preferred_alias,
)
from erie.entities.models import (
    AliasKind,
)


class TestMakeAlias:
    def test_normalizes_text(self) -> None:
        alias = make_alias("  Agent 47  ")
        assert alias.alias == "Agent 47"
        assert alias.normalized == "agent 47"

    def test_default_kind(self) -> None:
        alias = make_alias("john")
        assert alias.kind == AliasKind.ALIAS

    def test_custom_kind(self) -> None:
        alias = make_alias("johnny", AliasKind.NICKNAME)
        assert alias.kind == AliasKind.NICKNAME

    def test_empty_rejected(self) -> None:
        with pytest.raises(ValueError):
            make_alias("")

    def test_whitespace_only_rejected(self) -> None:
        with pytest.raises(ValueError):
            make_alias("   ")

    def test_none_rejected(self) -> None:
        with pytest.raises(ValueError):
            make_alias(None)  # type: ignore[arg-type]

    def test_preserves_original_case_in_alias_field(self) -> None:
        alias = make_alias("John Smith")
        assert alias.alias == "John Smith"
        assert alias.normalized == "john smith"


class TestNormalizeAlias:
    def test_lowercase(self) -> None:
        assert normalize_alias("HELLO") == "hello"

    def test_strips(self) -> None:
        assert normalize_alias("  hi  ") == "hi"

    def test_collapses_whitespace(self) -> None:
        assert normalize_alias("  John   Smith  ") == "john smith"

    def test_none(self) -> None:
        assert normalize_alias(None) == ""

    def test_empty(self) -> None:
        assert normalize_alias("") == ""


class TestSelectPreferredAlias:
    def test_no_aliases_returns_none(self) -> None:
        assert select_preferred_alias(()) is None

    def test_prefers_canonical_kind(self) -> None:
        aliases = (
            make_alias("johnny", AliasKind.NICKNAME),
            make_alias("John Smith", AliasKind.CANONICAL),
            make_alias("jsmith", AliasKind.ALIAS),
        )
        result = select_preferred_alias(aliases)
        assert result == "John Smith"

    def test_no_canonical_falls_back_to_shortest(self) -> None:
        aliases = (
            make_alias("Johnny Boy", AliasKind.NICKNAME),
            make_alias("J", AliasKind.ALIAS),
            make_alias("Johnny", AliasKind.ALIAS),
        )
        result = select_preferred_alias(aliases)
        assert result == "J"

    def test_tie_break_alphabetical(self) -> None:
        aliases = (
            make_alias("Zara", AliasKind.ALIAS),
            make_alias("Amy", AliasKind.ALIAS),
        )
        result = select_preferred_alias(aliases)
        assert result == "Amy"

    def test_single_alias(self) -> None:
        alias = make_alias("Solo")
        assert select_preferred_alias((alias,)) == "Solo"


class TestDeduplicateAliases:
    def test_removes_exact_duplicates(self) -> None:
        aliases = (
            make_alias("John Smith"),
            make_alias("John Smith"),
        )
        result = deduplicate_aliases(aliases)
        assert len(result) == 1

    def test_case_insensitive_dedup(self) -> None:
        aliases = (
            make_alias("Agent 47"),
            make_alias("AGENT 47"),
            make_alias("agent 47"),
        )
        result = deduplicate_aliases(aliases)
        assert len(result) == 1
        assert result[0].alias == "Agent 47"

    def test_whitespace_dedup(self) -> None:
        aliases = (
            make_alias("  John  Smith  "),
            make_alias("John Smith"),
        )
        result = deduplicate_aliases(aliases)
        assert len(result) == 1

    def test_preserves_first_occurrence_kind(self) -> None:
        aliases = (
            make_alias("john", AliasKind.NICKNAME),
            make_alias("JOHN", AliasKind.CANONICAL),
        )
        result = deduplicate_aliases(aliases)
        assert len(result) == 1
        assert result[0].kind == AliasKind.NICKNAME
        assert result[0].alias == "john"

    def test_preserves_non_duplicates(self) -> None:
        aliases = (
            make_alias("John Smith"),
            make_alias("Johnny"),
            make_alias("JS"),
        )
        result = deduplicate_aliases(aliases)
        assert len(result) == 3

    def test_empty_input(self) -> None:
        assert deduplicate_aliases(()) == ()


class TestResolveAliasToCanonical:
    def test_exact_match(self) -> None:
        aliases = (make_alias("Johnny"), make_alias("JS"))
        result = resolve_alias_to_canonical("JS", aliases)
        assert result is not None
        assert result.alias == "JS"

    def test_case_insensitive_match(self) -> None:
        aliases = (make_alias("Agent 47"),)
        result = resolve_alias_to_canonical("AGENT 47", aliases)
        assert result is not None
        assert result.alias == "Agent 47"

    def test_whitespace_variants_match(self) -> None:
        aliases = (make_alias("John Smith"),)
        result = resolve_alias_to_canonical("  john   smith  ", aliases)
        assert result is not None

    def test_no_match_returns_none(self) -> None:
        aliases = (make_alias("John Smith"),)
        result = resolve_alias_to_canonical("Jane Doe", aliases)
        assert result is None

    def test_empty_aliases(self) -> None:
        result = resolve_alias_to_canonical("anything", ())
        assert result is None

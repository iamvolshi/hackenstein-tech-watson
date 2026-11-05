"""Tests for context models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.context.models import (
    Context,
    ContextItem,
    ContextItemKind,
    ContextScope,
    ContextSummary,
    ContextWindow,
    ContextWindowKind,
)


class TestContextScope:
    def test_members(self) -> None:
        expected = {"local", "investigation", "project", "organization", "engine"}
        assert {s.value for s in ContextScope} == expected


class TestContextWindowKind:
    def test_members(self) -> None:
        expected = {"complete", "focused", "filtered", "temporal", "decision"}
        assert {w.value for w in ContextWindowKind} == expected


class TestContextItem:
    def test_construct(self) -> None:
        item = ContextItem(
            item_id="item_1",
            kind=ContextItemKind.EVIDENCE,
            reference="evidence_1",
            priority=0.9,
            relevance=0.8,
        )
        assert item.kind == ContextItemKind.EVIDENCE
        assert item.priority == 0.9

    def test_rejects_empty_item_id(self) -> None:
        with pytest.raises(ValueError, match="item_id is required"):
            ContextItem(item_id="", kind=ContextItemKind.CLAIM, reference="r1")

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ContextItem(item_id="i1", kind="bogus", reference="r1")  # type: ignore[arg-type]

    def test_rejects_priority_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            ContextItem(item_id="i1", kind=ContextItemKind.CLAIM, reference="r1", priority=1.5)

    def test_rejects_relevance_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="relevance"):
            ContextItem(item_id="i1", kind=ContextItemKind.CLAIM, reference="r1", relevance=-0.1)

    def test_frozen(self) -> None:
        item = ContextItem(item_id="i1", kind=ContextItemKind.CLAIM, reference="r1")
        with pytest.raises(AttributeError):
            item.priority = 0.9  # type: ignore[misc]


class TestContextWindow:
    def test_construct(self) -> None:
        window = ContextWindow(
            window_id="window_1",
            kind=ContextWindowKind.FOCUSED,
        )
        assert window.kind == ContextWindowKind.FOCUSED

    def test_rejects_empty_window_id(self) -> None:
        with pytest.raises(ValueError, match="window_id is required"):
            ContextWindow(window_id="", kind=ContextWindowKind.COMPLETE)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ContextWindow(window_id="w1", kind="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        window = ContextWindow(window_id="w1", kind=ContextWindowKind.COMPLETE)
        with pytest.raises(AttributeError):
            window.kind = ContextWindowKind.TEMPORAL  # type: ignore[misc]


class TestContextSummary:
    def test_defaults(self) -> None:
        summary = ContextSummary()
        assert summary.item_count == 0
        assert summary.window_kind == ContextWindowKind.COMPLETE

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ContextSummary(evidence_count=-1)

    def test_rejects_invalid_scope(self) -> None:
        with pytest.raises(ValueError, match="scope"):
            ContextSummary(scope="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = ContextSummary()
        with pytest.raises(AttributeError):
            summary.item_count = 2  # type: ignore[misc]


class TestContext:
    def test_construct(self) -> None:
        context = Context(
            context_id="context_abc",
            investigation_id="case-1",
            scope=ContextScope.LOCAL,
            window=ContextWindow(window_id="window_1", kind=ContextWindowKind.COMPLETE),
        )
        assert context.items == ()

    def test_str(self) -> None:
        context = Context(
            context_id="context_abc",
            investigation_id="case-1",
            scope=ContextScope.LOCAL,
            window=ContextWindow(window_id="window_1", kind=ContextWindowKind.COMPLETE),
        )
        assert str(context) == "context_abc"

    def test_frozen(self) -> None:
        context = Context(
            context_id="context_abc",
            investigation_id="case-1",
            scope=ContextScope.LOCAL,
            window=ContextWindow(window_id="window_1", kind=ContextWindowKind.COMPLETE),
        )
        with pytest.raises(AttributeError):
            context.scope = ContextScope.ENGINE  # type: ignore[misc]

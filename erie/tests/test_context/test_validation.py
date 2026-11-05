"""Tests for context validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.context import create_context
from erie.context.identity import canonical_context_id
from erie.context.models import (
    Context,
    ContextIdentity,
    ContextItem,
    ContextItemKind,
    ContextScope,
    ContextSummary,
    ContextWindow,
    ContextWindowKind,
)
from erie.context.validation import (
    ValidationIssue,
    ValidationResult,
    validate_context,
    validate_context_identity,
    validate_context_item,
    validate_context_summary,
    validate_context_window,
)


def _item(item_id: str = "item_1") -> ContextItem:
    return ContextItem(item_id=item_id, kind=ContextItemKind.EVIDENCE, reference="evidence_1")


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = ContextIdentity(
            context_id=canonical_context_id("case_1", ContextWindowKind.FOCUSED),
            investigation_id="case_1",
            window_kind=ContextWindowKind.FOCUSED,
        )
        assert validate_context_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_context_identity(None).valid

    def test_wrong_context_id(self) -> None:
        identity = ContextIdentity(
            context_id="context_wrong",
            investigation_id="case_1",
            window_kind=ContextWindowKind.FOCUSED,
        )
        result = validate_context_identity(identity)
        assert not result.valid
        assert any(i.code == "context_id_mismatch" for i in result.issues)


class TestValidateItem:
    def test_valid(self) -> None:
        assert validate_context_item(_item()).valid

    def test_null(self) -> None:
        assert not validate_context_item(None).valid

    def test_priority_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            ContextItem(
                item_id="i1", kind=ContextItemKind.CLAIM, reference="r1", priority=2.0
            )


class TestValidateWindow:
    def test_valid(self) -> None:
        window = ContextWindow(window_id="w1", kind=ContextWindowKind.TEMPORAL)
        assert validate_context_window(window).valid

    def test_null(self) -> None:
        assert not validate_context_window(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = ContextSummary(
            context_id="c1",
            scope=ContextScope.PROJECT,
            window_kind=ContextWindowKind.DECISION,
            item_count=3,
        )
        assert validate_context_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ContextSummary(claim_count=-1)


class TestValidateContext:
    def test_valid_created(self) -> None:
        context = create_context("case_1")
        assert validate_context(context).valid

    def test_valid_with_items(self) -> None:
        context = create_context("case_1")
        from erie.context import add_item

        context = add_item(context, _item())
        assert validate_context(context).valid

    def test_null(self) -> None:
        assert not validate_context(None).valid

    def test_mismatched_context_id(self) -> None:
        context = Context(
            context_id="context_wrong",
            investigation_id="case_1",
            scope=ContextScope.LOCAL,
            window=ContextWindow(window_id="w1", kind=ContextWindowKind.COMPLETE),
        )
        result = validate_context(context)
        assert not result.valid
        assert any(i.code == "context_id_mismatch" for i in result.issues)

    def test_duplicate_items(self) -> None:
        item = _item()
        context = Context(
            context_id=canonical_context_id("case_1", ContextWindowKind.COMPLETE),
            investigation_id="case_1",
            scope=ContextScope.LOCAL,
            window=ContextWindow(window_id="w1", kind=ContextWindowKind.COMPLETE),
            items=(item, item),
        )
        result = validate_context(context)
        assert not result.valid
        assert any(i.code == "duplicate_item_id" for i in result.issues)

    def test_summary_consistency(self) -> None:
        context = create_context("case_1")
        context = Context(
            context_id=context.context_id,
            investigation_id=context.investigation_id,
            scope=context.scope,
            window=context.window,
            items=context.items,
            summary=ContextSummary(),
        )
        result = validate_context(context)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)

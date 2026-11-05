"""Tests for the context package — exports and integration."""

from __future__ import annotations

import erie.context as context_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(context_pkg, "ContextIdentity")
        assert hasattr(context_pkg, "canonical_context_id")
        assert hasattr(context_pkg, "context_identity")
        assert hasattr(context_pkg, "is_context_id")
        assert hasattr(context_pkg, "CONTEXT_PREFIX")
        assert hasattr(context_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(context_pkg, "Context")
        assert hasattr(context_pkg, "ContextScope")
        assert hasattr(context_pkg, "ContextWindow")
        assert hasattr(context_pkg, "ContextWindowKind")
        assert hasattr(context_pkg, "ContextItem")
        assert hasattr(context_pkg, "ContextItemKind")
        assert hasattr(context_pkg, "ContextSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(context_pkg, "create_context")
        assert hasattr(context_pkg, "create_identity")
        assert hasattr(context_pkg, "add_item")
        assert hasattr(context_pkg, "remove_item")
        assert hasattr(context_pkg, "change_window")
        assert hasattr(context_pkg, "change_scope")
        assert hasattr(context_pkg, "derive_summary")
        assert hasattr(context_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(context_pkg, "ValidationIssue")
        assert hasattr(context_pkg, "ValidationResult")
        assert hasattr(context_pkg, "validate_context")
        assert hasattr(context_pkg, "validate_context_item")
        assert hasattr(context_pkg, "validate_context_window")
        assert hasattr(context_pkg, "compute_summary")

    def test_contract_exports(self) -> None:
        assert hasattr(context_pkg, "ContextEngine")
        assert hasattr(context_pkg, "ContextRepository")
        assert hasattr(context_pkg, "ContextValidator")
        assert hasattr(context_pkg, "ContextIdentityProvider")
        assert hasattr(context_pkg, "create_context_for_investigation")
        assert hasattr(context_pkg, "get_context")
        assert hasattr(context_pkg, "upsert_context")

    def test_exception_exports(self) -> None:
        assert hasattr(context_pkg, "ContextError")
        assert hasattr(context_pkg, "ContextValidationError")
        assert hasattr(context_pkg, "ContextIdentityError")
        assert hasattr(context_pkg, "ContextCompositionError")
        assert hasattr(context_pkg, "ContextNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.context import (
            add_item,
            change_scope,
            change_window,
            create_context,
            derive_summary,
            remove_item,
            validate,
        )
        from erie.context.models import (
            ContextItem,
            ContextItemKind,
            ContextScope,
            ContextWindowKind,
        )

        # Build the working set for an investigation.
        context = create_context(
            "case-1",
            scope=ContextScope.INVESTIGATION,
            window_kind=ContextWindowKind.FOCUSED,
        )
        context = add_item(
            context,
            ContextItem(
                item_id="item_evidence",
                kind=ContextItemKind.EVIDENCE,
                reference="evidence_1",
                priority=0.9,
                relevance=0.8,
                rationale="Directly relevant.",
            ),
        )
        context = add_item(
            context,
            ContextItem(
                item_id="item_claim",
                kind=ContextItemKind.CLAIM,
                reference="claim_1",
            ),
        )
        context = add_item(
            context,
            ContextItem(
                item_id="item_decision",
                kind=ContextItemKind.DECISION,
                reference="decision_1",
            ),
        )

        summary = derive_summary(context)
        assert summary.item_count == 3
        assert summary.evidence_count == 1
        assert summary.claim_count == 1
        assert summary.scope == ContextScope.INVESTIGATION
        assert summary.window_kind == ContextWindowKind.FOCUSED
        assert validate(context).valid

        # Narrow the window (a different working set, same investigation).
        focused = change_window(context, ContextWindowKind.DECISION)
        assert focused.context_id != context.context_id

        # Remove an item and widen scope (identity unchanged for scope).
        narrowed = remove_item(context, "item_claim")
        assert narrowed.summary.item_count == 2
        widened = change_scope(context, ContextScope.PROJECT)
        assert widened.context_id == context.context_id
        assert validate(widened).valid

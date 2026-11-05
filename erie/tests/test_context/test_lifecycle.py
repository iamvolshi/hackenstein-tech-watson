"""Tests for context lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.context import (
    add_item,
    change_scope,
    change_window,
    create_context,
    create_identity,
    derive_summary,
    remove_item,
    validate,
)
from erie.context.exceptions import (
    ContextCompositionError,
    ContextIdentityError,
    ContextNotFoundError,
)
from erie.context.identity import context_identity
from erie.context.models import (
    Context,
    ContextIdentity,
    ContextItem,
    ContextItemKind,
    ContextScope,
    ContextSummary,
    ContextWindowKind,
)


def _item(item_id: str = "item_1", reference: str = "evidence_1") -> ContextItem:
    return ContextItem(item_id=item_id, kind=ContextItemKind.EVIDENCE, reference=reference)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("case_1", ContextWindowKind.FOCUSED) == create_identity(
            "case_1", ContextWindowKind.FOCUSED
        )

    def test_prefix(self) -> None:
        assert create_identity("case_1", ContextWindowKind.FOCUSED).startswith("context_")

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ContextIdentityError, match="required"):
            create_identity("", ContextWindowKind.FOCUSED)


class TestCreateContext:
    def test_creates_context(self) -> None:
        context = create_context("case_1")
        assert isinstance(context, Context)
        assert context.scope == ContextScope.LOCAL
        assert context.window.kind == ContextWindowKind.COMPLETE

    def test_deterministic(self) -> None:
        c1 = create_context("case_1", window_kind=ContextWindowKind.FOCUSED)
        c2 = create_context("case_1", window_kind=ContextWindowKind.FOCUSED)
        assert c1.context_id == c2.context_id
        assert c1.summary == c2.summary

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ContextCompositionError, match="investigation id"):
            create_context("")

    def test_custom_scope_and_window(self) -> None:
        context = create_context(
            "case_1",
            scope=ContextScope.ORGANIZATION,
            window_kind=ContextWindowKind.TEMPORAL,
        )
        assert context.scope == ContextScope.ORGANIZATION
        assert context.window.kind == ContextWindowKind.TEMPORAL


class TestSchemaVersion:
    def test_v2_context_validates(self) -> None:
        context = create_context("case_1", schema_version=2)
        assert context.schema_version == 2
        assert validate(context).valid

    def test_v2_identity_bundle_validates(self) -> None:
        identity = context_identity(
            "case_1", ContextWindowKind.COMPLETE, schema_version=2
        )
        assert identity.schema_version == 2
        assert validate(identity).valid

    def test_v2_change_window_preserves_version(self) -> None:
        context = create_context(
            "case_1", window_kind=ContextWindowKind.FOCUSED, schema_version=2
        )
        updated = change_window(context, ContextWindowKind.TEMPORAL)
        assert updated.schema_version == 2
        assert validate(updated).valid


class TestAddItem:
    def test_adds_item(self) -> None:
        context = create_context("case_1")
        updated = add_item(context, _item())
        assert len(updated.items) == 1
        assert updated.summary.item_count == 1
        assert updated.summary.evidence_count == 1

    def test_replaces_existing(self) -> None:
        context = create_context("case_1")
        context = add_item(context, _item("item_1"))
        updated = add_item(
            context,
            ContextItem(
                item_id="item_1",
                kind=ContextItemKind.CLAIM,
                reference="claim_1",
                priority=0.9,
            ),
        )
        assert len(updated.items) == 1
        assert updated.items[0].kind == ContextItemKind.CLAIM

    def test_immutable(self) -> None:
        context = create_context("case_1")
        add_item(context, _item())
        assert len(context.items) == 0


class TestRemoveItem:
    def test_removes_item(self) -> None:
        context = create_context("case_1")
        context = add_item(context, _item())
        updated = remove_item(context, "item_1")
        assert len(updated.items) == 0
        assert updated.summary.item_count == 0

    def test_item_not_found(self) -> None:
        context = create_context("case_1")
        with pytest.raises(ContextNotFoundError, match="not found"):
            remove_item(context, "item_missing")

    def test_immutable(self) -> None:
        context = create_context("case_1")
        context = add_item(context, _item())
        remove_item(context, "item_1")
        assert len(context.items) == 1


class TestChangeWindow:
    def test_changes_window(self) -> None:
        context = create_context("case_1", window_kind=ContextWindowKind.FOCUSED)
        context = add_item(context, _item())
        updated = change_window(context, ContextWindowKind.TEMPORAL)
        assert updated.window.kind == ContextWindowKind.TEMPORAL
        assert updated.summary.window_kind == ContextWindowKind.TEMPORAL

    def test_new_identity(self) -> None:
        context = create_context("case_1", window_kind=ContextWindowKind.FOCUSED)
        updated = change_window(context, ContextWindowKind.DECISION)
        assert updated.context_id != context.context_id
        assert updated.context_id == create_identity("case_1", ContextWindowKind.DECISION)

    def test_preserves_items(self) -> None:
        context = create_context("case_1")
        context = add_item(context, _item())
        updated = change_window(context, ContextWindowKind.FOCUSED)
        assert len(updated.items) == 1


class TestChangeScope:
    def test_changes_scope(self) -> None:
        context = create_context("case_1", scope=ContextScope.LOCAL)
        updated = change_scope(context, ContextScope.PROJECT)
        assert updated.scope == ContextScope.PROJECT
        assert updated.summary.scope == ContextScope.PROJECT

    def test_identity_unchanged(self) -> None:
        context = create_context("case_1")
        updated = change_scope(context, ContextScope.ENGINE)
        assert updated.context_id == context.context_id


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        context = create_context("case_1")
        context = add_item(context, _item("ev_1"))
        context = add_item(context, ContextItem(item_id="cl_1", kind=ContextItemKind.CLAIM, reference="claim_1"))
        context = add_item(context, ContextItem(item_id="en_1", kind=ContextItemKind.ENTITY, reference="entity_1"))
        summary = derive_summary(context)
        assert isinstance(summary, ContextSummary)
        assert summary.item_count == 3
        assert summary.evidence_count == 1
        assert summary.claim_count == 1
        assert summary.entity_count == 1

    def test_rejects_none(self) -> None:
        with pytest.raises(ContextCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_context(self) -> None:
        assert validate(create_context("case_1")).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = ContextIdentity(
            context_id=create_identity("case_1", ContextWindowKind.FOCUSED),
            investigation_id="case_1",
            window_kind=ContextWindowKind.FOCUSED,
        )
        assert validate(identity).valid

    def test_item(self) -> None:
        assert validate(_item()).valid

    def test_window(self) -> None:
        context = create_context("case_1")
        assert validate(context.window).valid

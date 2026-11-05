"""Tests for ERIE-NEXT-003 — the ERIE Docket.

An ERIE Docket is the first-class immutable provenance record of a specific
evidence/retrieval compilation. This slice proves the object, its
deterministic ``docket_`` identity, reference-only membership, unresolved-area
preservation, derived-output references, and non-raising validation.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from erie.docket import (
    Docket,
    ValidationIssue,
    canonical_docket_id,
    create_docket,
    is_docket_id,
    validate_docket,
)
from erie.docket.exceptions import DocketCompositionError, DocketIdentityError

EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"
EVIDENCE_C = "canonical_ccc"


def _raw_docket(**kwargs: Any) -> Docket:
    """Build a Docket bypassing ``__post_init__`` bounds checks.

    Mirrors an object arriving through a boundary that does not re-run
    construction checks (for example a future deserialization path), so the
    non-raising validation layer can be exercised on malformed state.
    """
    fields: dict[str, Any] = {
        "docket_id": "",
        "target": "",
        "member_evidence_ids": (),
        "source_ids": (),
        "retrieval_context_id": None,
        "parent_docket_id": None,
        "unresolved": (),
        "derived_output_ids": (),
        "revision": 1,
    }
    fields.update(kwargs)
    raw = object.__new__(Docket)
    for name, value in fields.items():
        object.__setattr__(raw, name, value)
    return raw


class TestDocketIdentity:
    def test_creates_deterministic_docket_identity(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        assert is_docket_id(docket.docket_id)
        assert docket.docket_id.startswith("docket_")

    def test_same_structural_input_creates_same_id(self) -> None:
        first = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        second = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        assert first.docket_id == second.docket_id

    def test_member_order_does_not_change_identity(self) -> None:
        forward = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        reversed_ = create_docket("establish timeline", (EVIDENCE_B, EVIDENCE_A))
        assert forward.docket_id == reversed_.docket_id

    def test_changed_member_set_changes_identity(self) -> None:
        two = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        three = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B, EVIDENCE_C))
        assert two.docket_id != three.docket_id

    def test_identity_is_context_and_parent_aware(self) -> None:
        base = create_docket("establish timeline", (EVIDENCE_A,))
        contextual = create_docket(
            "establish timeline", (EVIDENCE_A,), retrieval_context_id="retrieval_ctx_1"
        )
        child = create_docket(
            "establish timeline", (EVIDENCE_A,), parent_docket_id=base.docket_id
        )
        assert base.docket_id != contextual.docket_id
        assert base.docket_id != child.docket_id

    def test_id_derivation_is_reproducible(self) -> None:
        members = (EVIDENCE_B, EVIDENCE_A)
        expected = canonical_docket_id("establish timeline", tuple(sorted(members)))
        docket = create_docket("establish timeline", members)
        assert docket.docket_id == expected

    def test_id_requires_target_and_nonempty_members(self) -> None:
        with pytest.raises(DocketIdentityError):
            canonical_docket_id("", (EVIDENCE_A,))
        with pytest.raises(DocketIdentityError):
            canonical_docket_id("target", (" ",))


class TestDocketModel:
    def test_docket_is_immutable(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        with pytest.raises(FrozenInstanceError):
            docket.target = "mutated"  # type: ignore[misc]
        with pytest.raises(FrozenInstanceError):
            docket.member_evidence_ids = (EVIDENCE_C,)  # type: ignore[misc]

    def test_stores_references_not_evidence_copies(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        assert docket.member_evidence_ids == (EVIDENCE_A, EVIDENCE_B)
        assert not any("content" in f for f in docket.__dataclass_fields__)
        assert "The contract was signed on June 4." not in repr(docket)

    def test_empty_target_is_invalid(self) -> None:
        with pytest.raises(DocketCompositionError):
            create_docket("", (EVIDENCE_A,))

    def test_empty_member_set_requires_explicit_no_support_docket(self) -> None:
        with pytest.raises(DocketCompositionError):
            create_docket("establish timeline", ())
        docket = create_docket("establish timeline", (), allow_empty=True)
        assert docket.member_evidence_ids == ()
        assert is_docket_id(docket.docket_id)
        assert validate_docket(docket).valid

    def test_duplicate_members_are_canonicalized_by_create(self) -> None:
        deduped = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_A))
        assert deduped.member_evidence_ids == (EVIDENCE_A,)
        plain = create_docket("establish timeline", (EVIDENCE_A,))
        assert deduped.docket_id == plain.docket_id

    def test_duplicate_members_direct_construction_is_rejected(self) -> None:
        with pytest.raises(ValueError):
            Docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A, EVIDENCE_A)),
                target="t",
                member_evidence_ids=(EVIDENCE_A, EVIDENCE_A),
            )

    def test_unresolved_areas_are_preserved(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            unresolved=("exact date unknown", "second witness unlocated"),
        )
        assert docket.unresolved == ("exact date unknown", "second witness unlocated")

    def test_derived_output_ids_are_references_only(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            derived_output_ids=("answer_1", "report_2"),
        )
        assert docket.derived_output_ids == ("answer_1", "report_2")
        assert not any("answer" in f for f in docket.__dataclass_fields__)

    def test_parent_self_reference_is_rejected_on_construction(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        with pytest.raises(ValueError):
            Docket(
                docket_id=docket.docket_id,
                target=docket.target,
                member_evidence_ids=docket.member_evidence_ids,
                parent_docket_id=docket.docket_id,
            )


class TestCreateDocket:
    def test_canonicalizes_references(self) -> None:
        docket = create_docket(
            " establish timeline ",
            (" canonical_bbb ", "canonical_aaa"),
            source_ids=("source_x", "source_y", "source_y"),
        )
        assert docket.target == "establish timeline"
        assert docket.member_evidence_ids == (EVIDENCE_A, EVIDENCE_B)
        assert docket.source_ids == ("source_x", "source_y")

    def test_preserves_parent_reference(self) -> None:
        parent = create_docket("establish timeline", (EVIDENCE_A,))
        child = create_docket(
            "refine timeline", (EVIDENCE_A, EVIDENCE_B), parent_docket_id=parent.docket_id
        )
        assert child.parent_docket_id == parent.docket_id

    def test_rejects_empty_reference_entries(self) -> None:
        with pytest.raises(DocketCompositionError):
            create_docket("t", (EVIDENCE_A,), source_ids=("",))
        with pytest.raises(DocketCompositionError):
            create_docket("t", (EVIDENCE_A,), unresolved=("  ",))

    def test_rejects_empty_context_and_parent(self) -> None:
        with pytest.raises(DocketCompositionError):
            create_docket("t", (EVIDENCE_A,), retrieval_context_id=" ")
        with pytest.raises(DocketCompositionError):
            create_docket("t", (EVIDENCE_A,), parent_docket_id="")


class TestDocketValidation:
    def test_valid_docket_passes(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_x",),
            retrieval_context_id="retrieval_ctx_1",
            unresolved=("date unknown",),
            derived_output_ids=("report_2",),
        )
        result = validate_docket(docket)
        assert result.valid
        assert result.issues == ()

    def test_null_docket_fails(self) -> None:
        result = validate_docket(None)
        assert not result
        assert result.issues[0].code == "missing_docket"

    def test_empty_docket_id_is_invalid(self) -> None:
        result = validate_docket(_raw_docket(target="t", member_evidence_ids=(EVIDENCE_A,)))
        assert not result
        assert any(i.code == "empty_docket_id" for i in result.issues)

    def test_invalid_id_prefix_is_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(docket_id="locket_x", target="t", member_evidence_ids=(EVIDENCE_A,))
        )
        assert not result
        assert any(i.code == "invalid_docket_id" for i in result.issues)

    def test_empty_target_is_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(docket_id=canonical_docket_id("t", (EVIDENCE_A,)), target=" ")
        )
        assert not result
        assert any(i.code == "empty_target" for i in result.issues)

    def test_duplicate_members_are_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A, EVIDENCE_A)),
                target="t",
                member_evidence_ids=(EVIDENCE_A, EVIDENCE_A),
            )
        )
        assert any(i.code == "duplicate_member_evidence_ids" for i in result.issues)

    def test_empty_member_is_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A,)),
                target="t",
                member_evidence_ids=("",),
            )
        )
        assert any(i.code == "empty_member_evidence_ids" for i in result.issues)

    def test_parent_self_reference_is_invalid(self) -> None:
        docket_id = canonical_docket_id("establish timeline", (EVIDENCE_A,))
        result = validate_docket(
            _raw_docket(
                docket_id=docket_id,
                target="establish timeline",
                member_evidence_ids=(EVIDENCE_A,),
                parent_docket_id=docket_id,
            )
        )
        assert not result
        assert any(i.code == "self_parent" for i in result.issues)

    def test_invalid_revision_is_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A,)),
                target="t",
                member_evidence_ids=(EVIDENCE_A,),
                revision=0,
            )
        )
        assert not result
        assert any(i.code == "invalid_revision" for i in result.issues)

    def test_empty_derived_output_ids_are_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A,)),
                target="t",
                member_evidence_ids=(EVIDENCE_A,),
                derived_output_ids=(" ",),
            )
        )
        assert any(i.code == "empty_derived_output_ids" for i in result.issues)

    def test_duplicate_derived_output_ids_are_invalid(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id=canonical_docket_id("t", (EVIDENCE_A,)),
                target="t",
                member_evidence_ids=(EVIDENCE_A,),
                derived_output_ids=("report_2", "report_2"),
            )
        )
        assert any(i.code == "duplicate_derived_output_ids" for i in result.issues)

    def test_docket_id_mismatch_is_invalid(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        forged = _raw_docket(
            docket_id="docket_0000000000000000",
            target=docket.target,
            member_evidence_ids=docket.member_evidence_ids,
        )
        result = validate_docket(forged)
        assert not result
        assert any(i.code == "docket_id_mismatch" for i in result.issues)

    def test_validation_issues_are_frozen(self) -> None:
        issue = ValidationIssue(code="c", message="m")
        with pytest.raises(FrozenInstanceError):
            issue.code = "other"  # type: ignore[misc]

class TestMalformedDocketReferences:
    def test_model_rejects_non_string_reference(self) -> None:
        with pytest.raises(ValueError, match="only string"):
            Docket(
                docket_id="docket_raw",
                target="target",
                member_evidence_ids=(None,),  # type: ignore[arg-type]
            )

    def test_validator_rejects_non_string_reference(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id="docket_raw",
                target="target",
                member_evidence_ids=(None,),
            )
        )
        assert not result.valid
        assert any(
            issue.code == "invalid_member_evidence_ids_type"
            for issue in result.issues
        )

    def test_validator_rejects_invalid_reference_collection(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id="docket_raw",
                target="target",
                source_ids=None,
            )
        )
        assert not result.valid
        assert any(
            issue.code == "invalid_source_ids_collection"
            for issue in result.issues
        )

    def test_invalid_member_collection_does_not_raise_during_identity_check(self) -> None:
        result = validate_docket(
            _raw_docket(
                docket_id="docket_raw",
                target="target",
                member_evidence_ids=None,
            )
        )
        assert not result.valid
        assert any(
            issue.code == "invalid_member_evidence_ids_collection"
            for issue in result.issues
        )

    def test_model_rejects_non_string_target_and_non_integer_revision(self) -> None:
        with pytest.raises(ValueError, match="target"):
            Docket("docket_raw", 3, ())  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="integer"):
            Docket("docket_raw", "target", (), revision=True)

    def test_validator_rejects_non_docket_value(self) -> None:
        result = validate_docket("invalid")  # type: ignore[arg-type]
        assert not result.valid
        assert any(issue.code == "invalid_docket_type" for issue in result.issues)

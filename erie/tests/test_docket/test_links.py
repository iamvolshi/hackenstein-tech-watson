"""Tests for ERIE-NEXT-004 — Docket provenance links.

A Docket link is a reference edge, never the thing referenced. This slice
proves the link kinds, the deterministic pure projection, and the
non-raising link validation: empty refs, duplicates, invalid kinds,
unnormalized roles, self-parents, and malformed parent Docket ids.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from erie.docket import (
    Docket,
    DocketLink,
    DocketLinkKind,
    create_docket,
    docket_links,
    validate_docket_links,
)

EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"
EVIDENCE_C = "canonical_ccc"


def _raw_docket(**kwargs: Any) -> Docket:
    """Build a Docket bypassing ``__post_init__`` bounds checks.

    Mirrors an object arriving through a boundary that does not re-run
    construction checks, so the non-raising link validation layer can be
    exercised on malformed state.
    """
    fields: dict[str, Any] = {
        "docket_id": "docket_x",
        "target": "t",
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


def _kinds(links: tuple[DocketLink, ...]) -> list[str]:
    return [link.kind.value for link in links]


class TestDocketLinkProjection:
    def test_projects_member_evidence_links(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        links = docket_links(docket)
        member = [link for link in links if link.kind is DocketLinkKind.MEMBER_EVIDENCE]
        assert [link.ref_id for link in member] == [EVIDENCE_A, EVIDENCE_B]
        assert all(link.role == "" for link in member)

    def test_projects_source_links(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            source_ids=("source_x", "source_y"),
        )
        links = docket_links(docket)
        source = [link for link in links if link.kind is DocketLinkKind.SOURCE]
        assert [link.ref_id for link in source] == ["source_x", "source_y"]

    def test_projects_parent_docket_link(self) -> None:
        parent = create_docket("establish timeline", (EVIDENCE_A,))
        child = create_docket(
            "refine timeline", (EVIDENCE_A, EVIDENCE_B), parent_docket_id=parent.docket_id
        )
        links = docket_links(child)
        parent_links = [link for link in links if link.kind is DocketLinkKind.PARENT_DOCKET]
        assert [link.ref_id for link in parent_links] == [parent.docket_id]
        assert len(parent_links) == 1

    def test_no_parent_means_no_parent_link(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        links = docket_links(docket)
        assert not [link for link in links if link.kind is DocketLinkKind.PARENT_DOCKET]

    def test_projects_derived_output_links(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            derived_output_ids=("answer_1", "report_2"),
        )
        links = docket_links(docket)
        derived = [link for link in links if link.kind is DocketLinkKind.DERIVED_OUTPUT]
        assert [link.ref_id for link in derived] == ["answer_1", "report_2"]

    def test_projects_unresolved_links(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            unresolved=("exact date unknown", "second witness unlocated"),
        )
        links = docket_links(docket)
        unresolved = [link for link in links if link.kind is DocketLinkKind.UNRESOLVED]
        assert [link.ref_id for link in unresolved] == [
            "exact date unknown",
            "second witness unlocated",
        ]

    def test_projection_ordering_is_deterministic(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_C, EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_y", "source_x"),
            unresolved=("u2", "u1"),
            derived_output_ids=("report_2", "answer_1"),
        )
        first = docket_links(docket)
        second = docket_links(docket)
        assert first == second
        assert _kinds(first) == [
            "member_evidence",
            "member_evidence",
            "member_evidence",
            "source",
            "source",
            "derived_output",
            "derived_output",
            "unresolved",
            "unresolved",
        ]

    def test_duplicate_members_are_canonicalized_before_projection(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_A))
        member = [link for link in docket_links(docket) if link.kind is DocketLinkKind.MEMBER_EVIDENCE]
        assert len(member) == 1
        assert member[0].ref_id == EVIDENCE_A

    def test_duplicate_projected_links_are_rejected_by_validation(self) -> None:
        docket = _raw_docket(
            member_evidence_ids=(EVIDENCE_A, EVIDENCE_A),
        )
        assert len(docket_links(docket)) == 2
        result = validate_docket_links(docket)
        assert not result
        assert any(i.code == "duplicate_link" for i in result.issues)

    def test_links_reference_only_never_contain_evidence(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        for link in docket_links(docket):
            assert link.ref_id == EVIDENCE_A
        assert not any("content" in f for f in DocketLink.__dataclass_fields__)
        assert "The contract was signed on June 4." not in repr(docket_links(docket))

    def test_link_is_immutable(self) -> None:
        link = DocketLink(DocketLinkKind.SOURCE, "source_x")
        with pytest.raises(FrozenInstanceError):
            link.ref_id = "mutated"  # type: ignore[misc]
        with pytest.raises(FrozenInstanceError):
            link.kind = DocketLinkKind.UNRESOLVED  # type: ignore[misc]


class TestDocketLinkValidation:
    def test_valid_docket_links_pass(self) -> None:
        parent = create_docket("establish timeline", (EVIDENCE_A,))
        docket = create_docket(
            "refine timeline",
            (EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_x",),
            parent_docket_id=parent.docket_id,
            unresolved=("date unknown",),
            derived_output_ids=("report_2",),
        )
        result = validate_docket_links(docket)
        assert result.valid
        assert result.issues == ()

    def test_null_docket_fails(self) -> None:
        result = validate_docket_links(None)
        assert not result
        assert result.issues[0].code == "missing_docket"

    def test_empty_member_link_ref_is_invalid(self) -> None:
        result = validate_docket_links(_raw_docket(member_evidence_ids=("",)))
        assert not result
        assert any(i.code == "empty_link_ref" for i in result.issues)

    def test_empty_source_ref_is_invalid(self) -> None:
        result = validate_docket_links(_raw_docket(source_ids=(" ",)))
        assert not result
        assert any(i.code == "empty_source_ref" for i in result.issues)

    def test_empty_unresolved_ref_is_invalid(self) -> None:
        result = validate_docket_links(_raw_docket(unresolved=("  ",)))
        assert not result
        assert any(i.code == "empty_unresolved_ref" for i in result.issues)

    def test_empty_derived_output_ref_is_invalid(self) -> None:
        result = validate_docket_links(_raw_docket(derived_output_ids=(" ",)))
        assert not result
        assert any(i.code == "empty_derived_output_ref" for i in result.issues)

    def test_self_parent_link_is_invalid(self) -> None:
        docket_id = "docket_0000000000000001"
        result = validate_docket_links(
            _raw_docket(
                docket_id=docket_id,
                member_evidence_ids=(EVIDENCE_A,),
                parent_docket_id=docket_id,
            )
        )
        assert not result
        assert any(i.code == "self_parent" for i in result.issues)

    def test_malformed_parent_docket_id_is_invalid(self) -> None:
        result = validate_docket_links(
            _raw_docket(
                member_evidence_ids=(EVIDENCE_A,),
                parent_docket_id="not_a_docket",
            )
        )
        assert not result
        assert any(i.code == "malformed_parent_id" for i in result.issues)

    def test_duplicate_source_links_are_invalid(self) -> None:
        result = validate_docket_links(
            _raw_docket(source_ids=("source_x", "source_x"))
        )
        assert not result
        assert any(i.code == "duplicate_link" for i in result.issues)

    def test_invalid_link_kind_is_rejected_on_construction(self) -> None:
        with pytest.raises(ValueError):
            DocketLink(kind=object(), ref_id=EVIDENCE_A)  # type: ignore[arg-type]
        # Python 3.12 considers a matching StrEnum value to be a member;
        # the model contract still requires the enum instance itself.
        with pytest.raises(ValueError):
            DocketLink(kind="member_evidence", ref_id=EVIDENCE_A)  # type: ignore[arg-type]

    def test_unnormalized_role_is_rejected_on_construction(self) -> None:
        with pytest.raises(ValueError):
            DocketLink(DocketLinkKind.SOURCE, "source_x", role=" lead ")
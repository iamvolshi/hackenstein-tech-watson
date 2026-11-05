"""ERIE Docket link validation.

Non-raising validation of the Docket link projection: reference-level
invariants only. No storage checks, no existence checks on referenced
things, no content access — a Docket link is a reference and validation
stays at the reference boundary.

Link validation catches malformed link references: empty link refs (with
kind-specific codes for sources, derived outputs, and unresolved items),
duplicate links, invalid parent self-references, and malformed parent
Docket ids. It never loads the parent or checks that referenced evidence,
sources, or outputs exist — parent references are validated, not resolved.
Invalid link kinds and unnormalized roles are rejected by the
:class:`~erie.docket.links.DocketLink` model itself at construction.
"""

from __future__ import annotations

from erie.docket.links import DocketLinkKind, docket_links
from erie.docket.models import Docket
from erie.docket.validation import ValidationIssue, ValidationResult

__all__ = [
    "validate_docket_links",
]

_DOCKET_ID_PREFIX = "docket_"


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def _empty_ref_code(kind: DocketLinkKind) -> str:
    return {
        DocketLinkKind.MEMBER_EVIDENCE: "empty_link_ref",
        DocketLinkKind.SOURCE: "empty_source_ref",
        DocketLinkKind.PARENT_DOCKET: "empty_parent_ref",
        DocketLinkKind.DERIVED_OUTPUT: "empty_derived_output_ref",
        DocketLinkKind.UNRESOLVED: "empty_unresolved_ref",
    }[kind]


def validate_docket_links(docket: Docket | None) -> ValidationResult:
    """Validate the reference invariants of a Docket's link projection."""
    if docket is None:
        return ValidationResult.fail(
            _issue("missing_docket", "Docket must not be null.")
        )

    issues: list[ValidationIssue] = []

    links = docket_links(docket)
    seen: set[tuple[str, str]] = set()

    for link in links:
        ref = str(link.ref_id).strip()

        if not ref:
            issues.append(
                _issue(
                    _empty_ref_code(link.kind),
                    f"docket link of kind {link.kind.value} must have a "
                    "non-empty reference.",
                )
            )

        pair = (link.kind.value, ref)
        if pair in seen:
            issues.append(
                _issue(
                    "duplicate_link",
                    f"duplicate docket link ({link.kind.value}, {ref!r}).",
                )
            )
        seen.add(pair)

    if docket.parent_docket_id is not None:
        parent = str(docket.parent_docket_id).strip()
        if not parent:
            issues.append(
                _issue(
                    "empty_parent_ref",
                    "Docket.parent_docket_id must be a non-empty id when provided.",
                )
            )
        elif not parent.startswith(_DOCKET_ID_PREFIX):
            issues.append(
                _issue(
                    "malformed_parent_id",
                    f"parent_docket_id {parent!r} must use the "
                    f"'{_DOCKET_ID_PREFIX}' prefix.",
                )
            )
        elif parent == docket.docket_id:
            issues.append(
                _issue(
                    "self_parent",
                    "Docket.parent_docket_id must not reference the Docket itself.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
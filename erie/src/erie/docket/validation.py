"""ERIE Docket validation.

Non-raising validation of the pure Docket model: structural invariants only.
No storage checks, no network/transport checks, no evidence existence checks —
those belong to the reference/consistency layer, not the pure model layer.

Validation catches malformed compilations: empty Docket id, invalid id prefix,
empty target, duplicate member evidence ids, invalid parent self-reference,
invalid revision, and empty/duplicate derived output references. It also
verifies the stored id matches the deterministic id recomputed from the
Docket's own structural inputs (identity consistency).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.docket.exceptions import DocketIdentityError
from erie.docket.identity import canonical_docket_id
from erie.docket.models import Docket

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_docket",
]

_DOCKET_ID_PREFIX = "docket_"


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an ERIE Docket."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def _validate_refs(name: str, values: tuple[str, ...], issues: list[ValidationIssue]) -> None:
    if not isinstance(values, tuple):
        issues.append(
            _issue(
                f"invalid_{name}_collection",
                f"Docket.{name} must be a tuple of references.",
            )
        )
        return
    refs: list[str] = []
    has_invalid_type = False
    for value in values:
        if not isinstance(value, str):
            has_invalid_type = True
            continue
        refs.append(value.strip())
    if has_invalid_type:
        issues.append(
            _issue(
                f"invalid_{name}_type",
                f"Docket.{name} must contain only string references.",
            )
        )
    if any(not ref for ref in refs):
        issues.append(
            _issue(
                f"empty_{name}",
                f"Docket.{name} must contain non-empty references.",
            )
        )
    if len(refs) != len(set(refs)):
        issues.append(
            _issue(
                f"duplicate_{name}",
                f"Docket.{name} must not contain duplicate references.",
            )
        )


def validate_docket(docket: Docket | None) -> ValidationResult:
    """Validate the structural invariants of an :class:`Docket`."""
    if docket is None:
        return ValidationResult.fail(
            _issue("missing_docket", "Docket must not be null.")
        )
    if not isinstance(docket, Docket):
        return ValidationResult.fail(
            _issue("invalid_docket_type", "Docket has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(docket.docket_id, str) or not docket.docket_id.strip():
        issues.append(_issue("empty_docket_id", "Docket.docket_id must be a non-empty string."))
    elif not docket.docket_id.startswith(_DOCKET_ID_PREFIX):
        issues.append(
            _issue(
                "invalid_docket_id",
                f"Docket.docket_id must use the '{_DOCKET_ID_PREFIX}' prefix.",
            )
        )

    if not isinstance(docket.target, str) or not docket.target.strip():
        issues.append(_issue("empty_target", "Docket.target must be a non-empty string."))

    _validate_refs("member_evidence_ids", docket.member_evidence_ids, issues)
    _validate_refs("source_ids", docket.source_ids, issues)
    _validate_refs("unresolved", docket.unresolved, issues)
    _validate_refs("derived_output_ids", docket.derived_output_ids, issues)

    if type(docket.revision) is not int or docket.revision < 1:
        issues.append(_issue("invalid_revision", "Docket.revision must be an integer >= 1."))

    if docket.retrieval_context_id is not None and (
        not isinstance(docket.retrieval_context_id, str)
        or not docket.retrieval_context_id.strip()
    ):
        issues.append(
            _issue(
                "invalid_retrieval_context",
                "Docket.retrieval_context_id must be a non-empty id when provided.",
            )
        )

    if docket.parent_docket_id is not None:
        if not isinstance(docket.parent_docket_id, str) or not docket.parent_docket_id.strip():
            issues.append(
                _issue(
                    "invalid_parent",
                    "Docket.parent_docket_id must be a non-empty id when provided.",
                )
            )
        elif docket.parent_docket_id == docket.docket_id:
            issues.append(
                _issue(
                    "self_parent",
                    "Docket.parent_docket_id must not reference the Docket itself.",
                )
            )

    # Identity consistency: the stored id must equal the deterministic id
    # recomputed from the Docket's own structural inputs.
    can_recompute_identity = (
        isinstance(docket.docket_id, str)
        and bool(docket.docket_id.strip())
        and isinstance(docket.target, str)
        and isinstance(docket.member_evidence_ids, tuple)
        and all(isinstance(value, str) for value in docket.member_evidence_ids)
        and type(docket.revision) is int
        and docket.revision >= 1
        and (docket.retrieval_context_id is None or isinstance(docket.retrieval_context_id, str))
        and (docket.parent_docket_id is None or isinstance(docket.parent_docket_id, str))
    )
    if can_recompute_identity:
        try:
            expected = canonical_docket_id(
                docket.target,
                docket.member_evidence_ids,
                retrieval_context_id=docket.retrieval_context_id,
                parent_docket_id=docket.parent_docket_id,
                revision=docket.revision,
            )
        except DocketIdentityError:
            expected = None
        if expected is not None and expected != docket.docket_id:
            issues.append(
                _issue(
                    "docket_id_mismatch",
                    f"docket_id {docket.docket_id!r} does not match the "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
"""Context-domain validation.

Engine invariants only. No infrastructure validation, no retrieval checks.
Validation recomputes deterministic identity and checks structural invariants:
unique context items, valid references, scope consistency, window consistency,
and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.context.identity import (
    canonical_context_id as _canonical_context_id,
)
from erie.context.identity import (
    normalize_investigation_id,
)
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

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_context",
    "validate_context_identity",
    "validate_context_item",
    "validate_context_window",
    "validate_context_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a context object."""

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


def compute_summary(context: Context) -> ContextSummary:
    """Derive the context summary deterministically from a context."""
    counts: dict[ContextItemKind, int] = {}
    for item in context.items:
        counts[item.kind] = counts.get(item.kind, 0) + 1

    return ContextSummary(
        context_id=context.context_id,
        scope=context.scope,
        window_kind=context.window.kind,
        item_count=len(context.items),
        evidence_count=counts.get(ContextItemKind.EVIDENCE, 0),
        claim_count=counts.get(ContextItemKind.CLAIM, 0),
        entity_count=counts.get(ContextItemKind.ENTITY, 0),
        relationship_count=counts.get(ContextItemKind.RELATIONSHIP, 0),
        investigation_count=counts.get(ContextItemKind.INVESTIGATION, 0),
    )


def validate_context_identity(identity: ContextIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`ContextIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ContextIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.context_id or not identity.context_id.startswith("context_"):
        issues.append(
            _issue("invalid_context_id", "context_id must be a 'context_' id.")
        )

    if not identity.investigation_id or not str(identity.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if not isinstance(identity.window_kind, ContextWindowKind):
        issues.append(
            _issue(
                "invalid_window_kind",
                f"Unknown window kind {identity.window_kind!r}.",
            )
        )

    if normalize_investigation_id(identity.investigation_id) and isinstance(identity.window_kind, ContextWindowKind):
        expected = _canonical_context_id(
            identity.investigation_id,
            identity.window_kind,
            schema_version=identity.schema_version,
        )
        if identity.context_id != expected:
            issues.append(
                _issue(
                    "context_id_mismatch",
                    f"context_id {identity.context_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_context_item(item: ContextItem | None) -> ValidationResult:
    """Validate a :class:`ContextItem`: id, kind, reference, bounds."""
    if item is None:
        return ValidationResult.fail(
            _issue("missing_item", "ContextItem must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not item.item_id or not str(item.item_id).strip():
        issues.append(_issue("missing_item_id", "ContextItem.item_id is required."))

    if not isinstance(item.kind, ContextItemKind):
        issues.append(_issue("invalid_kind", f"Unknown item kind {item.kind!r}."))

    if not item.reference or not str(item.reference).strip():
        issues.append(
            _issue("missing_reference", "ContextItem.reference is required.")
        )

    if item.priority < 0.0 or item.priority > 1.0:
        issues.append(
            _issue(
                "priority_out_of_range",
                f"Priority must be in [0, 1], got {item.priority}.",
            )
        )

    if item.relevance < 0.0 or item.relevance > 1.0:
        issues.append(
            _issue(
                "relevance_out_of_range",
                f"Relevance must be in [0, 1], got {item.relevance}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_context_window(window: ContextWindow | None) -> ValidationResult:
    """Validate a :class:`ContextWindow`: id, kind."""
    if window is None:
        return ValidationResult.fail(
            _issue("missing_window", "ContextWindow must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not window.window_id or not str(window.window_id).strip():
        issues.append(_issue("missing_window_id", "ContextWindow.window_id is required."))

    if not isinstance(window.kind, ContextWindowKind):
        issues.append(
            _issue("invalid_window_kind", f"Unknown window kind {window.kind!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_context_summary(summary: ContextSummary | None) -> ValidationResult:
    """Validate a :class:`ContextSummary`: counts and scope/window."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.scope, ContextScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {summary.scope!r}."))

    if not isinstance(summary.window_kind, ContextWindowKind):
        issues.append(
            _issue("invalid_window_kind", f"Unknown window kind {summary.window_kind!r}.")
        )

    for name in (
        "item_count",
        "evidence_count",
        "claim_count",
        "entity_count",
        "relationship_count",
        "investigation_count",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"ContextSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: ContextSummary, computed: ContextSummary) -> bool:
    return (
        stored.context_id == computed.context_id
        and stored.scope == computed.scope
        and stored.window_kind == computed.window_kind
        and stored.item_count == computed.item_count
        and stored.evidence_count == computed.evidence_count
        and stored.claim_count == computed.claim_count
        and stored.entity_count == computed.entity_count
        and stored.relationship_count == computed.relationship_count
        and stored.investigation_count == computed.investigation_count
    )


def validate_context(context: Context | None) -> ValidationResult:
    """Validate a :class:`Context`: identity, items, window, summary."""
    if context is None:
        return ValidationResult.fail(
            _issue("missing_context", "Context must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not context.context_id or not context.context_id.startswith("context_"):
        issues.append(
            _issue("invalid_context_id", "context_id must be a 'context_' id.")
        )

    if not context.investigation_id or not str(context.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if normalize_investigation_id(context.investigation_id):
        expected = _canonical_context_id(
            context.investigation_id,
            context.window.kind,
            schema_version=context.schema_version,
        )
        if context.context_id != expected:
            issues.append(
                _issue(
                    "context_id_mismatch",
                    f"context_id {context.context_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(context.scope, ContextScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {context.scope!r}."))

    window_result = validate_context_window(context.window)
    for issue in window_result.issues:
        issues.append(issue)

    item_ids: set[str] = set()
    for i, item in enumerate(context.items):
        item_result = validate_context_item(item)
        for issue in item_result.issues:
            issues.append(_issue(issue.code, f"Item {i}: {issue.message}"))
        if item.item_id in item_ids:
            issues.append(
                _issue("duplicate_item_id", f"Duplicate item_id {item.item_id!r}.")
            )
        item_ids.add(item.item_id)

    # Summary consistency.
    computed_summary = compute_summary(context)
    if not _summary_fields_match(context.summary, computed_summary):
        issues.append(
            _issue("summary_consistency", "Context.summary must match the derived summary.")
        )
    summary_result = validate_context_summary(context.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))

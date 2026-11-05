"""Rule domain entity and semantic scope isolation.

ELLE rules represent compact, durable, operational lessons formed from developmental
experience. Each rule is bound to a specific RuleScope (e.g. Project or Persona level)
and retains linkage to its developmental provenance/ancestry.

Semantic scope isolation guarantees that Project-scoped operational learning cannot
leak into or contaminate Persona-scoped operations or foreign Project contexts,
while permitting Persona-level rules to inform broader operational contexts.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping, Optional, Sequence

from elle._internal import (
    _freeze,
    _now_utc,
    _require_datetime,
    _require_instance,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
    _require_unit_interval,
    _sequence,
)
from elle.domain.ancestry import AncestryNode, ProvenanceTrace
from elle.domain.scope import RuleScope, ScopeLevel


@dataclass(frozen=True)
class Rule:
    """Compact durable operational lesson with developmental ancestry.

    Attributes:
        rule_id: Unique identifier for the rule.
        directive: Compact normative lesson or guidance statement.
        scope: Semantic scope determining rule applicability boundary.
        provenance_trace: Immutable ancestry trace recording developmental derivation.
        rationale: Explanatory context or justification for the rule.
        confidence: Calibrated confidence score in [0.0, 1.0].
        tags: Immutable sequence of descriptive classification tags.
        metadata: Immutable key-value metadata mapping.
        created_at: UTC timestamp when the rule was formed.
    """

    rule_id: str
    directive: str
    scope: RuleScope
    provenance_trace: Optional[ProvenanceTrace] = None
    rationale: str = ""
    confidence: float = 1.0
    tags: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.rule_id, "rule_id and directive cannot be empty")
        _require_non_blank_str(self.directive, "rule_id and directive cannot be empty")
        _require_unit_interval(
            self.confidence, f"confidence must be between 0.0 and 1.0, got {self.confidence}"
        )
        object.__setattr__(self, "tags", _sequence(self.tags, "tags"))
        if any(not isinstance(tag, str) for tag in self.tags):
            raise TypeError("tags must contain strings")
        _require_instance(self.scope, RuleScope, "scope must be a RuleScope")
        _require_instance(self.rationale, str, "rationale must be a string")
        _require_datetime(self.created_at, "created_at must be a datetime")
        _require_mapping(self.metadata, "metadata must be a mapping")
        if self.provenance_trace is not None:
            _require_instance(
                self.provenance_trace,
                ProvenanceTrace,
                "provenance_trace must be a ProvenanceTrace or None",
            )
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @classmethod
    def create(
        cls,
        directive: str,
        scope: RuleScope,
        provenance_trace: Optional[ProvenanceTrace] = None,
        rationale: str = "",
        confidence: float = 1.0,
        tags: Optional[Sequence[str]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        rule_id: Optional[str] = None,
        created_at: Optional[datetime] = None,
    ) -> Rule:
        """Factory method to create an immutable Rule instance."""
        if rule_id is not None:
            _require_non_empty_str(rule_id, "rule_id must be non-empty when provided")
        return cls(
            rule_id=rule_id if rule_id is not None else str(uuid.uuid4()),
            directive=directive,
            scope=scope,
            provenance_trace=provenance_trace,
            rationale=rationale,
            confidence=confidence,
            tags=_sequence(tags, "tags") if tags is not None else (),
            metadata=dict(metadata) if metadata is not None else {},
            created_at=created_at if created_at is not None else _now_utc(),
        )

    def id(self) -> str:
        """Return the unique identifier of the rule."""
        return self.rule_id

    def get_ancestry_nodes(self) -> tuple[AncestryNode, ...]:
        """Return all ancestry nodes in the provenance trace if present."""
        if self.provenance_trace is None:
            return ()
        return self.provenance_trace.nodes

    def is_applicable_to(self, operational_scope: RuleScope) -> bool:
        """Check if this rule can be applied in the given operational scope."""
        return is_scope_compatible(self.scope, operational_scope)


def is_scope_compatible(rule_scope: RuleScope, operational_scope: RuleScope) -> bool:
    """Determine whether a rule in `rule_scope` is semantically accessible within `operational_scope`.

    Rules enforcing semantic scope isolation:
    1. Project-scoped rules MUST NOT contaminate Persona-scoped operations.
       If `operational_scope` is PERSONA, only matching PERSONA rules are compatible.
    2. Foreign Project rules MUST NOT bleed across project boundaries.
       A PROJECT rule is compatible with a PROJECT operational scope only if
       identifiers and namespaces match exactly.
    3. Persona-scoped rules MAY inform Project-scoped operations within the
       same namespace.
    """
    if not isinstance(rule_scope, RuleScope) or not isinstance(operational_scope, RuleScope):
        return False
    if rule_scope.namespace != operational_scope.namespace:
        return False

    if operational_scope.level not in (ScopeLevel.PERSONA, ScopeLevel.PROJECT):
        return rule_scope == operational_scope

    # If the operational scope is PERSONA-level:
    if operational_scope.level == ScopeLevel.PERSONA:
        # Project rules must NEVER contaminate persona operations
        if rule_scope.level != ScopeLevel.PERSONA:
            return False
        # Must match persona scope_id and namespace
        return (
            rule_scope.scope_id == operational_scope.scope_id
            and rule_scope.namespace == operational_scope.namespace
        )

    # If the operational scope is PROJECT-level:
    if operational_scope.level == ScopeLevel.PROJECT:
        if rule_scope.level == ScopeLevel.PROJECT:
            # Project rule only applies to its own project
            return (
                rule_scope.scope_id == operational_scope.scope_id
                and rule_scope.namespace == operational_scope.namespace
            )
        if rule_scope.level == ScopeLevel.PERSONA:
            # Persona rules can inform project scope if namespace matches
            return rule_scope.namespace == operational_scope.namespace

    # Unknown future scope levels do not inherit implicit access.
    return (
        rule_scope.level == operational_scope.level
        and rule_scope.scope_id == operational_scope.scope_id
    )


def filter_applicable_rules(
    rules: Sequence[Rule],
    operational_scope: RuleScope,
) -> tuple[Rule, ...]:
    """Filter rules ensuring strict semantic scope isolation for the operational scope."""
    return tuple(rule for rule in rules if is_scope_compatible(rule.scope, operational_scope))

"""Rule scope isolation primitives for ELLE domain.

Enforces boundary separation between project, persona, and broader execution scopes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping

from elle._internal import _freeze, _require_mapping, _require_non_blank_str


class ScopeLevel(str, Enum):
    """Hierarchy level for rule and observation scoping."""

    PROJECT = "project"
    PERSONA = "persona"


@dataclass(frozen=True, kw_only=True)
class RuleScope:
    """Immutable scope descriptor enforcing developmental isolation."""

    level: ScopeLevel
    scope_id: str
    namespace: str = "default"
    attributes: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        if not isinstance(self.level, ScopeLevel):
            try:
                object.__setattr__(self, "level", ScopeLevel(self.level))
            except ValueError as exc:
                raise ValueError(f"unsupported scope level: {self.level!r}") from exc
        _require_non_blank_str(self.scope_id, "scope_id and namespace must be non-empty strings")
        _require_non_blank_str(
            self.namespace, "scope_id and namespace must be non-empty strings"
        )
        _require_mapping(self.attributes, "attributes must be a mapping")
        # _freeze also validates that mapping keys are strings.
        object.__setattr__(self, "attributes", _freeze(self.attributes))

    def is_isolated_from(self, other: RuleScope) -> bool:
        """Check if this scope is isolated from another scope."""
        if not isinstance(other, RuleScope):
            return True
        if self.namespace != other.namespace:
            return True
        if self.level != other.level:
            return True
        return self.scope_id != other.scope_id

    def permits_access(self, target: RuleScope) -> bool:
        """Evaluate whether this scope can access target scope resources."""
        if not isinstance(target, RuleScope) or self.namespace != target.namespace:
            return False
        if self.level == target.level:
            return self.scope_id == target.scope_id
        return False

    @classmethod
    def project(cls, project_id: str, namespace: str = "default") -> RuleScope:
        """Construct project-level scope."""
        return cls(level=ScopeLevel.PROJECT, scope_id=project_id, namespace=namespace)

    @classmethod
    def persona(cls, persona_id: str, namespace: str = "default") -> RuleScope:
        """Construct persona-level scope."""
        return cls(level=ScopeLevel.PERSONA, scope_id=persona_id, namespace=namespace)

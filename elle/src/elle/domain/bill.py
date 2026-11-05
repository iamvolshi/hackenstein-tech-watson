"""Bill proposition domain entity and legislative boundary enforcement.

In ELLE's architecture:
- Rules emerge operationally within bounded scopes (Project or Persona).
- Bills are explicit propositions introduced for external LAW consideration.
- A Bill is never LAW and cannot autonomously enact or mutate into LAW within ELLE.
- Legislative enactment is exclusively an external authority mechanism.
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
    _sequence,
)
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.scope import RuleScope


@dataclass(frozen=True)
class Bill:
    """Immutable proposition created for external LAW consideration.

    Enforces legislative boundaries:
    - Bills carry propositions, rationales, and provenance traces linking them to
      developmental lessons or operational observations.
    - Bills possess NO autonomous enactment, promotion workflow, or qualification
      threshold mechanisms within ELLE.
    """

    bill_id: str
    title: str
    proposition: str
    scope: RuleScope
    rationale: str = ""
    originating_rule_id: Optional[str] = None
    originating_observation_ids: tuple[str, ...] = ()
    provenance_trace: Optional[ProvenanceTrace] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.bill_id, "bill_id, title, and proposition must be non-empty")
        _require_non_blank_str(self.title, "bill_id, title, and proposition must be non-empty")
        _require_non_blank_str(
            self.proposition, "bill_id, title, and proposition must be non-empty"
        )
        object.__setattr__(
            self,
            "originating_observation_ids",
            _sequence(self.originating_observation_ids, "originating_observation_ids"),
        )
        if len(set(self.originating_observation_ids)) != len(self.originating_observation_ids):
            raise ValueError("originating_observation_ids cannot contain duplicates")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))
        _require_instance(self.scope, RuleScope, "scope must be a RuleScope")
        _require_datetime(self.timestamp, "timestamp must be a datetime")
        _require_instance(self.rationale, str, "rationale must be a string")
        if self.originating_rule_id is not None:
            _require_instance(
                self.originating_rule_id, str, "originating_rule_id must be a string or None"
            )
        if self.provenance_trace is not None:
            _require_instance(
                self.provenance_trace, ProvenanceTrace, "provenance_trace must be a ProvenanceTrace or None"
            )

    @classmethod
    def create(
        cls,
        title: str,
        proposition: str,
        scope: RuleScope,
        rationale: str = "",
        originating_rule_id: Optional[str] = None,
        originating_observation_ids: Optional[Sequence[str]] = None,
        provenance_trace: Optional[ProvenanceTrace] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        bill_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> Bill:
        """Create a new Bill proposition for external consideration."""
        _require_non_blank_str(title, "Bill title cannot be empty")
        _require_non_blank_str(proposition, "Bill proposition cannot be empty")
        if bill_id is not None:
            _require_non_empty_str(bill_id, "bill_id must be non-empty when provided")

        assigned_id = bill_id if bill_id is not None else f"bill-{uuid.uuid4().hex[:12]}"
        assigned_ts = timestamp if timestamp is not None else _now_utc()
        obs_ids = (
            _sequence(originating_observation_ids, "originating_observation_ids")
            if originating_observation_ids is not None
            else ()
        )
        meta = dict(metadata) if metadata is not None else {}

        return cls(
            bill_id=assigned_id,
            title=title.strip(),
            proposition=proposition.strip(),
            scope=scope,
            rationale=rationale,
            originating_rule_id=originating_rule_id,
            originating_observation_ids=obs_ids,
            provenance_trace=provenance_trace,
            metadata=meta,
            timestamp=assigned_ts,
        )

    def id(self) -> str:
        """Return the unique identifier of the Bill."""
        return self.bill_id

    @property
    def is_law(self) -> bool:
        """A Bill is never LAW; this always evaluates to False."""
        return False

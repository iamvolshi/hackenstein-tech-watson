"""Fast Learning Path for authoritative Rule and legislative Bill establishment.

Authoritative instructions map directly into active Rules (and non-enacting Bills
when explicitly requested) with auditable provenance and scope assignment, without
fabricating experiential events, parcels, gossip items, or developmental maturity rituals.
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
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.bill import Bill
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope


@dataclass(frozen=True)
class AuthoritativeInstruction:
    """Authoritative instruction ingested directly into operational governance."""

    directive: str
    scope: RuleScope
    authority_source: str = "direct_authority"
    rationale: str = ""
    confidence: float = 1.0
    tags: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
    instruction_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        _require_non_blank_str(self.directive, "directive must not be empty")
        _require_non_blank_str(self.authority_source, "authority_source must be a non-empty string")
        _require_non_empty_str(self.instruction_id, "instruction_id must be a non-empty string")
        _require_datetime(self.timestamp, "timestamp must be a datetime")
        _require_instance(self.rationale, str, "rationale must be a string")
        _require_unit_interval(
            self.confidence, "confidence must be between 0.0 and 1.0"
        )
        _require_instance(self.scope, RuleScope, "scope must be a RuleScope")
        object.__setattr__(self, "tags", _sequence(self.tags, "tags"))
        if any(not isinstance(tag, str) for tag in self.tags):
            raise TypeError("tags must contain strings")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @classmethod
    def create(
        cls,
        directive: str,
        scope: RuleScope,
        authority_source: str = "direct_authority",
        rationale: str = "",
        confidence: float = 1.0,
        tags: Optional[Sequence[str]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        instruction_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> AuthoritativeInstruction:
        if instruction_id is not None:
            _require_non_empty_str(
                instruction_id, "instruction_id must be a non-empty string when provided"
            )
        return cls(
            directive=directive.strip(),
            scope=scope,
            authority_source=authority_source,
            rationale=rationale,
            confidence=confidence,
            tags=_sequence(tags, "tags") if tags is not None else (),
            metadata=dict(metadata or {}),
            instruction_id=(instruction_id if instruction_id is not None else str(uuid.uuid4())),
            timestamp=timestamp if timestamp is not None else _now_utc(),
        )


def enact_authoritative_rule(
    instruction: AuthoritativeInstruction,
    *,
    rule_id: Optional[str] = None,
    provenance_trace: Optional[ProvenanceTrace] = None,
    extra_tags: Optional[Sequence[str]] = None,
    extra_metadata: Optional[Mapping[str, Any]] = None,
) -> tuple[Rule, ProvenanceTrace]:
    """Directly enact an authoritative Rule from an authoritative instruction.

    Establishes deterministic Rule state with unambiguous provenance tracing and
    preserves auditability without fabricating developmental gossip or mock turns.
    """
    trace_meta = {
        "instruction_id": instruction.instruction_id,
        "authority_source": instruction.authority_source,
        "enacted_at": instruction.timestamp.isoformat(),
        "pathway": "fast_path",
    }

    if provenance_trace is None:
        trace = ProvenanceTrace.create_root(
            "authoritative_instruction",
            metadata=trace_meta,
        )
    else:
        trace = provenance_trace.extend(
            "authoritative_enactment",
            metadata=trace_meta,
        )

    effective_tags: list[str] = [
        "fast_path",
        "authoritative",
        f"authority:{instruction.authority_source}",
    ]
    for tag in instruction.tags:
        if tag not in effective_tags:
            effective_tags.append(tag)
    for tag in _sequence(extra_tags, "extra_tags") if extra_tags is not None else ():
        if tag not in effective_tags:
            effective_tags.append(tag)

    combined_metadata: dict[str, Any] = dict(instruction.metadata)
    if extra_metadata:
        combined_metadata.update(extra_metadata)
    combined_metadata["authoritative_instruction_id"] = instruction.instruction_id
    combined_metadata["authority_source"] = instruction.authority_source
    combined_metadata["learning_pathway"] = "fast_path"

    rule = Rule.create(
        directive=instruction.directive,
        scope=instruction.scope,
        provenance_trace=trace,
        rationale=instruction.rationale,
        confidence=instruction.confidence,
        tags=tuple(effective_tags),
        metadata=combined_metadata,
        rule_id=rule_id,
    )

    return rule, trace


def create_authoritative_bill(
    instruction: AuthoritativeInstruction,
    *,
    title: Optional[str] = None,
    bill_id: Optional[str] = None,
    originating_rule_id: Optional[str] = None,
    provenance_trace: Optional[ProvenanceTrace] = None,
    extra_metadata: Optional[Mapping[str, Any]] = None,
) -> tuple[Bill, ProvenanceTrace]:
    """Create a non-enacting legislative Bill representation from an authoritative instruction."""
    trace_meta = {
        "instruction_id": instruction.instruction_id,
        "authority_source": instruction.authority_source,
        "proposed_at": instruction.timestamp.isoformat(),
        "pathway": "fast_path_bill",
    }

    if provenance_trace is None:
        trace = ProvenanceTrace.create_root(
            "authoritative_instruction_bill",
            metadata=trace_meta,
        )
    else:
        trace = provenance_trace.extend(
            "authoritative_bill_proposal",
            metadata=trace_meta,
        )

    bill_title = title or f"Authoritative Instruction ({instruction.authority_source})"
    metadata = dict(instruction.metadata)
    if extra_metadata:
        metadata.update(extra_metadata)
    metadata["authority_source"] = instruction.authority_source
    metadata["instruction_id"] = instruction.instruction_id
    metadata["learning_pathway"] = "fast_path"

    bill = Bill.create(
        title=bill_title,
        proposition=instruction.directive,
        scope=instruction.scope,
        rationale=instruction.rationale,
        originating_rule_id=originating_rule_id,
        provenance_trace=trace,
        metadata=metadata,
        bill_id=bill_id,
    )

    return bill, trace


def enact_authoritative_bill(
    instruction: AuthoritativeInstruction,
    *,
    title: Optional[str] = None,
    rule_id: Optional[str] = None,
    bill_id: Optional[str] = None,
    provenance_trace: Optional[ProvenanceTrace] = None,
    extra_tags: Optional[Sequence[str]] = None,
    extra_metadata: Optional[Mapping[str, Any]] = None,
) -> tuple[Rule, Bill, ProvenanceTrace]:
    """Enact an authoritative Rule and create a matching legislative Bill record."""
    rule, trace = enact_authoritative_rule(
        instruction,
        rule_id=rule_id,
        provenance_trace=provenance_trace,
        extra_tags=extra_tags,
        extra_metadata=extra_metadata,
    )
    bill, updated_trace = create_authoritative_bill(
        instruction,
        title=title,
        bill_id=bill_id,
        originating_rule_id=rule.id(),
        provenance_trace=trace,
        extra_metadata=extra_metadata,
    )
    return rule, bill, updated_trace

"""Chronos event ledger.

CHRONOS-012 — the second canonical ledger. The Noun Ledger answers "What
exists?"; the Event Ledger answers:

> What happened?

Events are change; relationships are state. ``Alice hired Acme`` is evidence;
``Alice works_for Acme`` is the abstraction projected from event history.
This ledger records the change — the evidence — directly.

- ``discover_event`` records a deterministic event (subject acted on object at
  when) with supporting evidence. Repeated discovery never duplicates;
  discovery with no new evidence is a no-op. Existence precedes events:
  participants must exist unless the canonical placeholder stands in for
  them — even events may be partially known.
- Events evolve independently of their participants (1-9 maturity, full
  evolution cycle).
- ``resolve_event_placeholder`` fills a placeholder subject, object, or when
  in place — identity preserved, provenance recorded, never inference.
- ``events_between`` / ``events_of`` answer "What happened involving these
  things?"; ``unresolved_events`` maintains the event frontier.

No timelines, causality, reasoning, or summaries are implemented here — the
action vocabulary is architectural, and discovery semantics arrive later.
"""

from __future__ import annotations

from typing import Iterable

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosNotFoundError,
    ChronosStateError,
)
from erie.chronos.identity import (
    canonical_event_checksum,
    canonical_event_id,
    canonical_evidence_id,
    normalize_object_key,
)
from erie.chronos.lifecycle import (
    _finalize,
    _find_object,
    _rebuild_world,
    _require_world_state,
)
from erie.chronos.models import (
    MATURITY_MAX,
    ChronosWorld,
    Event,
    EventAction,
    EventEvidence,
    EventField,
    EvolutionState,
    PlaceholderProvenance,
    WorldState,
    is_placeholder,
)
from erie.chronos.validation import (
    EVOLUTION_STATE_TRANSITIONS,
    validate_event,
    validate_event_evidence,
    validate_state_transition,
)

__all__ = [
    "EventAction",
    "EventField",
    "advance_event_maturity",
    "begin_event_evolution",
    "discover_event",
    "events_between",
    "events_of",
    "resolve_event_placeholder",
    "stabilize_event",
    "unresolved_events",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})


def _find_event(world: ChronosWorld, event_id: str) -> Event:
    for event in world.events:
        if event.event_id == event_id:
            return event
    raise ChronosNotFoundError(f"Event {event_id!r} not found.")


def _replace_event(world: ChronosWorld, event: Event) -> ChronosWorld:
    new_events = tuple(
        event if existing.event_id == event.event_id else existing
        for existing in world.events
    )
    return _finalize(_rebuild_world(world, events=new_events))


def _event_evidence_for(reference: str, description: str = "") -> EventEvidence:
    evidence = EventEvidence(
        evidence_id=canonical_evidence_id(reference),
        reference=reference,
        description=description,
    )
    result = validate_event_evidence(evidence)
    if not result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in result.issues))
    return evidence


def _normalize_evidence(
    evidence: Iterable[str | EventEvidence] | None,
) -> list[EventEvidence]:
    if not evidence:
        raise ChronosCompositionError(
            "At least one piece of evidence is required to record an event."
        )
    normalized: list[EventEvidence] = []
    for item in evidence:
        if item is None:
            raise ChronosCompositionError("Evidence must not be None.")
        if isinstance(item, EventEvidence):
            reference = item.reference
            description = item.description
        else:
            reference = str(item)
            description = ""
        if not normalize_object_key(reference):
            raise ChronosCompositionError(
                "An evidence reference is required for an event."
            )
        normalized.append(_event_evidence_for(reference, description))
    return normalized


def discover_event(
    world: ChronosWorld,
    subject_id: str,
    action: EventAction,
    object_id: str,
    *,
    when: str = "",
    evidence: Iterable[str | EventEvidence] | None = None,
) -> ChronosWorld:
    """Record a deterministic event (immutable).

    Existence precedes events: real participants must exist in the world.
    Either participant (never both) or the temporal reference may be the
    canonical placeholder — partially known events are valid knowledge. A new
    event starts at maturity 1 (dormant) with its evidence and checksum.
    Recording an existing event enriches it with new evidence only — never
    recreating, never duplicating, no-op when nothing is new.
    """
    if world is None:
        raise ChronosCompositionError("Cannot discover events on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if not isinstance(action, EventAction):
        raise ChronosCompositionError(f"Unknown event action {action!r}.")

    if is_placeholder(subject_id) and is_placeholder(object_id):
        raise ChronosCompositionError(
            "An event may not have two unresolved participant placeholders."
        )
    if not is_placeholder(subject_id):
        _find_object(world, subject_id)
    if not is_placeholder(object_id):
        _find_object(world, object_id)

    evidence_items = _normalize_evidence(evidence)
    references = [item.reference for item in evidence_items]

    event_id = canonical_event_id(
        world.world_id, subject_id, action, object_id, when
    )

    existing: Event | None = None
    for event in world.events:
        if event.event_id == event_id:
            existing = event
            break

    if existing is None:
        event = Event(
            event_id=event_id,
            subject_id=subject_id,
            action=action,
            object_id=object_id,
            when=when,
            evidence=tuple(evidence_items),
            maturity=1,
            evolution_state=EvolutionState.DORMANT,
            advancement_count=0,
            stable_runs=0,
            resolution_provenance="",
            resolution_reference="",
            resolution_field="",
            checksum=canonical_event_checksum(
                subject_id, action, object_id, when, tuple(references)
            ),
        )
    else:
        known = {item.reference for item in existing.evidence}
        fresh = [item for item in evidence_items if item.reference not in known]
        if not fresh:
            return world
        combined = existing.evidence + tuple(fresh)
        event = Event(
            event_id=existing.event_id,
            subject_id=existing.subject_id,
            action=existing.action,
            object_id=existing.object_id,
            when=existing.when,
            evidence=combined,
            maturity=existing.maturity,
            evolution_state=existing.evolution_state,
            advancement_count=existing.advancement_count,
            stable_runs=existing.stable_runs,
            resolution_provenance=existing.resolution_provenance,
            resolution_reference=existing.resolution_reference,
            resolution_field=existing.resolution_field,
            checksum=canonical_event_checksum(
                existing.subject_id,
                existing.action,
                existing.object_id,
                existing.when,
                tuple(item.reference for item in combined),
            ),
        )

    result = validate_event(event)
    if not result.valid:
        raise ChronosCompositionError("; ".join(i.message for i in result.issues))

    if existing is None:
        return _finalize(
            _rebuild_world(world, events=world.events + (event,))
        )
    return _replace_event(world, event)


def _require_event_evolving(event: Event, event_id: str) -> None:
    if event.evolution_state != EvolutionState.EVOLVING:
        raise ChronosStateError(
            f"Event {event_id!r} must be evolving to perform this operation "
            f"(state: {event.evolution_state.value})."
        )


def _evolve_event(
    world: ChronosWorld,
    target: Event,
    *,
    evolution_state: EvolutionState,
    maturity: int | None = None,
    advancement_count: int | None = None,
    stable_runs: int | None = None,
) -> ChronosWorld:
    evolved = Event(
        event_id=target.event_id,
        subject_id=target.subject_id,
        action=target.action,
        object_id=target.object_id,
        when=target.when,
        evidence=target.evidence,
        maturity=maturity if maturity is not None else target.maturity,
        evolution_state=evolution_state,
        advancement_count=(
            advancement_count if advancement_count is not None else target.advancement_count
        ),
        stable_runs=stable_runs if stable_runs is not None else target.stable_runs,
        resolution_provenance=target.resolution_provenance,
        resolution_reference=target.resolution_reference,
        resolution_field=target.resolution_field,
        checksum=target.checksum,
        schema_version=target.schema_version,
    )
    return _replace_event(world, evolved)


def begin_event_evolution(
    world: ChronosWorld,
    event_id: str,
) -> ChronosWorld:
    """Start or resume evolution of an event (immutable).

    Reawakening preserves all accumulated evidence, maturity, and counts.
    Already evolving is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot begin event evolution on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_event(world, event_id)
    if target.evolution_state == EvolutionState.EVOLVING:
        return world

    transition = validate_state_transition(
        target.evolution_state,
        EvolutionState.EVOLVING,
        transitions=EVOLUTION_STATE_TRANSITIONS,
    )
    if not transition.valid:
        raise ChronosStateError("; ".join(i.message for i in transition.issues))

    return _evolve_event(
        world, target, evolution_state=EvolutionState.EVOLVING
    )


def advance_event_maturity(
    world: ChronosWorld,
    event_id: str,
) -> ChronosWorld:
    """Advance an event's maturity by exactly one stage (immutable)."""
    if world is None:
        raise ChronosCompositionError("Cannot advance event maturity on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_event(world, event_id)
    _require_event_evolving(target, event_id)
    if target.maturity >= MATURITY_MAX:
        raise ChronosStateError(
            f"Event {event_id!r} is already at maximum maturity ({MATURITY_MAX})."
        )

    return _evolve_event(
        world,
        target,
        evolution_state=target.evolution_state,
        maturity=target.maturity + 1,
        advancement_count=target.advancement_count + 1,
    )


def stabilize_event(
    world: ChronosWorld,
    event_id: str,
) -> ChronosWorld:
    """Complete an event investigation: evolve -> stable (immutable)."""
    if world is None:
        raise ChronosCompositionError("Cannot stabilize event on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)

    target = _find_event(world, event_id)
    _require_event_evolving(target, event_id)

    return _evolve_event(
        world,
        target,
        evolution_state=EvolutionState.STABLE,
        stable_runs=target.stable_runs + 1,
    )


def _event_field_value(event: Event, field: EventField) -> str:
    if field == EventField.SUBJECT:
        return event.subject_id
    if field == EventField.OBJECT:
        return event.object_id
    return event.when


def resolve_event_placeholder(
    world: ChronosWorld,
    event_id: str,
    field: EventField,
    value: str,
    provenance: PlaceholderProvenance,
    reference: str,
) -> ChronosWorld:
    """Resolve an event's unresolved placeholder field (immutable).

    Fills the existing placeholder in place — identity, evidence, and all
    prior knowledge are preserved. Resolution advances maturity one stage and
    stabilizes. Participants resolve to existing objects (existence precedes
    events); the temporal reference resolves to any non-placeholder value.
    Every resolution is fully traceable; placeholders are never replaced
    through inference.
    """
    if world is None:
        raise ChronosCompositionError("Cannot resolve event placeholder on None.")
    _require_world_state(world, _KNOWLEDGE_OPEN_STATES)
    if not isinstance(field, EventField):
        raise ChronosCompositionError(f"Unknown event field {field!r}.")
    if not isinstance(provenance, PlaceholderProvenance):
        raise ChronosCompositionError(
            f"Unknown resolution provenance {provenance!r}."
        )
    if not reference or not str(reference).strip():
        raise ChronosCompositionError(
            "A resolution reference is required for traceability."
        )
    if is_placeholder(value):
        raise ChronosCompositionError(
            "A placeholder may not be resolved to another placeholder."
        )

    target = _find_event(world, event_id)
    if not is_placeholder(_event_field_value(target, field)):
        raise ChronosStateError(
            f"Event {event_id!r} has no unresolved placeholder in "
            f"{field.value!r}."
        )

    if field in (EventField.SUBJECT, EventField.OBJECT):
        _find_object(world, value)

    new_subject = value if field == EventField.SUBJECT else target.subject_id
    new_object = value if field == EventField.OBJECT else target.object_id
    new_when = value if field == EventField.WHEN else target.when

    resolved = Event(
        event_id=target.event_id,  # identity preserved
        subject_id=new_subject,
        action=target.action,
        object_id=new_object,
        when=new_when,
        evidence=target.evidence,
        maturity=min(target.maturity + 1, MATURITY_MAX),
        evolution_state=EvolutionState.STABLE,
        advancement_count=target.advancement_count + 1,
        stable_runs=target.stable_runs,
        resolution_provenance=provenance.value,
        resolution_reference=reference,
        resolution_field=field.value,
        checksum=canonical_event_checksum(
            new_subject,
            target.action,
            new_object,
            new_when,
            tuple(item.reference for item in target.evidence),
        ),
        schema_version=target.schema_version,
    )
    return _replace_event(world, resolved)


def events_between(
    world: ChronosWorld,
    object_a: str,
    object_b: str,
) -> tuple[Event, ...]:
    """All events connecting two nouns, in either direction.

    Answers "What happened between these things?" — deterministic order by
    event id. No explanation of what the events mean.
    """
    if world is None:
        raise ChronosCompositionError("Cannot query events on None.")
    return tuple(
        sorted(
            (
                event
                for event in world.events
                if (event.subject_id == object_a and event.object_id == object_b)
                or (event.subject_id == object_b and event.object_id == object_a)
            ),
            key=lambda event: event.event_id,
        )
    )


def events_of(
    world: ChronosWorld,
    object_id: str,
) -> tuple[Event, ...]:
    """All events involving a noun (as subject or object)."""
    if world is None:
        raise ChronosCompositionError("Cannot query events on None.")
    return tuple(
        sorted(
            (
                event
                for event in world.events
                if event.subject_id == object_id or event.object_id == object_id
            ),
            key=lambda event: event.event_id,
        )
    )


def unresolved_events(
    world: ChronosWorld,
    action: EventAction | None = None,
) -> tuple[Event, ...]:
    """All events with an unresolved placeholder field.

    Deterministic search over the event frontier — events with an unknown
    subject, object, or temporal reference. Optionally filtered by action.
    """
    if world is None:
        raise ChronosCompositionError("Cannot query unresolved events on None.")

    def _unresolved(event: Event) -> bool:
        return (
            is_placeholder(event.subject_id)
            or is_placeholder(event.object_id)
            or is_placeholder(event.when)
        )

    candidates = (
        event
        for event in world.events
        if (action is None or event.action == action) and _unresolved(event)
    )
    return tuple(sorted(candidates, key=lambda event: event.event_id))

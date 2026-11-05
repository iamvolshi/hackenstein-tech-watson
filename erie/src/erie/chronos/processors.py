"""Chronos cognitive processor architecture.

CHRONOS-010 — knowledge is singular, cognition is parallel. Chronos is a
collection of deterministic cognitive processors operating over one canonical
knowledge world:

> Knowledge is singular. Cognition is parallel.

Processors do not own knowledge. Every processor owns exactly one cognitive
concern, operates only against the shared :class:`ChronosWorld`, and
communicates with other processors exclusively through Chronos — never by
calling each other directly. Chronos remains the single source of truth and
the communication medium.

Architectural guarantees:

- **Idempotency.** Repeated execution without new knowledge produces
  identical results.
- **Deterministic scheduling.** Execution order never changes the resulting
  world state — independent processors commute.
- **Parallel safety.** Processors are pure functions over immutable worlds:
  no shared mutable state, no partial writes, and the canonical world is
  preserved on conflict.
- **Extensibility.** New processors register independently; adding one never
  requires changes to existing processors.

The Frontier Processor is the first cognitive maintenance processor: it
locates unresolved placeholders, applies evidence-backed resolution proposals
(supplied by synchronization or investigation — never inferred), and
maintains the frontier of understanding.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Callable, Protocol, runtime_checkable

from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosValidationError,
)
from erie.chronos.models import (
    ChronosWorld,
    FrontierProposal,
    PlaceholderProvenance,
    ProcessorKind,
    Relationship,
    WorldState,
    is_placeholder,
)
from erie.chronos.relationships import resolve_placeholder
from erie.chronos.validation import validate_world

__all__ = [
    "CognitiveProcessor",
    "FrontierProcessor",
    "available_processors",
    "execute_processors",
    "frontier",
    "frontier_processor",
    "get_processor",
    "register_processor",
    "run_processor",
]

_KNOWLEDGE_OPEN_STATES = frozenset({WorldState.CREATED, WorldState.ACTIVE})


@runtime_checkable
class CognitiveProcessor(Protocol):
    """The canonical cognitive processor contract.

    A processor evolves the shared world and owns nothing else: it has one
    kind, one responsibility, no knowledge store, and no side effects. It
    must be deterministic and idempotent — repeated execution without new
    knowledge produces identical results.
    """

    kind: ProcessorKind

    @abstractmethod
    def process(self, world: ChronosWorld) -> ChronosWorld:
        """Return the world evolved by this processor (immutable)."""


def run_processor(
    world: ChronosWorld,
    processor: CognitiveProcessor,
) -> ChronosWorld:
    """Execute a single processor against the canonical world (immutable).

    The input world is never mutated; the returned world is validated before
    it is returned. Processors communicate only through Chronos.
    """
    if world is None:
        raise ChronosCompositionError("Cannot process a None world.")
    if processor is None:
        raise ChronosCompositionError("Cannot run a None processor.")
    if not isinstance(processor, CognitiveProcessor):
        raise ChronosCompositionError(
            "Object does not satisfy the CognitiveProcessor contract."
        )

    result = processor.process(world)
    if result is None:
        raise ChronosCompositionError("A processor must return a world.")

    validation = validate_world(result)
    if not validation.valid:
        raise ChronosValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return result


def execute_processors(
    world: ChronosWorld,
    processors: tuple[CognitiveProcessor, ...] | list[CognitiveProcessor],
) -> ChronosWorld:
    """Execute processors sequentially in the given order (immutable).

    Deterministic scheduling: independent processors commute, so execution
    order does not change the resulting world state.
    """
    if world is None:
        raise ChronosCompositionError("Cannot execute processors on None.")
    result = world
    for processor in processors:
        result = run_processor(result, processor)
    return result


def _find_relationship(world: ChronosWorld, relationship_id: str) -> Relationship | None:
    for relationship in world.relationships:
        if relationship.relationship_id == relationship_id:
            return relationship
    return None


def frontier(world: ChronosWorld) -> tuple[Relationship, ...]:
    """The frontier of understanding: relationships with unresolved placeholders.

    Located deterministically — every placeholder Chronos knows it does not
    know. The frontier is a view of the canonical world; it owns no knowledge.
    """
    if world is None:
        raise ChronosCompositionError("Cannot read the frontier of None.")
    return tuple(
        sorted(
            (
                relationship
                for relationship in world.relationships
                if is_placeholder(relationship.source_id)
                or is_placeholder(relationship.target_id)
            ),
            key=lambda relationship: relationship.relationship_id,
        )
    )


class FrontierProcessor:
    """The Frontier Processor — the first cognitive maintenance processor.

    One responsibility: maintain the frontier of understanding.

    - locate unresolved placeholders (``frontier``)
    - apply evidence-backed resolution proposals (``process``)
    - never perform inference — it resolves only what the supplied evidence
      supports, with full provenance

    The processor is stateless: its proposals are immutable configuration, and
    execution is a pure function of the canonical world.
    """

    kind = ProcessorKind.FRONTIER

    def __init__(
        self,
        proposals: tuple[FrontierProposal, ...] | list[FrontierProposal] = (),
    ) -> None:
        by_id: dict[str, FrontierProposal] = {}
        for proposal in proposals or ():
            if proposal is None:
                raise ChronosCompositionError("A proposal must not be None.")
            by_id[proposal.proposal_id] = proposal
        self._proposals: tuple[FrontierProposal, ...] = tuple(
            sorted(by_id.values(), key=lambda proposal: proposal.proposal_id)
        )

    def process(self, world: ChronosWorld) -> ChronosWorld:
        """Apply evidence-backed proposals to the world (immutable).

        Deterministic: proposals are applied in canonical id order; proposals
        whose relationship is gone, already resolved, or whose resolved object
        does not exist are skipped. Idempotent: a second run resolves nothing
        new. Never infers — without a proposal, nothing is resolved.
        """
        if world is None:
            raise ChronosCompositionError("Cannot process a None world.")
        if world.state not in _KNOWLEDGE_OPEN_STATES:
            from erie.chronos.exceptions import ChronosStateError

            raise ChronosStateError(
                f"World state {world.state.value!r} does not permit processing."
            )

        object_ids = {obj.object_id for obj in world.objects}
        result = world
        for proposal in self._proposals:
            relationship = _find_relationship(result, proposal.relationship_id)
            if relationship is None:
                continue  # the relationship is gone
            if not (
                is_placeholder(relationship.source_id)
                or is_placeholder(relationship.target_id)
            ):
                continue  # already resolved or never partial
            if proposal.resolved_object_id not in object_ids:
                continue  # existence precedes resolution
            result = resolve_placeholder(
                result,
                proposal.relationship_id,
                proposal.resolved_object_id,
                PlaceholderProvenance.EVIDENCE,
                proposal.evidence_reference,
            )
        return result

    def __str__(self) -> str:
        return f"FrontierProcessor({len(self._proposals)} proposals)"


def frontier_processor(
    proposals: tuple[FrontierProposal, ...] | list[FrontierProposal] = (),
) -> FrontierProcessor:
    """Construct the Frontier Processor with evidence-backed proposals."""
    return FrontierProcessor(proposals)


_PROCESSOR_FACTORIES: dict[ProcessorKind, Callable[[], CognitiveProcessor]] = {
    ProcessorKind.FRONTIER: lambda: FrontierProcessor(),
}


def register_processor(
    kind: ProcessorKind,
    factory: Callable[[], CognitiveProcessor],
) -> None:
    """Register a processor factory under a kind (extensible registry).

    Adding a new processor never requires changes to existing processors.
    Registering the same kind twice is refused.
    """
    if kind not in ProcessorKind:
        raise ChronosCompositionError(f"Unknown processor kind {kind!r}.")
    if factory is None:
        raise ChronosCompositionError("A processor factory must not be None.")
    if kind in _PROCESSOR_FACTORIES:
        raise ChronosCompositionError(
            f"A processor is already registered for kind {kind.value!r}."
        )
    _PROCESSOR_FACTORIES[kind] = factory


def available_processors() -> tuple[ProcessorKind, ...]:
    """All registered processor kinds, in deterministic order."""
    return tuple(sorted(_PROCESSOR_FACTORIES, key=lambda kind: kind.value))


def get_processor(kind: ProcessorKind) -> CognitiveProcessor:
    """Construct the processor registered for a kind."""
    if kind not in ProcessorKind:
        raise ChronosCompositionError(f"Unknown processor kind {kind!r}.")
    factory = _PROCESSOR_FACTORIES.get(kind)
    if factory is None:
        from erie.chronos.exceptions import ChronosNotFoundError

        raise ChronosNotFoundError(
            f"No processor is registered for kind {kind.value!r}."
        )
    processor = factory()
    if not isinstance(processor, CognitiveProcessor):
        raise ChronosCompositionError(
            "The registered factory did not produce a CognitiveProcessor."
        )
    return processor

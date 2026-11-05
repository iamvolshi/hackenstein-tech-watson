"""Worker handoff.

Workers do not hand relationships to each other.
The SessionMind hands continuity to workers.
"""

from dataclasses import dataclass, field

from .session_mind import SessionMind


@dataclass(slots=True)
class WorkerHandoffPacket:
    session_id: str
    current_state: str
    current_mode: str
    continuity_synopsis: str

    active_threads: tuple[str, ...] = ()
    unresolved_questions: tuple[str, ...] = ()
    artifact_ids: tuple[str, ...] = ()

    metadata: dict[str, str] = field(default_factory=dict)


def build_worker_handoff(
    session_mind: SessionMind,
) -> WorkerHandoffPacket:
    """Build a model-agnostic continuity packet from the SessionMind."""

    return WorkerHandoffPacket(
        session_id=session_mind.session_id,
        current_state=session_mind.current_state,
        current_mode=session_mind.current_mode,
        continuity_synopsis=session_mind.continuity_synopsis,
        active_threads=tuple(session_mind.active_threads),
        unresolved_questions=tuple(session_mind.unresolved_questions),
        artifact_ids=tuple(session_mind.artifact_ids),
    )

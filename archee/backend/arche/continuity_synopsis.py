"""Continuity synopsis.

What matters right now?

The synopsis is not the transcript. It is the compressed relationship state that
lets any worker resume useful participation without owning the session.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class ContinuitySynopsis:
    user_display_name: str = "User"
    persona_display_name: str = "Brunel"

    current_work: tuple[str, ...] = ()
    active_threads: tuple[str, ...] = ()
    unresolved_questions: tuple[str, ...] = ()
    user_preferences: tuple[str, ...] = ()
    recent_decisions: tuple[str, ...] = ()
    temporal_notes: tuple[str, ...] = ()

    metadata: dict[str, str] = field(default_factory=dict)

    def compact_text(self) -> str:
        """Return a compact worker-facing synopsis."""

        sections: list[str] = []

        sections.append(f"User: {self.user_display_name}")
        sections.append(f"Persona: {self.persona_display_name}")

        if self.current_work:
            sections.append("Current work: " + "; ".join(self.current_work))

        if self.active_threads:
            sections.append("Active threads: " + "; ".join(self.active_threads))

        if self.unresolved_questions:
            sections.append("Unresolved questions: " + "; ".join(self.unresolved_questions))

        if self.user_preferences:
            sections.append("User preferences: " + "; ".join(self.user_preferences))

        if self.recent_decisions:
            sections.append("Recent decisions: " + "; ".join(self.recent_decisions))

        if self.temporal_notes:
            sections.append("Temporal notes: " + "; ".join(self.temporal_notes))

        return "\n".join(sections)


def empty_continuity_synopsis() -> ContinuitySynopsis:
    """Return a safe empty synopsis."""

    return ContinuitySynopsis()

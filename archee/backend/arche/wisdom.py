"""Wisdom.

Lessons become wisdom when they remain useful across situations and time.
Wisdom is not a memory. It is a durable guidance pattern.
"""

from dataclasses import dataclass, field

from .lesson import Lesson


@dataclass(slots=True)
class WisdomPattern:
    wisdom_id: str
    title: str
    guidance: str

    source_lesson_ids: tuple[str, ...] = ()
    confidence: float = 0.5
    scope: str = "local"
    tags: tuple[str, ...] = ()

    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class WisdomCollection:
    patterns: list[WisdomPattern] = field(default_factory=list)

    def add(self, pattern: WisdomPattern) -> None:
        self.patterns.append(pattern)

    @property
    def count(self) -> int:
        return len(self.patterns)


def wisdom_from_lesson(
    *,
    wisdom_id: str,
    lesson: Lesson,
    guidance: str | None = None,
    scope: str = "local",
) -> WisdomPattern:
    """Promote a lesson into a local wisdom pattern."""

    return WisdomPattern(
        wisdom_id=wisdom_id,
        title=lesson.title,
        guidance=guidance or lesson.conclusion,
        source_lesson_ids=(lesson.lesson_id,),
        confidence=lesson.confidence,
        scope=scope,
        tags=lesson.tags,
    )

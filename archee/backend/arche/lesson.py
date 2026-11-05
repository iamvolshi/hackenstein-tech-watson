"""Lessons.

Experience becomes lessons.
Lessons become wisdom.
Lessons are not transcripts.
They are conclusions extracted from experience.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class Lesson:
    lesson_id: str
    title: str
    conclusion: str

    confidence: float = 0.5

    evidence_ids: tuple[str, ...] = ()
    exclusions: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()

    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class LessonCollection:
    lessons: list[Lesson] = field(default_factory=list)

    def add(self, lesson: Lesson) -> None:
        self.lessons.append(lesson)

    @property
    def count(self) -> int:
        return len(self.lessons)

"""Wisdom promotion.

Wisdom emerges from lessons that repeatedly prove useful.
"""

from .lesson import Lesson
from .wisdom import wisdom_from_lesson, WisdomPattern


def promote_lesson(
    lesson: Lesson,
) -> WisdomPattern:
    return wisdom_from_lesson(
        wisdom_id=f"wisdom:{lesson.lesson_id}",
        lesson=lesson,
    )

"""Lesson extraction.

Not every experience deserves promotion.
Extraction is compression.
"""

from .experience import Experience
from .lesson import Lesson


def lesson_from_experience(experience: Experience) -> Lesson:
    return Lesson(
        lesson_id=experience.experience_id,
        title="Derived Lesson",
        conclusion=experience.outcome,
    )

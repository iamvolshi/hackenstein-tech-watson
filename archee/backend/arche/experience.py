"""Experience.

Experience is the raw material.
Not all experiences become lessons.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class Experience:
    experience_id: str
    description: str
    outcome: str
    timestamp: str

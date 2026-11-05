"""Culture promotion.

Patterns that outlive individuals become culture.
"""

from .wisdom import WisdomPattern
from .culture import CulturalPattern


def promote_wisdom(pattern: WisdomPattern) -> CulturalPattern:
    return CulturalPattern(
        culture_id=pattern.wisdom_id,
        title=pattern.title,
        guidance=pattern.guidance,
        confidence=pattern.confidence,
        tags=pattern.tags,
    )

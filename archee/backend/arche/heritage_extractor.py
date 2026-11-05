"""Heritage promotion.

Culture that survives generations becomes heritage.
"""

from .culture import CulturalPattern
from .heritage import HeritageArtifact


def promote_culture(pattern: CulturalPattern) -> HeritageArtifact:
    return HeritageArtifact(
        heritage_id=pattern.culture_id,
        title=pattern.title,
        meaning=pattern.guidance,
        tags=pattern.tags,
    )

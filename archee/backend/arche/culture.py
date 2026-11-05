"""Culture.

Wisdom that survives individuals becomes culture.
Culture preserves proven patterns without preserving identities.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class CulturalPattern:
    culture_id: str
    title: str
    guidance: str
    confidence: float = 0.5
    tags: tuple[str, ...] = ()


@dataclass(slots=True)
class CultureLibrary:
    patterns: list[CulturalPattern] = field(default_factory=list)

    def add(self, pattern: CulturalPattern) -> None:
        self.patterns.append(pattern)

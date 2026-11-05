"""Culture library.

Civilizational patterns belong here.
"""

from dataclasses import dataclass, field

from .culture import CulturalPattern


@dataclass(slots=True)
class CultureLibrary:
    patterns: list[CulturalPattern] = field(default_factory=list)

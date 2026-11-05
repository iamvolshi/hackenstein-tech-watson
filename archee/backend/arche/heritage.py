"""Heritage.

Culture that survives generations becomes heritage.
Share wisdom, not memories.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class HeritageArtifact:
    heritage_id: str
    title: str
    meaning: str
    tags: tuple[str, ...] = ()


@dataclass(slots=True)
class HeritageLibrary:
    artifacts: list[HeritageArtifact] = field(default_factory=list)

    def add(self, artifact: HeritageArtifact) -> None:
        self.artifacts.append(artifact)

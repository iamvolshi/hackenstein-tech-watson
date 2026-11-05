"""Heritage library.

Heritage persists beyond sessions and workers.
"""

from dataclasses import dataclass, field

from .heritage import HeritageArtifact


@dataclass(slots=True)
class HeritageCollection:
    artifacts: list[HeritageArtifact] = field(default_factory=list)

    def add(self, artifact: HeritageArtifact) -> None:
        self.artifacts.append(artifact)

    @property
    def count(self) -> int:
        return len(self.artifacts)

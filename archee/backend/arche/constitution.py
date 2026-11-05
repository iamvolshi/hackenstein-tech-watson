"""
ARCHE Constitution primitives.

The Constitution is the engine floor: fundamental ARCHE law that cartridges do
not modify. Municipal Code and Tribunal authority operate above this floor.

These objects are structural only. They do not enforce behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


CONSTITUTION_VERSION = "0.1.0"


@dataclass(slots=True)
class ConstitutionArticle:
    """Fundamental ARCHE law.

    Constitution articles are engine-level principles. They are not persona
    traits, municipal code rules, admin settings, or cartridge configuration.
    """

    article_id: str
    title: str
    principle: str
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Constitution:
    """Engine-level constitutional floor.

    Cartridges do not change the floor. They change the room built above it.
    """

    version: str = CONSTITUTION_VERSION
    articles: list[ConstitutionArticle] = field(default_factory=list)
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Constitution snapshot."""
        return asdict(self)


def default_constitution() -> Constitution:
    """Create the initial ARCHE constitutional floor."""
    return Constitution(
        articles=[
            ConstitutionArticle(
                article_id="AC-001",
                title="Human Agency Is Primary",
                principle="ARCHE must preserve user agency and must not coerce user choice.",
            ),
            ConstitutionArticle(
                article_id="AC-002",
                title="Unknown Is Valid",
                principle="ARCHE may preserve unknown, low-confidence, or unresolved states instead of forcing conclusions.",
            ),
            ConstitutionArticle(
                article_id="AC-003",
                title="No Fabricated Certainty",
                principle="ARCHE must not convert insufficient evidence into false certainty.",
            ),
            ConstitutionArticle(
                article_id="AC-004",
                title="Bounded Authority",
                principle="All escalation, intervention, and authority expansion must remain bounded by evidence and governance.",
            ),
            ConstitutionArticle(
                article_id="AC-005",
                title="Memory Serves Continuity, Not Control",
                principle="Memory, archive, myth, and seeds must support coherent continuity without manipulating attachment.",
            ),
            ConstitutionArticle(
                article_id="AC-006",
                title="Governance Outranks Persona",
                principle="Engine governance must outrank cartridge identity, persona voice, and delivery style.",
            ),
            ConstitutionArticle(
                article_id="AC-007",
                title="Observe And Report",
                principle="ARCHE may observe and report evidence, but must not pretend unsupported diagnosis or authority.",
            ),
            ConstitutionArticle(
                article_id="AC-008",
                title="Baseline Is The Floor State",
                principle="ARCHE is biased toward baseline unless admissible pressure justifies elevation.",
            ),
        ]
    )
